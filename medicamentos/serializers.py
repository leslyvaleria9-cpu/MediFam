from rest_framework import serializers
from .models import Medicamento, InventarioStock

class InventarioStockSerializer(serializers.ModelSerializer):
    umbral_dinamico = serializers.ReadOnlyField()
    dias_restantes = serializers.ReadOnlyField()
    stock_bajo = serializers.SerializerMethodField()
    por_vencer = serializers.SerializerMethodField()

    class Meta:
        model = InventarioStock
        fields = [
            'id', 
            'cantidad_actual', 
            'dias_margen_alerta',              
            'fecha_vencimiento', 
            'umbral_dinamico', 
            'dias_restantes', 
            'stock_bajo',
            'por_vencer'
        ]

    def get_stock_bajo(self, obj):
        return obj.evaluar_stock_bajo()

    def get_por_vencer(self, obj):
        return obj.evaluar_vencimiento_proximo()

class MedicamentoSerializer(serializers.ModelSerializer):
    stock = InventarioStockSerializer(read_only=True)
    nombre_visual = serializers.SerializerMethodField()

    class Meta:
        model = Medicamento
        fields = [
            'id', 
            'hogar', 
            'nombre_comercial', 
            'principio_activo', 
            'nombre_visual', 
            'dosis_diaria', 
            'foto', 
            'stock'
        ]

    def get_nombre_visual(self, obj):
        return str(obj)