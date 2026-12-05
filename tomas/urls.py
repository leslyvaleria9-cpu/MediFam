from django.urls import path
from .views import (
    ConfirmarTomaAPIView,
    TomasHoyAPIView,
    hogar_view,
    index_view,
    reset_toma_test_view,
)

urlpatterns = [
    path('', index_view, name='home'),
    path('api/v1/tomas/hoy/', TomasHoyAPIView.as_view(), name='tomas-hoy'),
    path(
        'api/v1/tomas/<uuid:toma_id>/confirmar/',
        ConfirmarTomaAPIView.as_view(),
        name='confirmar-toma',
    ),
    path('hogar/', hogar_view, name='hogar_resumen'),
    path(
        'tomas/<uuid:pk>/reset/', reset_toma_test_view, name='reset-toma-test'
    ),
]