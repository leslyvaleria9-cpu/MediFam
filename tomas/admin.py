from django.contrib import admin
from .models import RegistroToma
# Register your models here.
@admin.register(RegistroToma)
class RegistroTomaAdmin(admin.ModelAdmin):
    list_display = ('perfil_salud', 'medicamento','momento', 'hora_programada', 'estado','confirmado_por' ,'dispositivo_offline')
    list_filter = ('estado', 'momento','dispositivo_offline')
    search_fields = ('perfil_salud_nombre_completo', 'medicamento_principio_activo', 'momento', 'hora_programada', 'dosis_aplicada','estado','confirmado_por')
