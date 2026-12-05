from django.urls import path
from .views import editar_perfil_view,eliminar_cuenta_view,eliminar_hogar_view, registro_usuario_view

urlpatterns = [
    path('registro/', registro_usuario_view, name='registro'),
    path('hogar/perfil/<uuid:pk>/editar/', editar_perfil_view, name='perfil-editar'),
    path('hogar/<uuid:hogar_id>/eliminar/', eliminar_hogar_view, name='hogar-eliminar'),
    path('cuenta/eliminar/', eliminar_cuenta_view, name='cuenta-eliminar'),

]