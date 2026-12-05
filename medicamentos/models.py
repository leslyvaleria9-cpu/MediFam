import uuid
from datetime import date, timedelta
from decimal import Decimal

from django.db import models
from django.utils import timezone

from usuarios.models import Hogar, PerfilSalud


class Medicamento(models.Model):
    class FormatoFarmaceutico(models.TextChoices):
        COMPRIMIDO = 'COMPRIMIDO', '💊 Pastilla / Comprimido / Cápsula'
        INYECTABLE = 'INYECTABLE', '💉 Inyectable / Insulina'
        INHALADOR = 'INHALADOR', '🌬️ Inhalador / Puff'
        LIQUIDO = 'LIQUIDO', '💧 Gotas / Jarabe / Solución'
        TOPICO = 'TOPICO', '🩹 Crema / Parche / Gel'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    hogar = models.ForeignKey(
        Hogar,
        on_delete=models.CASCADE,
        related_name='medicamentos',
    )
    nombre_comercial = models.CharField(max_length=100, blank=True, null=True)
    principio_activo = models.CharField(max_length=100)

    formato = models.CharField(
        max_length=20,
        choices=FormatoFarmaceutico.choices,
        default=FormatoFarmaceutico.COMPRIMIDO,
    )

    # 0 si es dosis variable / según esquema o glicemia (ej. Insulina)
    dosis_diaria = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal('1.00'),
        help_text="Unidades al día si aplica (ej. 1.0, 1.5, 2.0). Dejar en 0 si es dosis variable.",
    )

    # Instrucción legible en pantalla (ej: "1 comprimido", "12 UI según glicemia", "2 puffs cada 12 hrs")
    posologia_humana = models.CharField(
        max_length=100,
        default="1 comprimido",
        help_text="Ej: 1 comprimido, 1.5 comprimidos, 10 UI, 2 puffs, 15 gotas",
    )

    foto = models.ImageField(
        upload_to='medicamentos/',
        blank=True,
        null=True,
        verbose_name="Foto del medicamento",
    )

    paciente_asignado = models.ForeignKey(
        'usuarios.PerfilSalud',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='medicamentos_asignados',
        help_text='Indica a qué miembro del hogar corresponde este tratamiento'
    )

    dosis_indicada = models.CharField(
      max_length=100,
      blank=True,
      default='1 comprimido',
      help_text='Ej: 1 comprimido en desayuno, 10 UI, etc.',
    )


    def __str__(self):
        base = self.nombre_comercial or self.principio_activo
        return f"{base} ({self.principio_activo})" if self.nombre_comercial else base


    def save(self, *args, **kwargs):
        if self.nombre_comercial:
            self.nombre_comercial = self.nombre_comercial.strip().capitalize()
        if self.principio_activo:
            self.principio_activo = self.principio_activo.strip().capitalize()
        super().save(*args, **kwargs)



    @property
    def consumo_diario_total(self):
        """
        Suma las dosis de horarios activos si existen;
        si no hay horarios cargados, usa dosis_diaria como respaldo.
        """
        horarios_activos = list(self.horarios.filter(activo=True))
        if horarios_activos:
            return sum((h.cantidad_dosis for h in horarios_activos), Decimal('0.00'))
        return self.dosis_diaria or Decimal('0.00')


class HorarioMedicamento(models.Model):
    """
    Permite múltiples tomas diarias para un mismo medicamento (ej. mañana y noche)
    y dosis fraccionadas (ej. 1.5 comprimidos).
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    medicamento = models.ForeignKey(
        Medicamento,
        on_delete=models.CASCADE,
        related_name='horarios',
    )
    perfil_salud = models.ForeignKey(
        PerfilSalud,
        on_delete=models.CASCADE,
        related_name='horarios_medicamento',
    )
    hora = models.TimeField(verbose_name="Hora programada")
    cantidad_dosis = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal('1.00'),
        help_text="Ej: 1.00 para una unidad, 1.50 para unidad y media",
    )
    indicacion = models.CharField(
        max_length=150,
        blank=True,
        help_text="Ej: Tomar con el desayuno, en ayunas, o según glicemia",
    )
    activo = models.BooleanField(default=True)

    class Meta:
        ordering = ['hora']
        verbose_name = "Horario de medicamento"
        verbose_name_plural = "Horarios de medicamentos"

    def __str__(self):
        return f"{self.medicamento} - {self.hora.strftime('%H:%M')} ({self.cantidad_dosis})"


class InventarioStock(models.Model):
    class TipoControl(models.TextChoices):
        UNIDADES = 'UNIDADES', 'Conteo por Comprimidos/Unidades'
        FECHA_RETIRO = 'FECHA_RETIRO', 'Retiro Calendarizado por Fecha (Insulina/Insumos)'

    medicamento = models.OneToOneField(
        Medicamento,
        on_delete=models.CASCADE,
        related_name='stock',
    )
    tipo_control = models.CharField(
        max_length=20,
        choices=TipoControl.choices,
        default=TipoControl.UNIDADES,
        help_text="Seleccionar si se descuenta por unidad o si se vigila por fecha de retiro CESFAM",
    )

    # Modalidad UNIDADES
    cantidad_actual = models.DecimalField(
        max_digits=6,
        decimal_places=2,
        default=Decimal('0.00'),
        help_text="Dosis o unidades disponibles (admite decimales como 1.5)",
    )
    dias_margen_alerta = models.PositiveIntegerField(
        default=3,
        help_text="Días de anticipación para avisar recarga o retiro en CESFAM",
    )

    # Modalidad FECHA_RETIRO (Insulina / Retiro mensual)
    proxima_fecha_retiro = models.DateField(
        null=True,
        blank=True,
        verbose_name="Próxima fecha de retiro en CESFAM",
    )
    fecha_vencimiento = models.DateField(
        null=True,
        blank=True,
        verbose_name="Fecha de vencimiento",
    )

    @property
    def dias_para_retiro(self):
        """Días restantes hasta la próxima fecha de retiro en CESFAM."""
        if self.proxima_fecha_retiro:
            return (self.proxima_fecha_retiro - date.today()).days
        return None

    @property
    def umbral_dinamico(self):
        """Umbral mínimo de unidades antes de alertar según consumo diario."""
        consumo = self.medicamento.consumo_diario_total
        if self.tipo_control == self.TipoControl.UNIDADES and consumo > 0:
            return consumo * Decimal(self.dias_margen_alerta)
        return Decimal(self.dias_margen_alerta)

    def evaluar_stock_bajo(self):
        if self.tipo_control == self.TipoControl.FECHA_RETIRO:
            if self.dias_para_retiro is not None:
                return self.dias_para_retiro <= self.dias_margen_alerta
            return False

        return self.cantidad_actual <= self.umbral_dinamico

    @property
    def dias_restantes(self):
        if self.tipo_control == self.TipoControl.FECHA_RETIRO:
            return self.dias_para_retiro if self.dias_para_retiro is not None else 0

        consumo = self.medicamento.consumo_diario_total
        if consumo > 0:
            return int(self.cantidad_actual // consumo)
        return int(self.cantidad_actual)

    def evaluar_vencimiento_proximo(self, dias=30):
        if self.fecha_vencimiento:
            return self.fecha_vencimiento <= (timezone.now().date() + timedelta(days=dias))
        return False

    def __str__(self):
        if self.tipo_control == self.TipoControl.FECHA_RETIRO:
            return f"Retiro de {self.medicamento}: {self.proxima_fecha_retiro} ({self.dias_para_retiro} días faltantes)"
        return f"Stock de {self.medicamento}: {self.cantidad_actual} uds"



class RecetaMedica(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    perfil_salud = models.ForeignKey(
        'usuarios.PerfilSalud', 
        on_delete=models.CASCADE, 
        related_name='recetas'
    )
    titulo = models.CharField(
        max_length=150, 
        help_text="Ej: Receta Crónica CESFAM Noviembre, Orden de Exámenes"
    )
    medico_emisor = models.CharField(
        max_length=120, 
        blank=True, 
        default="Médico General CESFAM"
    )
    fecha_emision = models.DateField(default=timezone.now)
    fecha_vencimiento = models.DateField(
        null=True, 
        blank=True, 
        help_text="Fecha hasta la cual es válida la receta"
    )
    # Archivo digital: puede ser foto (JPG/PNG) o documento PDF
    archivo = models.FileField(
        upload_to='recetas/', 
        help_text="Fotografía o PDF de la receta médica"
    )
    vigente = models.BooleanField(default=True)
    observaciones = models.TextField(
        blank=True, 
        help_text="Indicaciones especiales escritas por el médico"
    )

    class Meta:
        verbose_name = "Receta Médica"
        verbose_name_plural = "Recetas Médicas"
        ordering = ['-fecha_emision']

    def __str__(self):
        return f"{self.titulo} - {self.perfil_salud.nombre_completo} ({self.fecha_emision.strftime('%d/%m/%Y')})"