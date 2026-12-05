import uuid
from django.db import models
from django.contrib.auth.models import User


def generar_codigo():
    return uuid.uuid4().hex[:6].upper() #Ej: 'A3F9C1'
# ==============================================================================
# 1. HOGAR FAMILIAR (HU-12 / HU-06)
# ==============================================================================
class Hogar(models.Model):
    """
    Representa el núcleo doméstico que comparte el botiquín, las alertas
    y la agenda familiar de salud.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    nombre_hogar = models.CharField(max_length=120, help_text="Ej: Familia Morales Córdova")
    codigo_invitacion = models.CharField(max_length=10, unique=True,default=generar_codigo, help_text="Código para vincular otros celulares")
    creado_el = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Hogar Familiar"
        verbose_name_plural = "Hogares Familiares"

    def __str__(self):
        return f"{self.nombre_hogar} ({self.codigo_invitacion})"


# ==============================================================================
# 2. PERFIL CLÍNICO / INTEGRANTE DEL HOGAR (HU-12)
# ==============================================================================
class PerfilSalud(models.Model):
    """
    Ficha de salud de cada integrante del hogar.
    Puede pertenecer a un usuario con login propio o ser administrado por la familia.
    """
    NIVELES_AUTONOMIA = [
        ('AUTONOMO', 'Autónomo (Gestiona sus propias tomas y controles)'),
        ('ASISTIDO', 'Asistido / Red de Apoyo (Autónomo con supervisión familiar)'),
        ('DEPENDIENTE', 'Dependiente (Requiere administración delegada)'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    hogar = models.ForeignKey(Hogar, on_delete=models.CASCADE, related_name='perfiles')
    
    # Si este integrante tiene su propio usuario para entrar con su teléfono:
    usuario = models.OneToOneField(
        User, on_delete=models.SET_NULL, null=True, blank=True, 
        related_name='perfil_salud',
        help_text="Cuenta de login en caso de que use su propio celular"
    )
    
    nombre_completo = models.CharField(max_length=150)
    fecha_nacimiento = models.DateField(null=True, blank=True)
    foto_perfil = models.ImageField(upload_to='usuarios/', blank=True, null=True,)
    nivel_autonomia = models.CharField(max_length=15, choices=NIVELES_AUTONOMIA, default='AUTONOMO')
    
    # Antecedentes médicos relevantes y emergencia (Ficha SOS HU-09)
    condiciones_medicas = models.TextField(blank=True, default='', help_text="Diagnósticos crónicos, ej: Hipertensión")
    alergias = models.TextField(blank=True, default='', help_text="Alergias a medicamentos o alimentos")
    contacto_emergencia_nombre = models.CharField(max_length=120, blank=True, default='')
    contacto_emergencia_telefono = models.CharField(max_length=30, blank=True, default='')

    class Meta:
        verbose_name = "Perfil de Salud"
        verbose_name_plural = "Perfiles de Salud"

    def __str__(self):
        return f"{self.nombre_completo} ({self.get_nivel_autonomia_display()})"


# ==============================================================================
# 3. ROLES Y PERMISOS EN EL HOGAR (RBAC - HU-07 / HU-12)
# ==============================================================================
class MembresiaHogar(models.Model):
    """
    Define el papel y los permisos de un usuario dentro de un hogar específico.
    """
    ROLES_HOGAR = [
        ('ADMIN', 'Administrador del Hogar (Control total de botiquín, perfiles y citas)'),
        ('APOYO', 'Familiar / Red de Apoyo (Registra tomas, supervisa y recibe alertas)'),
        ('EXTERNO', 'Cuidador Externo / TENS (Solo registra tomas con foto, sin ver documentos)'),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    usuario = models.ForeignKey(User, on_delete=models.CASCADE, related_name='membresias')
    hogar = models.ForeignKey(Hogar, on_delete=models.CASCADE, related_name='miembros')
    rol = models.CharField(max_length=15, choices=ROLES_HOGAR, default='APOYO')
    fecha_ingreso = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('usuario', 'hogar')
        verbose_name = "Membresía de Hogar"
        verbose_name_plural = "Membresías de Hogar"

    def __str__(self):
        return f"{self.usuario.username} -> {self.hogar.nombre_hogar} [{self.get_rol_display()}]"