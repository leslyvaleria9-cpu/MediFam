from django.contrib import admin
from .models import Medicamento, InventarioStock

# Register your models here.
class InventarioStockInline (admin.StackedInline):
    model = InventarioStock
    can_delete = False
    verbose_name_plural = 'Stock en Botiquín'

@admin.register(Medicamento)
class MedicamentoAdmin(admin.ModelAdmin):
    list_display = ('__str__', 'hogar', 'dosis_diaria', 'obtener_stock','obtener_cobertura','estado_alerta')
    list_filter = ('hogar',)
    search_fields = ('principio_activo', 'nombre_comercial')
    inlines  = [InventarioStockInline]

    def obtener_stock(self, obj):
        return obj.stock.cantidad_actual if hasattr(obj, 'stock') else 0
    obtener_stock.short_description = 'Stock Actual'

    def obtener_cobertura(self, obj):
        if hasattr(obj, 'stock'):
            return f"{obj.stock.dias_restantes} días"
        return "Sin stock"
    obtener_cobertura.short_description = 'Días Restantes'

    def estado_alerta(self,obj):
        if hasattr(obj, 'stock'):
            return "STOCK BAJO" if obj.stock.evaluar_stock_bajo() else "ÓPTIMO"
        return "N/A"
    estado_alerta.short_description = 'Alerta'
        
