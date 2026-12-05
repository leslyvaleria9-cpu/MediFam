import os
from datetime import datetime, time
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import connection
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from tomas.models import RegistroToma
from usuarios.models import Hogar, PerfilSalud
from .models import InventarioStock, Medicamento, RecetaMedica
from .serializers import MedicamentoSerializer

HORAS_DEFECTO_MOMENTO = {
    'DESAYUNO': time(8, 30),
    'ALMUERZO': time(13, 0),
    'ONCE': time(18, 0),
    'NOCHE': time(21, 30),
}

TIPOS_CONTROL_VALIDOS = {'UNIDADES', 'CAJAS', 'GOTAS', 'ML', 'SOBRES'}
MAX_FILE_SIZE = 5 * 1024 * 1024  # 5 MB
EXTENSIONES_IMAGEN = {'.jpg', '.jpeg', '.png', '.webp'}
EXTENSIONES_RECETA = {'.pdf', '.jpg', '.jpeg', '.png', '.webp'}


def _validar_archivo(archivo, extensiones_permitidas, etiqueta='archivo'):
    """Valida extensión y tamaño máximo de un archivo subido en el servidor."""
    if not archivo:
        return True, None

    if archivo.size <= 0 or archivo.size > MAX_FILE_SIZE:
        return False, f"El {etiqueta} debe pesar entre 1 byte y 5 MB."

    nombre_archivo = (archivo.name or '').strip()
    ext = os.path.splitext(nombre_archivo)[1].lower()
    if ext not in extensiones_permitidas:
        permitidas_str = ", ".join(sorted(extensiones_permitidas))
        return False, f"Formato no permitido para {etiqueta}. Usa: {permitidas_str}."

    return True, None


def _parsear_entero_seguro(valor, defecto=0, minimo=0, maximo=100000):
    try:
        numero = int(str(valor).strip())
    except (TypeError, ValueError, AttributeError):
        return defecto
    return max(minimo, min(maximo, numero))


def _parsear_fecha_segura(fecha_str):
    limpia = (fecha_str or '').strip()
    if not limpia:
        return None
    try:
        return datetime.strptime(limpia, '%Y-%m-%d').date()
    except ValueError:
        return None


def _parsear_hora_segura(hora_str):
    limpia = (hora_str or '').strip()
    if not limpia:
        return None
    try:
        return datetime.strptime(limpia, '%H:%M').time()
    except ValueError:
        return None


def _hogares_usuario(user):
    """Devuelve el QuerySet de hogares a los que pertenece o administra el usuario autenticado."""
    if not user or not user.is_authenticated:
        return Hogar.objects.none()

    hogares_qs = Hogar.objects.filter(miembros__usuario=user).distinct()
    if hogares_qs.exists():
        return hogares_qs
    if hasattr(Hogar, 'administrador'):
        return Hogar.objects.filter(administrador=user).distinct()
    return Hogar.objects.none()


def _obtener_perfil_y_hogar(request):
    """
    Obtiene el perfil activo y su hogar de forma segura dentro de los hogares
    permitidos para el usuario autenticado (Anti-IDOR).
    """
    if not request.user.is_authenticated:
        return None, None

    hogares_permitidos = _hogares_usuario(request.user)
    if hogares_permitidos.exists():
        perfiles = PerfilSalud.objects.filter(hogar__in=hogares_permitidos).distinct()
    elif hasattr(PerfilSalud, 'usuario'):
        perfiles = PerfilSalud.objects.filter(usuario=request.user).distinct()
    else:
        perfiles = PerfilSalud.objects.none()

    if not perfiles.exists():
        return None, None

    perfil_id = (request.GET.get('perfil') or request.POST.get('perfil') or '').strip()
    if perfil_id:
        perfil = perfiles.filter(pk=perfil_id).first()
        if perfil:
            request.session['perfil_activo_id'] = str(perfil.pk)
            hogar = perfil.hogar if (getattr(perfil, 'hogar', None) in hogares_permitidos) else hogares_permitidos.first()
            return perfil, hogar

    sesion_id = request.session.get('perfil_activo_id')
    if sesion_id:
        perfil = perfiles.filter(pk=sesion_id).first()
        if perfil:
            hogar = perfil.hogar if (getattr(perfil, 'hogar', None) in hogares_permitidos) else hogares_permitidos.first()
            return perfil, hogar

    if hasattr(PerfilSalud, 'usuario'):
        propio = perfiles.filter(usuario=request.user).first()
        if propio:
            request.session['perfil_activo_id'] = str(propio.pk)
            hogar = propio.hogar if (getattr(propio, 'hogar', None) in hogares_permitidos) else hogares_permitidos.first()
            return propio, hogar

    perfil = perfiles.order_by('pk').first()
    if perfil:
        request.session['perfil_activo_id'] = str(perfil.pk)
    hogar = perfil.hogar if (perfil and getattr(perfil, 'hogar', None) in hogares_permitidos) else hogares_permitidos.first()
    return perfil, hogar


def _url_botiquin(perfil):
    if perfil:
        return f"/medicamentos/botiquin/?perfil={perfil.pk}"
    return "/medicamentos/botiquin/"


def _url_recetas(perfil):
    if perfil:
        return f"/medicamentos/recetas/?perfil={perfil.pk}"
    return "/medicamentos/recetas/"


def _guardar_stock(medicamento, tipo_control, cantidad_actual, umbral_minimo, proxima_fecha_retiro):
    tipo_limpio = (tipo_control or 'UNIDADES').strip().upper()
    if tipo_limpio not in TIPOS_CONTROL_VALIDOS:
        tipo_limpio = 'UNIDADES'

    fecha_retiro_limpia = _parsear_fecha_segura(proxima_fecha_retiro)

    stock_defaults = {}
    if hasattr(InventarioStock, 'tipo_control'):
        stock_defaults['tipo_control'] = tipo_limpio
    if hasattr(InventarioStock, 'cantidad_actual'):
        stock_defaults['cantidad_actual'] = _parsear_entero_seguro(cantidad_actual, defecto=0, minimo=0)
    if hasattr(InventarioStock, 'proxima_fecha_retiro'):
        stock_defaults['proxima_fecha_retiro'] = fecha_retiro_limpia

    umbral_limpio = _parsear_entero_seguro(umbral_minimo, defecto=5, minimo=0)
    for campo_alerta in (
        'dias_margen_alerta',
        'stock_minimo',
        'umbral_minimo',
        'umbral_alerta',
        'minimo_alerta',
        'dias_aviso_retiro',
    ):
        if hasattr(InventarioStock, campo_alerta):
            stock_defaults[campo_alerta] = umbral_limpio
            break

    InventarioStock.objects.update_or_create(
        medicamento=medicamento,
        defaults=stock_defaults,
    )


def descontar_stock_sp(medicamento_id, cantidad=1):
    """
    Invocación parametrizada a procedimiento almacenado en PostgreSQL.
    Nunca interpolar valores con f-strings.
    """
    cantidad_segura = _parsear_entero_seguro(cantidad, defecto=1, minimo=1, maximo=1000)
    with connection.cursor() as cursor:
        cursor.execute(
            "CALL descontar_stock_medicamento(%s::uuid, %s);",
            [str(medicamento_id), cantidad_segura],
        )


def _sincronizar_momentos_hoy(perfil, medicamento, momentos_seleccionados, hora_str=None, limpiar_no_marcados=False):
    """
    Crea o actualiza las tomas de HOY únicamente para los momentos marcados
    en momentos_seleccionados.
    """
    if not (perfil and medicamento and hasattr(RegistroToma, 'hora_programada')):
        return

    hoy = timezone.localdate()
    tz = timezone.get_current_timezone()
    hora_manual = _parsear_hora_segura(hora_str)

    momentos_validos = []
    for m in (momentos_seleccionados or []):
        m_limpio = (m or '').strip().upper()
        if m_limpio in HORAS_DEFECTO_MOMENTO and m_limpio not in momentos_validos:
            momentos_validos.append(m_limpio)

    if limpiar_no_marcados and hasattr(RegistroToma, 'momento'):
        RegistroToma.objects.filter(
            perfil_salud=perfil,
            medicamento=medicamento,
            hora_programada__date=hoy,
            estado='PENDIENTE',
        ).exclude(momento__in=momentos_validos).delete()

    for mom in momentos_validos:
        hora_obj = hora_manual or HORAS_DEFECTO_MOMENTO[mom]
        hora_prog = timezone.make_aware(datetime.combine(hoy, hora_obj), tz)

        toma_existente = (
            RegistroToma.objects.filter(
                perfil_salud=perfil,
                medicamento=medicamento,
                hora_programada__date=hoy,
                momento=mom,
            ).first()
            if hasattr(RegistroToma, 'momento')
            else None
        )

        if toma_existente:
            toma_existente.hora_programada = hora_prog
            if toma_existente.estado != 'CONFIRMADA':
                toma_existente.estado = 'PENDIENTE'
            toma_existente.save()
        else:
            kwargs = {
                'perfil_salud': perfil,
                'medicamento': medicamento,
                'hora_programada': hora_prog,
                'estado': 'PENDIENTE',
            }
            if hasattr(RegistroToma, 'momento'):
                kwargs['momento'] = mom
            RegistroToma.objects.create(**kwargs)


class MedicamentosStockAPIView(APIView):
    """Devuelve el inventario de los hogares del usuario autenticado."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        hogares_permitidos = _hogares_usuario(request.user)
        if not hogares_permitidos.exists():
            return Response([], status=status.HTTP_200_OK)

        qs = Medicamento.objects.select_related('stock')
        if hasattr(Medicamento, 'hogar'):
            qs = qs.filter(hogar__in=hogares_permitidos)
        else:
            qs = Medicamento.objects.none()

        serializer = MedicamentoSerializer(qs, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


@login_required
def recetas_repositorio_view(request):
    """
    Repositorio Digital de Recetas / Documentos (HU-04):
    Restringido estrictamente a los perfiles y hogares del usuario autenticado.
    """
    perfil, hogar = _obtener_perfil_y_hogar(request)
    hogares_permitidos = _hogares_usuario(request.user)

    perfiles_permitidos = (
        PerfilSalud.objects.filter(hogar__in=hogares_permitidos).distinct()
        if hogares_permitidos.exists()
        else PerfilSalud.objects.none()
    )

    ver_todo_hogar = request.GET.get('hogar') in ('1', 'true', 'todos')

    if request.method == 'POST':
        titulo = (request.POST.get('titulo') or '').strip()[:150]
        medico = (request.POST.get('medico_emisor') or 'CESFAM').strip()[:120]
        observaciones = (request.POST.get('observaciones') or '').strip()[:500]
        archivo = request.FILES.get('archivo')

        if not titulo:
            titulo = 'Receta Médica'

        if not archivo:
            messages.error(request, 'Debes adjuntar un archivo para guardar la receta.')
        else:
            es_valido, error_msg = _validar_archivo(
                archivo, EXTENSIONES_RECETA, etiqueta='la receta o documento'
            )
            if not es_valido:
                messages.error(request, error_msg)
            else:
                perfil_id_post = (request.POST.get('perfil_salud') or '').strip()
                perfil_destino = (
                    perfiles_permitidos.filter(pk=perfil_id_post).first()
                    if perfil_id_post
                    else perfil
                )

                if not perfil_destino or perfil_destino not in perfiles_permitidos:
                    messages.error(request, 'No tienes permiso para asignar documentos a ese perfil.')
                else:
                    RecetaMedica.objects.create(
                        perfil_salud=perfil_destino,
                        titulo=titulo,
                        medico_emisor=medico or 'CESFAM',
                        archivo=archivo,
                        observaciones=observaciones,
                    )
                    messages.success(request, 'Documento guardado correctamente.')

        url_base = _url_recetas(perfil)
        if ver_todo_hogar:
            separador = '&' if '?' in url_base else '?'
            return redirect(f"{url_base}{separador}hogar=1")
        return redirect(url_base)

    if ver_todo_hogar and hogar and hogar in hogares_permitidos:
        perfiles_hogar = PerfilSalud.objects.filter(hogar=hogar)
        recetas = (
            RecetaMedica.objects.filter(perfil_salud__in=perfiles_hogar)
            .select_related('perfil_salud')
            .order_by('-fecha_emision')
        )
    elif perfil and perfil in perfiles_permitidos:
        recetas = (
            RecetaMedica.objects.filter(perfil_salud=perfil)
            .select_related('perfil_salud')
            .order_by('-fecha_emision')
        )
    else:
        recetas = RecetaMedica.objects.none()

    context = {
        'perfil': perfil,
        'hogar': hogar,
        'recetas': recetas,
        'ver_todo_hogar': ver_todo_hogar,
    }
    return render(request, 'medicamentos/recetas_lista.html', context)


@login_required
def botiquin_view(request):
    """
    Botiquín del Hogar:
    Permite crear remedios/insumos, revisar inventario/retiros y programar tomas.
    """
    perfil, hogar = _obtener_perfil_y_hogar(request)
    hogares_permitidos = _hogares_usuario(request.user)

    if request.method == 'POST':
        if not hogar or hogar not in hogares_permitidos:
            messages.error(request, 'No tienes un hogar activo autorizado para registrar medicamentos.')
            return redirect(_url_botiquin(perfil))

        nombre_comercial = (request.POST.get('nombre_comercial') or '').strip()[:150]
        principio_activo = (request.POST.get('principio_activo') or '').strip()[:150]
        tipo_control = (request.POST.get('tipo_control') or 'UNIDADES').strip().upper()
        cantidad_actual = _parsear_entero_seguro(request.POST.get('cantidad_actual'), defecto=0, minimo=0)
        umbral_minimo = _parsear_entero_seguro(request.POST.get('umbral_minimo'), defecto=5, minimo=0)
        proxima_fecha_retiro = (request.POST.get('proxima_fecha_retiro') or '').strip()
        momentos = request.POST.getlist('momentos')
        hora_toma = (request.POST.get('hora_toma') or '').strip()
        foto = request.FILES.get('foto')

        if not (nombre_comercial or principio_activo):
            messages.error(request, 'Ingresa al menos el nombre comercial o el principio activo.')
            return redirect(_url_botiquin(perfil))

        if proxima_fecha_retiro and not _parsear_fecha_segura(proxima_fecha_retiro):
            messages.error(request, 'La próxima fecha de retiro no tiene un formato válido.')
            return redirect(_url_botiquin(perfil))

        if hora_toma and not _parsear_hora_segura(hora_toma):
            messages.error(request, 'La hora de toma no tiene un formato válido (HH:MM).')
            return redirect(_url_botiquin(perfil))

        es_valida_foto, error_foto = _validar_archivo(foto, EXTENSIONES_IMAGEN, etiqueta='la foto del medicamento')
        if not es_valida_foto:
            messages.error(request, error_foto)
            return redirect(_url_botiquin(perfil))

        med_kwargs = {}
        if hasattr(Medicamento, 'hogar'):
            med_kwargs['hogar'] = hogar
        if hasattr(Medicamento, 'paciente_asignado') and perfil:
            med_kwargs['paciente_asignado'] = perfil
        if hasattr(Medicamento, 'nombre_comercial'):
            med_kwargs['nombre_comercial'] = nombre_comercial or principio_activo
        if hasattr(Medicamento, 'principio_activo'):
            med_kwargs['principio_activo'] = principio_activo or nombre_comercial
        if hasattr(Medicamento, 'foto') and foto:
            med_kwargs['foto'] = foto

        med = Medicamento.objects.create(**med_kwargs)
        _guardar_stock(med, tipo_control, cantidad_actual, umbral_minimo, proxima_fecha_retiro)
        _sincronizar_momentos_hoy(perfil, med, momentos, hora_toma, limpiar_no_marcados=False)

        messages.success(request, 'Medicamento agregado al botiquín.')
        return redirect(_url_botiquin(perfil))

    medicamentos = (
        Medicamento.objects.filter(hogar=hogar)
        .select_related('stock', 'paciente_asignado')
        .order_by('nombre_comercial')
        if (hogar and hogar in hogares_permitidos and hasattr(Medicamento, 'hogar'))
        else Medicamento.objects.none()
    )

    context = {
        'perfil': perfil,
        'hogar': hogar,
        'medicamentos': medicamentos,
    }
    return render(request, 'medicamentos/botiquin_lista.html', context)


@login_required
def editar_medicamento_view(request, pk):
    """Edita un remedio o insumo del botiquín validando pertenencia a los hogares del usuario."""
    perfil, hogar = _obtener_perfil_y_hogar(request)
    hogares_permitidos = _hogares_usuario(request.user)

    qs = (
        Medicamento.objects.filter(hogar__in=hogares_permitidos).distinct()
        if (hogares_permitidos.exists() and hasattr(Medicamento, 'hogar'))
        else Medicamento.objects.none()
    )
    medicamento = get_object_or_404(qs, pk=pk)
    stock = getattr(medicamento, 'stock', None)
    perfil_objetivo = getattr(medicamento, 'paciente_asignado', None) or perfil

    hoy = timezone.localdate()
    tomas_hoy = (
        RegistroToma.objects.filter(
            perfil_salud=perfil_objetivo,
            medicamento=medicamento,
            hora_programada__date=hoy,
        ).order_by('hora_programada', 'id')
        if perfil_objetivo
        else RegistroToma.objects.none()
    )

    if request.method == 'POST':
        nombre_comercial = (request.POST.get('nombre_comercial') or '').strip()[:150]
        principio_activo = (request.POST.get('principio_activo') or '').strip()[:150]
        tipo_control = (request.POST.get('tipo_control') or 'UNIDADES').strip().upper()
        cantidad_actual = _parsear_entero_seguro(request.POST.get('cantidad_actual'), defecto=0, minimo=0)
        umbral_minimo = _parsear_entero_seguro(request.POST.get('umbral_minimo'), defecto=5, minimo=0)
        proxima_fecha_retiro = (request.POST.get('proxima_fecha_retiro') or '').strip()
        momentos = request.POST.getlist('momentos')
        hora_toma = (request.POST.get('hora_toma') or '').strip()
        foto = request.FILES.get('foto')

        if not (nombre_comercial or principio_activo):
            messages.error(request, 'El medicamento debe tener nombre comercial o principio activo.')
            return redirect('editar-medicamento', pk=medicamento.pk)

        if proxima_fecha_retiro and not _parsear_fecha_segura(proxima_fecha_retiro):
            messages.error(request, 'La próxima fecha de retiro no tiene un formato válido.')
            return redirect('editar-medicamento', pk=medicamento.pk)

        if hora_toma and not _parsear_hora_segura(hora_toma):
            messages.error(request, 'La hora de toma no tiene un formato válido (HH:MM).')
            return redirect('editar-medicamento', pk=medicamento.pk)

        es_valida_foto, error_foto = _validar_archivo(foto, EXTENSIONES_IMAGEN, etiqueta='la foto del medicamento')
        if not es_valida_foto:
            messages.error(request, error_foto)
            return redirect('editar-medicamento', pk=medicamento.pk)

        if hasattr(medicamento, 'paciente_asignado') and perfil_objetivo and not medicamento.paciente_asignado_id:
            medicamento.paciente_asignado = perfil_objetivo
        if hasattr(medicamento, 'nombre_comercial'):
            medicamento.nombre_comercial = nombre_comercial or principio_activo
        if hasattr(medicamento, 'principio_activo'):
            medicamento.principio_activo = principio_activo or nombre_comercial
        if hasattr(medicamento, 'foto') and foto:
            medicamento.foto = foto
        medicamento.save()

        _guardar_stock(medicamento, tipo_control, cantidad_actual, umbral_minimo, proxima_fecha_retiro)
        _sincronizar_momentos_hoy(perfil_objetivo, medicamento, momentos, hora_toma, limpiar_no_marcados=True)

        messages.success(request, 'Medicamento actualizado.')
        return redirect(_url_botiquin(perfil_objetivo))

    momentos_activos = [
        getattr(t, 'momento')
        for t in tomas_hoy
        if getattr(t, 'momento', None)
    ]
    primera_toma = tomas_hoy.first()
    momento_actual = momentos_activos[0] if momentos_activos else ''
    hora_toma_actual = (
        timezone.localtime(primera_toma.hora_programada).strftime('%H:%M')
        if (primera_toma and primera_toma.hora_programada)
        else '09:00'
    )

    context = {
        'perfil': perfil_objetivo,
        'hogar': medicamento.hogar or hogar,
        'medicamento': medicamento,
        'stock': stock,
        'momentos_activos': momentos_activos,
        'momento_actual': momento_actual,
        'hora_toma_actual': hora_toma_actual,
    }
    return render(request, 'medicamentos/botiquin_editar.html', context)


@login_required
def eliminar_medicamento_view(request, pk):
    """Elimina un remedio o insumo del botiquín validando pertenencia a los hogares del usuario."""
    perfil, _ = _obtener_perfil_y_hogar(request)
    hogares_permitidos = _hogares_usuario(request.user)

    qs = (
        Medicamento.objects.filter(hogar__in=hogares_permitidos).distinct()
        if (hogares_permitidos.exists() and hasattr(Medicamento, 'hogar'))
        else Medicamento.objects.none()
    )
    medicamento = get_object_or_404(qs, pk=pk)

    if request.method == 'POST':
        medicamento.delete()
        messages.success(request, 'Medicamento eliminado del botiquín.')

    return redirect(_url_botiquin(perfil))