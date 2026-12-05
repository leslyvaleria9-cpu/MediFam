from django.contrib import admin
from .models import CitaMedica

# Register your models here.
@admin.register(CitaMedica)
class CitaMedicaAdmin(admin.ModelAdmin):
    list_display = ('perfil_salud', 'tipo', 'especialidad_o_centro', 'fecha_hora', 'acompanante', 'realizada')
    list_filter = ('tipo', 'realizada', 'fecha_hora')
    search_fields = ('perfil_salud_nombre_completo', 'especialidad_o_centro','preparacion_previa')
    