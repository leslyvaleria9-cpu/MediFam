from django.urls import path
from .views import CitasProximasAPIView, citas_view, agenda_completa_view, eliminar_cita_view

urlpatterns = [
    path('api/v1/citas/proximas/', CitasProximasAPIView.as_view(), name='citas-proximas'),
    path('citas/', citas_view, name='citas-lista'),
    path('agenda/', agenda_completa_view, name='agenda-completa'),
    path('eliminar-cita/<uuid:pk>/', eliminar_cita_view, name='eliminar-cita'),
]   