from django.contrib import admin
from .models import Hogar, PerfilSalud, MembresiaHogar

@admin.register(Hogar)
class HogarAdmin(admin.ModelAdmin):
    list_display = ('nombre_hogar', 'codigo_invitacion', 'creado_el')
    search_fields = ('nombre_hogar', 'codigo_invitacion')


@admin.register(PerfilSalud)
class PerfilSaludAdmin(admin.ModelAdmin):
    list_display = ('nombre_completo', 'hogar', 'nivel_autonomia', 'contacto_emergencia_nombre','contacto_emergencia_telefono')
    list_filter = ('nivel_autonomia', 'hogar')
    search_fields = ('nombre_completo', 'contacto_emergencia',)


@admin.register(MembresiaHogar)
class MembresiaHogarAdmin(admin.ModelAdmin):
    list_display = ('usuario', 'hogar', 'rol', 'fecha_ingreso')
    list_filter = ('rol', 'hogar')
    search_fields = ('usuario__username', 'hogar__nombre_hogar')