import uuid
from django.db import models
from django.contrib.auth.models import User
from usuarios.models import PerfilSalud

class CitaMedica(models.Model):
    TIPOS_CITAS = [
        ('', '----- Seleccione un tipo de cita -----'),
        ('MEDICINA_GENERAL', 'Consulta General / Morbilidad (Resfrío, Dolor, etc)'),
        ('CONTROL_CRONICO', 'Control Crónico'),
        ('ESPECIALIDAD', 'Consulta Médica de Especialidad'),
        ('EXAMEN_SANGRE', 'Examen de Sangre / Laboratorio'),
        ('IMAGEN', 'Radiografía / Ecografía / Scanner'),
        ('PROCEDIMIENTO', 'Procedimiento Ambulatorio / Curación / Vacuna'),
        ('DENTAL', 'Control Odontológico / Dental'),
        ('OFTALMOLOGIA', 'Oftalmología / Cirugía / Fondo de Ojo'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    perfil_salud = models.ForeignKey(
        PerfilSalud, 
        on_delete=models.CASCADE, 
        related_name='citas', 
        help_text="Familiar al que le corresponde la atención"
    )
    tipo = models.CharField(max_length=30, choices=TIPOS_CITAS, default='CONTROL_CRONICO')
    especialidad_o_centro = models.CharField(
        max_length=150, 
        help_text="Ej: CESFAM Carlos Godoy Box 3, Hospital del Salvador, Cardiología"
    )
    fecha_hora = models.DateTimeField(help_text="Fecha y hora programada de la cita")
    preparacion_previa = models.TextField(
        blank=True, 
        null=True, 
        help_text="Ej: Ayuno de 8 horas, tomar un litro de agua antes, llevar carnet de control"
    )
    acompanante = models.ForeignKey(
        User, 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        help_text="Familiar asignado para acompañar a la cita"
    )
    realizada = models.BooleanField(default=False, help_text="Marcar cuando la cita ya se completó")
    observaciones_medico = models.TextField(
        blank=True, 
        null=True, 
        help_text="Indicaciones dadas por el médico tras la consulta"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Cita Médica"
        verbose_name_plural = "Citas Médicas y Exámenes"
        ordering = ['fecha_hora']

    def __str__(self):
        return f"{self.get_tipo_display()} - {self.perfil_salud.nombre_completo} ({self.fecha_hora.strftime('%d/%m/%Y %H:%M')})"