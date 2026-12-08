import calendar
import logging
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from rest_framework import status
from rest_framework.authentication import SessionAuthentication
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from medicamentos.models import InventarioStock
from usuarios.models import Hogar, PerfilSalud
from .models import CitaMedica
from .serializers import CitaMedicaSerializer

logger = logging.getLogger(__name__)

MESES_ES = [
    '',
    'Enero',
    'Febrero',
    'Marzo',
    'Abril',
    'Mayo',
    'Junio',
    'Julio',
    'Agosto',
    'Septiembre',
    'Octubre',
    'Noviembre',
    'Diciembre',
]


def _tipos_cita_validos():
    """Obtiene los códigos válidos definidos en CitaMedica.TIPOS_CITAS."""
    tipos = getattr(CitaMedica, 'TIPOS_CITAS', [])
    return {codigo for codigo, _ in tipos if codigo}


def _hogares_permitidos(user):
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


def _perfiles_permitidos(request):
    """Devuelve estrictamente los perfiles de salud accesibles para el usuario actual."""
    if not request.user.is_authenticated:
        return PerfilSalud.objects.none()

    hogares = _hogares_permitidos(request.user)
    if hogares.exists():
        return PerfilSalud.objects.filter(hogar__in=hogares).distinct()

    if hasattr(PerfilSalud, 'usuario'):
        return PerfilSalud.objects.filter(usuario=request.user).distinct()

    return PerfilSalud.objects.none()


def _seleccionar_perfil(request, perfiles):
    """
    Selecciona el perfil activo priorizando:
    1) Selección explícita en GET (?perfil=...) o POST (perfil_salud).
    2) Si la sesión aún no fijó perfil_activo_id o la solicitud viene de home/agenda sin ?perfil=,
       la ficha propia vinculada al usuario autenticado (usuario=request.user).
    3) El perfil guardado en sesión si existe entre los permitidos.
    4) El primer perfil permitido como respaldo.
    """
    if not perfiles or not perfiles.exists():
        return None

    perfil_explicito = (
        request.GET.get('perfil')
        or request.POST.get('perfil_salud')
        or ''
    ).strip()
    if perfil_explicito:
        encontrado = perfiles.filter(pk=perfil_explicito).first()
        if encontrado:
            request.session['perfil_activo_id'] = str(encontrado.pk)
            return encontrado

    propio = None
    if request.user.is_authenticated and hasattr(PerfilSalud, 'usuario'):
        propio = perfiles.filter(usuario=request.user).first()

    perfil_sesion = (request.session.get('perfil_activo_id') or '').strip()
    if perfil_sesion:
        encontrado_sesion = perfiles.filter(pk=perfil_sesion).first()
        if encontrado_sesion:
            # Si el usuario entra a la agenda sin ?perfil= ni POST y tiene ficha propia,
            # priorizamos su ficha propia salvo que haya cambiado explícitamente en esta sesión.
            if propio and request.method == 'GET' and not request.session.get('perfil_elegido_manualmente'):
                request.session['perfil_activo_id'] = str(propio.pk)
                return propio
            return encontrado_sesion

    if propio:
        request.session['perfil_activo_id'] = str(propio.pk)
        return propio

    primero = perfiles.order_by('pk').first()
    if primero:
        request.session['perfil_activo_id'] = str(primero.pk)
    return primero


def _resolver_acompanante(request, perfil):
    """Asigna acompañante solo si el perfil es dependiente y el usuario no es el mismo paciente."""
    if not request.user.is_authenticated or not perfil:
        return None

    es_dependiente = (
        getattr(perfil, 'nivel_autonomia', None) == 'DEPENDIENTE'
        or bool(getattr(perfil, 'es_dependiente', False))
    )
    if not es_dependiente:
        return None

    usuario_perfil = getattr(perfil, 'usuario', None)
    if usuario_perfil is not None and usuario_perfil == request.user:
        return None

    return request.user


def _sanitizar_acompanante_cita(cita):
    """Evita que un registro de cita muestre al mismo usuario del perfil como su propio acompañante."""
    if not cita or not getattr(cita, 'acompanante', None):
        return cita

    perfil = getattr(cita, 'perfil_salud', None)
    usuario_perfil = getattr(perfil, 'usuario', None) if perfil else None
    es_dependiente = (
        getattr(perfil, 'nivel_autonomia', None) == 'DEPENDIENTE'
        or bool(getattr(perfil, 'es_dependiente', False))
    ) if perfil else False

    if (usuario_perfil is not None and cita.acompanante == usuario_perfil) or not es_dependiente:
        cita.acompanante = None

    return cita


def _crear_cita_desde_post(request, perfil):
    """Valida en el servidor y crea una cita médica de forma segura."""
    if not perfil:
        messages.error(request, 'No hay un perfil de salud activo válido.')
        return None

    tipo_raw = (request.POST.get('tipo') or 'CONTROL_CRONICO').strip().upper()
    tipos_validos = _tipos_cita_validos()
    if tipos_validos and tipo_raw not in tipos_validos:
        messages.error(request, 'El tipo de cita seleccionado no es válido.')
        return None

    especialidad_o_centro = (request.POST.get('especialidad_o_centro') or '').strip()[:180]
    fecha_hora_str = (request.POST.get('fecha_hora') or '').strip()
    preparacion_previa = (request.POST.get('preparacion_previa') or '').strip()[:500]

    if not especialidad_o_centro:
        messages.error(request, 'Debes indicar la especialidad o centro médico.')
        return None

    if not fecha_hora_str:
        messages.error(request, 'Debes indicar la fecha y hora de la cita.')
        return None

    try:
        fecha_dt = timezone.datetime.fromisoformat(fecha_hora_str)
    except ValueError:
        messages.error(request, 'La fecha y hora ingresada no tiene un formato válido.')
        return None

    if timezone.is_naive(fecha_dt):
        fecha_dt = timezone.make_aware(fecha_dt, timezone.get_current_timezone())

    acompanante_asignado = _resolver_acompanante(request, perfil)

    cita = CitaMedica.objects.create(
        perfil_salud=perfil,
        tipo=tipo_raw,
        especialidad_o_centro=especialidad_o_centro,
        fecha_hora=fecha_dt,
        preparacion_previa=preparacion_previa or None,
        acompanante=acompanante_asignado,
        realizada=False,
    )
    request.session['perfil_activo_id'] = str(perfil.pk)
    request.session['perfil_elegido_manualmente'] = True
    messages.success(request, 'Cita médica agendada correctamente.')
    return cita


class CitasProximasAPIView(APIView):
    """Devuelve las citas médicas futuras no realizadas filtradas por perfiles permitidos."""

    authentication_classes = [SessionAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        ahora = timezone.now()
        perfiles = _perfiles_permitidos(request)
        perfil_id = (request.GET.get('perfil') or '').strip()

        citas = CitaMedica.objects.filter(
            realizada=False,
            fecha_hora__gte=ahora,
            perfil_salud__in=perfiles,
        )

        if perfil_id:
            perfil_filtrado = perfiles.filter(pk=perfil_id).first()
            if not perfil_filtrado:
                return Response(
                    {'detail': 'Perfil no encontrado o sin permisos de acceso.'},
                    status=status.HTTP_403_FORBIDDEN,
                )
            citas = citas.filter(perfil_salud=perfil_filtrado)

        citas = citas.order_by('fecha_hora')
        for cita in citas:
            _sanitizar_acompanante_cita(cita)
        serializer = CitaMedicaSerializer(citas, many=True)
        return Response(serializer.data, status=status.HTTP_200_OK)


@login_required
def citas_view(request):
    """Permite listar y crear citas médicas reales usando los campos de CitaMedica."""
    if request.GET.get('perfil'):
        request.session['perfil_elegido_manualmente'] = True

    perfiles = _perfiles_permitidos(request)
    perfil = _seleccionar_perfil(request, perfiles)

    if request.method == 'POST':
        if _crear_cita_desde_post(request, perfil):
            return redirect('home')
        return redirect('citas-lista')

    citas = (
        list(CitaMedica.objects.filter(perfil_salud=perfil).select_related('perfil_salud', 'perfil_salud__usuario', 'acompanante').order_by('fecha_hora'))
        if perfil
        else []
    )
    for cita in citas:
        _sanitizar_acompanante_cita(cita)

    tipos_citas = getattr(CitaMedica, 'TIPOS_CITAS', [])
    return render(
        request,
        'citas_lista.html',
        {
            'perfil': perfil,
            'perfiles': perfiles,
            'citas': citas,
            'tipos_citas': [t for t in tipos_citas if t[0]],
        },
    )


@login_required
def eliminar_cita_view(request, pk):
    """Elimina una cita médica solo si pertenece a un perfil permitido del usuario (Anti-IDOR)."""
    if request.method != 'POST':
        return redirect('agenda-completa')

    perfiles = _perfiles_permitidos(request)
    cita = get_object_or_404(CitaMedica, pk=pk, perfil_salud__in=perfiles)
    cita.delete()
    messages.success(request, 'Cita médica eliminada.')
    return redirect('agenda-completa')


@login_required
def agenda_completa_view(request):
    """
    Calendario Maestro / Agenda Completa (HU-05 y HU-02):
    Permite navegar entre meses, ver días con cita o retiro por fecha,
    unificar citas médicas y retiros de insumos/fármacos, y agendar nuevas citas.
    """
    if request.GET.get('perfil'):
        request.session['perfil_elegido_manualmente'] = True

    hoy = timezone.localdate()
    ahora = timezone.now()

    try:
        mes = int(request.GET.get('mes', hoy.month))
        anio = int(request.GET.get('anio', hoy.year))
        if not (1 <= mes <= 12) or not (1900 <= anio <= 2100):
            mes = hoy.month
            anio = hoy.year
    except (TypeError, ValueError):
        mes = hoy.month
        anio = hoy.year

    mes_ant, anio_ant = (12, anio - 1) if mes == 1 else (mes - 1, anio)
    mes_sig, anio_sig = (1, anio + 1) if mes == 12 else (mes + 1, anio)

    perfiles = _perfiles_permitidos(request)
    hogares = _hogares_permitidos(request.user)
    perfil = _seleccionar_perfil(request, perfiles)

    if request.method == 'POST':
        _crear_cita_desde_post(request, perfil)
        suffix = f"&perfil={perfil.pk}" if perfil else ""
        return redirect(f"{request.path}?mes={mes}&anio={anio}{suffix}")

    cal = calendar.Calendar(firstweekday=0)
    semanas = cal.monthdayscalendar(anio, mes)
    nombre_mes = f"{MESES_ES[mes]} {anio}"

    citas_mes_qs = (
        CitaMedica.objects.filter(
            perfil_salud=perfil,
            fecha_hora__year=anio,
            fecha_hora__month=mes,
        )
        .select_related('perfil_salud', 'perfil_salud__usuario', 'acompanante')
        .order_by('fecha_hora')
        if perfil
        else CitaMedica.objects.none()
    )

    citas_proximas_mes = [
        _sanitizar_acompanante_cita(c)
        for c in citas_mes_qs
        if c.fecha_hora and not c.realizada and c.fecha_hora >= ahora
    ]

    citas_pasadas = [
        _sanitizar_acompanante_cita(c)
        for c in (
            CitaMedica.objects.filter(perfil_salud=perfil)
            .filter(fecha_hora__lt=ahora)
            .select_related('perfil_salud', 'perfil_salud__usuario', 'acompanante')
            .order_by('-fecha_hora')
            if perfil
            else []
        )
    ]

    dias_con_cita = {
        timezone.localtime(c.fecha_hora).day
        for c in citas_mes_qs
        if c.fecha_hora and not c.realizada and c.fecha_hora >= ahora
    }

    retiros_mes = InventarioStock.objects.none()
    hogar_perfil = getattr(perfil, 'hogar', None) if perfil else None
    if hogar_perfil and hogar_perfil in hogares:
        retiros_mes = (
            InventarioStock.objects.filter(
                medicamento__hogar=hogar_perfil,
                tipo_control='FECHA_RETIRO',
                proxima_fecha_retiro__isnull=False,
                proxima_fecha_retiro__year=anio,
                proxima_fecha_retiro__month=mes,
            )
            .select_related('medicamento')
            .order_by('proxima_fecha_retiro')
        )

    dias_con_retiro = {
        r.proxima_fecha_retiro.day
        for r in retiros_mes
        if r.proxima_fecha_retiro and r.proxima_fecha_retiro >= hoy
    }

    tipos_citas = getattr(CitaMedica, 'TIPOS_CITAS', [])
    context = {
        'perfil': perfil,
        'perfiles': perfiles,
        'hoy': hoy,
        'mes': mes,
        'anio': anio,
        'nombre_mes': nombre_mes,
        'mes_ant': mes_ant,
        'anio_ant': anio_ant,
        'mes_sig': mes_sig,
        'anio_sig': anio_sig,
        'semanas': semanas,
        'dias_con_cita': dias_con_cita,
        'dias_con_retiro': dias_con_retiro,
        'citas': citas_proximas_mes,
        'citas_pasadas': citas_pasadas,
        'retiros_insumos': retiros_mes,
        'tipos_citas': [t for t in tipos_citas if t[0]],
    }
    return render(request, 'citas/agenda_completa.html', context)