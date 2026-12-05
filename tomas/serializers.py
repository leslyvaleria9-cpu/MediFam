from rest_framework import serializers
from .models import RegistroToma
from medicamentos.serializers import MedicamentoSerializer

class RegistroTomaSerializer(serializers.ModelSerializer):
    medicamento_detalle = MedicamentoSerializer(source='medicamento', read_only=True)

    class Meta:
        model = RegistroToma
        fields = ['id', 'perfil_salud', 'medicamento', 'medicamento_detalle', 'hora_programada', 'hora_real_confirmacion', 'estado', 'dispositivo_offline']
        read_only_fields = ['hora_real_confirmacion', 'estado']