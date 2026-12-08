import calendar
import logging
import uuid
from datetime import datetime, time
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import connection, transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from rest_framework import status
from rest_framework.authentication import SessionAuthentication
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from medicamentos.models import InventarioStock, Medicamento
from usuarios.models import Hogar, MembresiaHogar, PerfilSalud
from .models import RegistroToma
from .serializers import RegistroTomaSerializer

logger = logging.getLogger(__name__)

try:
    from tomas.models import PautaTratamiento
except ImportError:
    PautaTratamiento = None

try:
    from citas.models import CitaMedica
except ImportError:
    CitaMedica = None

MOMENTOS_VALIDOS = {'DESAYUNO', 'ALMUERZO', 'ONCE', 'NOCHE'}


def _determinar_momento_por_reloj(hora_actual):
    """Determina el momento del día según la hora local."""
    if time(6, 0) <= hora_actual < time(12, 0):
        return 'DESAYUNO'
    elif time(12, 0) <= hora_actual < time(17, 0):
        return 'ALMUERZO'
    elif time(17, 0) <= hora_actual < time(21, 0):
        return 'ONCE'
    return 'NOCHE'


def _hogares_usuario(user):
    """Devuelve los hogares a los que pertenece o administra el usuario autenticado."""
    if not user or not user.is_authenticated:
        return Hogar.objects.none()

    hogares_membresia = Hogar.objects.filter(miembros__usuario=user).distinct()
    if hogares_membresia.exists():
        return hogares_membresia

    if hasattr(Hogar, 'administrador'):
        hogares_admin = Hogar.objects.filter(administrador=user).distinct()
        if hogares_admin.exists():
            return hogares_admin

    return Hogar.objects.none()


def _obtener_perfiles_usuario(request):
    """Devuelve estrictamente los perfiles de salud permitidos para el usuario autenticado."""
    if not request.user.is_authenticated:
        return PerfilSalud.objects.none()

    hogares_permitidos = _hogares_usuario(request.user)
    if hogares_permitidos.exists():
        return PerfilSalud.objects.filter(hogar__in=hogares_permitidos).distinct()

    if hasattr(PerfilSalud, 'usuario'):
        return PerfilSalud.objects.filter(usuario=request.user).distinct()

    return PerfilSalud.objects.none()


def _seleccionar_perfil_sesion(request, perfiles):
    """Selecciona el perfil activo respetando GET explícito, ficha propia del usuario y sesión."""
    if not perfiles or not perfiles.exists():
        return None

    perfil_get = (request.GET.get('perfil') or '').strip()
    if perfil_get:
        encontrado = perfiles.filter(pk=perfil_get).first()
        if encontrado:
            request.session['perfil_activo_id'] = str(encontrado.pk)
            return encontrado

    if request.user.is_authenticated and hasattr(PerfilSalud, 'usuario'):
        propio = perfiles.filter(usuario=request.user).first()
        if propio and not request.session.get('perfil_activo_id'):
            request.session['perfil_activo_id'] = str(propio.pk)
            return propio

    perfil_sesion = request.session.get('perfil_activo_id')
    if perfil_sesion:
        encontrado = perfiles.filter(pk=perfil_sesion).first()
        if encontrado:
            return encontrado

    if request.user.is_authenticated and hasattr(PerfilSalud, 'usuario'):
        propio = perfiles.filter(usuario=request.user).first()
        if propio:
            request.session['perfil_activo_id'] = str(propio.pk)
            return propio

    primero = perfiles.order_by('pk').first()
    if primero:
        request.session['perfil_activo_id'] = str(primero.pk)
    return primero


def _asegurar_tomas_de_hoy(perfil, hoy, momento_objetivo=None):
    """
    Genera automáticamente las tomas PENDIENTES de hoy para el perfil y momento
    indicados a partir de las pautas activas de ese momento.
    """
    if not perfil or not hasattr(RegistroToma, 'hora_programada'):
        return

    momento_filtro = (momento_objetivo or '').strip().upper()
    if momento_filtro and momento_filtro not in MOMENTOS_VALIDOS:
        momento_filtro = None

    if PautaTratamiento is not None:
        try:
            pautas_qs = PautaTratamiento.objects.filter(
                perfil_salud=perfil,
            ).select_related('medicamento')
            if hasattr(PautaTratamiento, 'activo'):
                pautas_qs = pautas_qs.filter(activo=True)
            if momento_filtro and hasattr(PautaTratamiento, 'momento'):
                pautas_qs = pautas_qs.filter(momento=momento_filtro)

            for pauta in pautas_qs:
                if getattr(pauta, 'fecha_fin', None) and pauta.fecha_fin < hoy:
                    continue
                if not getattr(pauta, 'medicamento_id', None):
                    continue

                momento_pauta = getattr(pauta, 'momento', None)
                if momento_filtro and momento_pauta and momento_pauta != momento_filtro:
                    continue

                hora_toma = getattr(pauta, 'hora_toma', None) or time(9, 0)
                hora_prog = timezone.make_aware(
                    datetime.combine(hoy, hora_toma),
                    timezone.get_current_timezone(),
                )

                lookup = {
                    'perfil_salud': perfil,
                    'medicamento': pauta.medicamento,
                    'hora_programada__date': hoy,
                }
                defaults = {
                    'hora_programada': hora_prog,
                    'estado': 'PENDIENTE',
                }
                if hasattr(RegistroToma, 'momento') and momento_pauta:
                    lookup['momento'] = momento_pauta
                    defaults['momento'] = momento_pauta

                dosis_val = getattr(pauta, 'dosis', None) or getattr(pauta, 'dosis_indicada', None)
                if hasattr(RegistroToma, 'dosis_indicada') and dosis_val:
                    defaults['dosis_indicada'] = dosis_val

                RegistroToma.objects.get_or_create(**lookup, defaults=defaults)
        except Exception:
            logger.exception("Error asegurando tomas de hoy para perfil=%s", getattr(perfil, 'pk', None))


@login_required
def index_view(request):
    """
    Vista principal de MediFam (HU-01, HU-02, HU-05, HU-07, HU-12):
    Carga el perfil activo, el momento según el reloj, todas las tomas del momento
    para hoy, la toma prioritaria/seleccionada y su próxima cita médica real.
    """
    ahora_dt = timezone.localtime()
    hoy = ahora_dt.date()
    hora_actual = ahora_dt.time()

    momento_reloj = _determinar_momento_por_reloj(hora_actual)
    momento_req = (request.GET.get('momento') or '').strip().upper()
    momento_seleccionado = momento_req if momento_req in MOMENTOS_VALIDOS else momento_reloj
    toma_seleccionada_id = (request.GET.get('toma') or '').strip()

    todos_los_perfiles = _obtener_perfiles_usuario(request)
    hogares_permitidos = _hogares_usuario(request.user)
    perfil = _seleccionar_perfil_sesion(request, todos_los_perfiles)

    toma_activa = None
    tomas_momento = RegistroToma.objects.none()
    medicamento_activo = None
    stock_actual = 0
    alerta_stock = False
    dias_restantes = 0
    proxima_cita = None
    eventos_mes = []

    if perfil:
        _asegurar_tomas_de_hoy(perfil, hoy, momento_seleccionado)

        if momento_seleccionado and hasattr(RegistroToma, 'momento'):
            tomas_momento = (
                RegistroToma.objects.filter(
                    perfil_salud=perfil,
                    hora_programada__date=hoy,
                    momento=momento_seleccionado,
                )
                .select_related('medicamento', 'medicamento__stock')
                .order_by('hora_programada', 'id')
            )

        if toma_seleccionada_id and tomas_momento.exists():
            try:
                uuid.UUID(toma_seleccionada_id)
                toma_activa = tomas_momento.filter(pk=toma_seleccionada_id).first()
            except ValueError:
                if toma_seleccionada_id.isdigit():
                    toma_activa = tomas_momento.filter(pk=int(toma_seleccionada_id)).first()

        if not toma_activa and tomas_momento.exists():
            toma_activa = tomas_momento.filter(estado='PENDIENTE').first() or tomas_momento.first()

        if toma_activa and getattr(toma_activa, 'medicamento', None):
            medicamento_activo = toma_activa.medicamento
            stock = getattr(medicamento_activo, 'stock', None)
            if stock:
                stock_actual = stock.cantidad_actual
                alerta_stock = stock.evaluar_stock_bajo()
                dias_restantes = stock.dias_restantes

        if CitaMedica is not None:
            try:
                proxima_cita = (
                    CitaMedica.objects.filter(
                        perfil_salud=perfil,
                        realizada=False,
                        fecha_hora__gte=timezone.now(),
                    )
                    .order_by('fecha_hora')
                    .first()
                )
            except Exception:
                proxima_cita = None

        inicio_mes = hoy.replace(day=1)
        if hoy.month == 12:
            fin_mes = hoy.replace(year=hoy.year + 1, month=1, day=1)
        else:
            fin_mes = hoy.replace(month=hoy.month + 1, day=1)

        if CitaMedica is not None:
            try:
                citas_mes = CitaMedica.objects.filter(
                    perfil_salud=perfil,
                    fecha_hora__date__gte=inicio_mes,
                    fecha_hora__date__lt=fin_mes,
                ).order_by('fecha_hora')

                for c in citas_mes:
                    es_examen = 'EXAMEN' in (c.tipo or '').upper()
                    eventos_mes.append({
                        'fecha': c.fecha_hora.date().isoformat(),
                        'dia': c.fecha_hora.day,
                        'categoria': 'EXAMEN' if es_examen else 'CITA',
                        'titulo': c.get_tipo_display(),
                        'detalle': c.especialidad_o_centro or '',
                        'hora': c.fecha_hora.strftime('%H:%M'),
                    })
            except Exception:
                pass

        hogar_perfil = getattr(perfil, 'hogar', None)
        if hogar_perfil and hogar_perfil in hogares_permitidos:
            try:
                retiros_mes = InventarioStock.objects.filter(
                    medicamento__hogar=hogar_perfil,
                    tipo_control='FECHA_RETIRO',
                    proxima_fecha_retiro__gte=inicio_mes,
                    proxima_fecha_retiro__lt=fin_mes,
                ).select_related('medicamento').order_by('proxima_fecha_retiro')

                for r in retiros_mes:
                    if r.proxima_fecha_retiro:
                        eventos_mes.append({
                            'fecha': r.proxima_fecha_retiro.isoformat(),
                            'dia': r.proxima_fecha_retiro.day,
                            'categoria': 'RETIRO',
                            'titulo': f"Retiro: {r.medicamento.nombre_comercial or r.medicamento.principio_activo}",
                            'detalle': 'Retiro remedios / insumos',
                            'hora': '',
                        })
            except Exception:
                pass

        eventos_mes.sort(key=lambda x: (x['fecha'], x['hora']))

    context = {
        'perfil': perfil,
        'todos_los_perfiles': todos_los_perfiles,
        'toma': toma_activa,
        'tomas_momento': tomas_momento,
        'medicamento': medicamento_activo,
        'momento_actual': momento_seleccionado,
        'stock_actual': stock_actual,
        'alerta_stock': alerta_stock,
        'dias_restantes': dias_restantes,
        'proxima_cita': proxima_cita,
        'eventos_mes': eventos_mes,
        'hoy': hoy,
    }
    return render(request, 'index.html', context)


@login_required
def reset_toma_test_view(request, pk):
    """
    Vista auxiliar para desarrollo: vuelve a dejar una toma en PENDIENTE
    validando que la toma pertenezca a un perfil autorizado del usuario.
    """
    if request.method != 'POST':
        return redirect('home')

    perfiles_permitidos = _obtener_perfiles_usuario(request)
    toma = get_object_or_404(RegistroToma, pk=pk, perfil_salud__in=perfiles_permitidos)

    with transaction.atomic():
        toma_bloqueada = RegistroToma.objects.select_for_update().get(pk=toma.pk)
        era_confirmada = toma_bloqueada.estado == 'CONFIRMADA'
        toma_bloqueada.estado = 'PENDIENTE'
        toma_bloqueada.hora_real_confirmacion = None
        toma_bloqueada.confirmado_por = None
        toma_bloqueada.save()

        medicamento = getattr(toma_bloqueada, 'medicamento', None)
        stock = getattr(medicamento, 'stock', None) if medicamento else None
        if era_confirmada and stock and stock.tipo_control == 'UNIDADES':
            stock.cantidad_actual += 1
            stock.save()

    return redirect('home')


@login_required
def confirmar_toma_view(request, pk):
    """Confirma una toma desde formulario POST y descuenta stock en PostgreSQL."""
    if request.method != 'POST':
        return redirect('home')

    perfiles_permitidos = _obtener_perfiles_usuario(request)
    toma = get_object_or_404(RegistroToma, pk=pk, perfil_salud__in=perfiles_permitidos)

    with transaction.atomic():
        toma_bloqueada = RegistroToma.objects.select_for_update().get(pk=toma.pk)
        if toma_bloqueada.estado != 'CONFIRMADA':
            toma_bloqueada.estado = 'CONFIRMADA'
            toma_bloqueada.hora_real_confirmacion = timezone.now()
            toma_bloqueada.confirmado_por = request.user
            toma_bloqueada.save()

            medicamento = getattr(toma_bloqueada, 'medicamento', None)
            stock = getattr(medicamento, 'stock', None) if medicamento else None
            if medicamento and stock and stock.tipo_control == 'UNIDADES' and stock.cantidad_actual > 0:
                with connection.cursor() as cursor:
                    cursor.execute(
                        'CALL descontar_stock_medicamento(%s::uuid, %s);',
                        [str(medicamento.id), 1],
                    )

    return redirect('home')


@login_required
def hogar_view(request):
    """
    Vista del Hogar / Panel Familiar (HU-06 y HU-02):
    Permite crear fichas de integrantes dependientes, auditar las tomas del día,
    monitorear el stock del botiquín y revisar próximas citas médicas y retiros del hogar.
    """
    hoy = timezone.localdate()

    perfiles = _obtener_perfiles_usuario(request)
    hogares_permitidos = _hogares_usuario(request.user)
    perfil_principal = _seleccionar_perfil_sesion(request, perfiles)
    hogar_candidato = getattr(perfil_principal, 'hogar', None) if perfil_principal else None
    hogar = hogar_candidato if (hogar_candidato and hogar_candidato in hogares_permitidos) else None

    if not hogar and hogares_permitidos.exists():
        hogar = hogares_permitidos.order_by('pk').first()

    if request.method == 'POST':
        nombre_dep = (request.POST.get('nombre_completo') or '').strip()[:150]
        condiciones = (request.POST.get('condiciones_medicas') or '').strip()
        alergias = (request.POST.get('alergias') or '').strip()
        contacto_nombre = (request.POST.get('contacto_emergencia_nombre') or '').strip()[:120]
        contacto_tel = (request.POST.get('contacto_emergencia_telefono') or '').strip()[:30]
        nivel_req = (request.POST.get('nivel_autonomia') or 'DEPENDIENTE').strip().upper()

        niveles_validos = {code for code, _ in PerfilSalud.NIVELES_AUTONOMIA}
        nivel_final = nivel_req if nivel_req in niveles_validos else 'DEPENDIENTE'

        if not hogar:
            messages.error(request, 'No tienes un hogar activo asociado para agregar un integrante.')
            return redirect('hogar_resumen')

        if not nombre_dep:
            messages.error(request, 'Debes ingresar el nombre completo del integrante dependiente.')
            return redirect('hogar_resumen')

        puede_gestionar = MembresiaHogar.objects.filter(
            usuario=request.user,
            hogar=hogar,
            rol__in=['ADMIN', 'APOYO'],
        ).exists()
        if not puede_gestionar:
            messages.error(request, 'No tienes permisos suficientes en este hogar para crear fichas.')
            return redirect('hogar_resumen')

        nuevo_perfil = PerfilSalud.objects.create(
            hogar=hogar,
            usuario=None,
            nombre_completo=nombre_dep,
            nivel_autonomia=nivel_final,
            condiciones_medicas=condiciones,
            alergias=alergias,
            contacto_emergencia_nombre=contacto_nombre,
            contacto_emergencia_telefono=contacto_tel,
        )
        request.session['perfil_activo_id'] = str(nuevo_perfil.pk)
        messages.success(request, f'Ficha de "{nombre_dep}" creada y asociada al hogar.')
        return redirect('hogar_resumen')

    if hogar:
        perfiles_hogar = PerfilSalud.objects.filter(hogar=hogar).order_by('nombre_completo')
    else:
        perfiles_hogar = perfiles

    tomas_hoy = (
        RegistroToma.objects.filter(
            perfil_salud__in=perfiles_hogar,
            hora_programada__date=hoy,
        )
        .select_related('perfil_salud', 'medicamento', 'confirmado_por')
        .order_by('hora_programada')
    )

    total_tomas = tomas_hoy.count()
    confirmadas = tomas_hoy.filter(estado='CONFIRMADA').count()
    pendientes = tomas_hoy.filter(estado='PENDIENTE').count()

    medicamentos = (
        list(Medicamento.objects.filter(hogar=hogar).select_related('stock', 'paciente_asignado'))
        if hogar
        else []
    )
    for med in medicamentos:
        paciente = getattr(med, 'paciente_asignado', None)
        med.persona_nombre = getattr(paciente, 'nombre_completo', None) or ''

    retiros_proximos = (
        InventarioStock.objects.filter(
            medicamento__hogar=hogar,
            tipo_control='FECHA_RETIRO',
            proxima_fecha_retiro__isnull=False,
            proxima_fecha_retiro__gte=hoy,
        )
        .select_related('medicamento')
        .order_by('proxima_fecha_retiro')[:3]
        if hogar
        else []
    )

    citas_pendientes = []
    if CitaMedica is not None:
        try:
            citas_pendientes = (
                CitaMedica.objects.filter(
                    perfil_salud__in=perfiles_hogar,
                    realizada=False,
                    fecha_hora__gte=timezone.now(),
                )
                .order_by('fecha_hora')[:5]
            )
        except Exception:
            citas_pendientes = []

    historial_sp = []
    if hogar:
        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    'SELECT * FROM obtener_historial_tomas_hogar(%s::uuid);',
                    [str(hogar.id)],
                )
                columnas = [col[0] for col in cursor.description]
                historial_sp = [dict(zip(columnas, row)) for row in cursor.fetchall()]
        except Exception:
            logger.exception("Error consultando historial vía SP para hogar=%s", hogar.id)

    context = {
        'hogar': hogar,
        'perfiles': perfiles_hogar,
        'integrantes': perfiles_hogar,
        'tomas_hoy': tomas_hoy,
        'total_tomas': total_tomas,
        'confirmadas': confirmadas,
        'pendientes': pendientes,
        'medicamentos': medicamentos,
        'retiros_proximos': retiros_proximos,
        'citas_pendientes': citas_pendientes,
        'historial_sp': historial_sp,
        'hoy': hoy,
    }
    return render(request, 'hogar/hogar_resumen.html', context)


class TomasHoyAPIView(APIView):
    """Devuelve las tomas programadas para hoy de los perfiles autorizados del usuario."""

    authentication_classes = [SessionAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        hoy = timezone.localdate()
        perfiles_permitidos = _obtener_perfiles_usuario(request)
        tomas = (
            RegistroToma.objects.filter(
                perfil_salud__in=perfiles_permitidos,
                hora_programada__date=hoy,
            )
            .order_by('hora_programada')
        )
        serializer = RegistroTomaSerializer(tomas, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


class ConfirmarTomaAPIView(APIView):
    """
    Confirma la toma de medicamento y descuenta el stock mediante procedimiento
    almacenado en PostgreSQL. Valida pertenencia al hogar/perfil y previene duplicados.
    """

    authentication_classes = [SessionAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request, toma_id):
        perfiles_permitidos = _obtener_perfiles_usuario(request)

        try:
            with transaction.atomic():
                toma = RegistroToma.objects.select_for_update().get(
                    id=toma_id,
                    perfil_salud__in=perfiles_permitidos,
                )

                if toma.estado == 'CONFIRMADA':
                    return Response(
                        {
                            'error': 'Esta dosis ya fue confirmada anteriormente.',
                            'hora_confirmacion': toma.hora_real_confirmacion,
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                usuario_responsable = request.user

                toma.estado = 'CONFIRMADA'
                toma.hora_real_confirmacion = timezone.now()
                toma.confirmado_por = usuario_responsable
                toma.save()

                medicamento = getattr(toma, 'medicamento', None)
                stock = getattr(medicamento, 'stock', None) if medicamento else None
                stock_actual_val = 0
                dias_restantes_val = 0
                alerta_stock = False

                if medicamento and stock:
                    if stock.tipo_control == 'UNIDADES' and stock.cantidad_actual > 0:
                        with connection.cursor() as cursor:
                            cursor.execute(
                                'CALL descontar_stock_medicamento(%s::uuid, %s);',
                                [str(medicamento.id), 1],
                            )
                        stock.refresh_from_db()

                    stock_actual_val = stock.cantidad_actual
                    dias_restantes_val = stock.dias_restantes
                    alerta_stock = stock.evaluar_stock_bajo()

                return Response(
                    {
                        'mensaje': f"¡Toma registrada con éxito por {usuario_responsable.username}!",
                        'toma': RegistroTomaSerializer(toma).data,
                        'confirmado_por': usuario_responsable.username,
                        'hora_confirmacion': toma.hora_real_confirmacion.strftime('%H:%M'),
                        'stock_actual': stock_actual_val,
                        'dias_restantes': dias_restantes_val,
                        'alerta_stock_bajo': alerta_stock,
                    },
                    status=status.HTTP_200_OK,
                )

        except RegistroToma.DoesNotExist:
            return Response(
                {'error': 'El registro de toma no existe o no pertenece a tu hogar.'},
                status=status.HTTP_404_NOT_FOUND,
            )
        except Exception:
            logger.exception("Error confirmando toma_id=%s para usuario=%s", toma_id, request.user.pk)
            return Response(
                {'error': 'Ocurrió un error interno al confirmar la toma.'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )