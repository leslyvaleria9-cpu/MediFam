from django.urls import path
from .views import (
    MedicamentosStockAPIView,
    botiquin_view,
    editar_medicamento_view,
    eliminar_medicamento_view,
    recetas_repositorio_view,
)

urlpatterns = [
    path('api/v1/medicamentos/stock/', MedicamentosStockAPIView.as_view(), name='medicamentos-stock'),
    path('recetas/', recetas_repositorio_view, name='recetas-repositorio'),
    path('botiquin/', botiquin_view, name='botiquin-lista'),
    path('botiquin/<uuid:pk>/editar/', editar_medicamento_view, name='editar-medicamento'),
    path('botiquin/<uuid:pk>/eliminar/', eliminar_medicamento_view, name='eliminar-medicamento'),
]