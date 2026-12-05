import uuid
from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from datetime import datetime, time
from usuarios.models import PerfilSalud
from medicamentos.models import Medicamento


class RegistroToma(models.Model):
    class MomentoDia(models.TextChoices):
        DESAYUNO = 'DESAYUNO', '🌅 Mañana / Desayuno (08:30 hrs)'
        ALMUERZO = 'ALMUERZO', '☀️ Mediodía / Almuerzo (13:30 hrs)'
        ONCE     = 'ONCE',     '☕ Tarde / Once (19:00 hrs)'
        NOCHE    = 'NOCHE',    '🌙 Noche / Dormir (22:00 hrs)'
        OTRO     = 'OTRO',     '⏱️ Horario Personalizado'

    ESTADOS = [
        ('PENDIENTE', 'Pendiente'),
        ('CONFIRMADA', 'Confirmada'),
        ('POSPUESTA', 'Pospuesta'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    perfil_salud = models.ForeignKey(PerfilSalud, on_delete=models.CASCADE, related_name='registros_toma')
    medicamento = models.ForeignKey(Medicamento, on_delete=models.CASCADE, related_name='registros_toma')
    
    # 1. Momento del día amigable (Senior-Friendly)
    momento = models.CharField(
        max_length=15, 
        choices=MomentoDia.choices, 
        default=MomentoDia.DESAYUNO,
        verbose_name="Momento del día"
    )

    # 2. Tu campo hora_programada original intacto
    hora_programada = models.DateTimeField(verbose_name="Fecha y hora programada")
    
    # 3. Dosis específica de esta toma (ej: "1.5 comprimidos", "12 UI según glicemia", "2 puffs")
    dosis_aplicada = models.CharField(
        max_length=60, 
        default="1 dosis",
        help_text="Ej: 1 comprimido, 1.5 comprimidos, 12 UI según glicemia"
    )

    hora_real_confirmacion = models.DateTimeField(null=True, blank=True)
    estado = models.CharField(max_length=15, choices=ESTADOS, default='PENDIENTE')
    
    # Conservamos tu campo vital para HU-08 (Offline First)
    dispositivo_offline = models.BooleanField(
        default=False, 
        help_text="Indica si la toma se confirmó sin conexión a internet y se sincronizó después"
    )
    
    # Conservamos tu campo vital para HU-06 (Auditoría Valeska / Lesly)
    confirmado_por = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        related_name='tomas_confirmadas',
        help_text="Familiar que confirmó la toma"
    )

    class Meta:
        verbose_name = "Registro de Toma"
        verbose_name_plural = "Registros de Tomas"
        ordering = ['-hora_programada']

    def save(self, *args, **kwargs):
        """
        Si no se fijó una hora manual exacta, asigna automáticamente la hora sugerida
        para hoy según el momento del día elegido.
        """
        horarios_sugeridos = {
            'DESAYUNO': time(8, 30),
            'ALMUERZO': time(13, 30),
            'ONCE':     time(19, 0),
            'NOCHE':    time(22, 0),
        }
        # Si la fecha/hora no fue ingresada, se calcula con la fecha de hoy y el momento
        if not self.hora_programada and self.momento in horarios_sugeridos:
            hoy = timezone.localdate() if timezone.is_aware(timezone.now()) else timezone.now().date()
            hora_fijada = horarios_sugeridos[self.momento]
            fecha_combinada = datetime.combine(hoy, hora_fijada)
            if timezone.is_aware(timezone.now()):
                self.hora_programada = timezone.make_aware(fecha_combinada)
            else:
                self.hora_programada = fecha_combinada

        super().save(*args, **kwargs)

    def __str__(self):
        quien = self.confirmado_por.username if self.confirmado_por else "Pendiente"
        momento_txt = self.get_momento_display().split('(')[0].strip()  # Ej: 🌅 Mañana / Desayuno
        return f"{self.medicamento.nombre_comercial} - {momento_txt} ({self.perfil_salud.nombre_completo} - {quien})"