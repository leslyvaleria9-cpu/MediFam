from rest_framework import serializers
from .models import CitaMedica

class CitaMedicaSerializer(serializers.ModelSerializer):
    nombre_familiar = serializers.CharField(source='perfil_salud.nombre_completo', read_only=True)
    nombre_acompanante = serializers.SerializerMethodField()
    tipo_display = serializers.CharField(source='get_tipo_display', read_only=True)

    class Meta:
        model = CitaMedica
        fields = [
            'id',
            'perfil_salud',
            'nombre_familiar',
            'tipo',
            'tipo_display',
            'especialidad_o_centro',
            'fecha_hora',
            'preparacion_previa',
            'acompanante',
            'nombre_acompanante',
            'realizada',
            'observaciones_medico',
            'created_at'
        ]

    def get_nombre_acompanante(self, obj):
        if obj.acompanante:
            return obj.acompanante.get_full_name() or obj.acompanante.username
        return "Sin acompañante asignado"