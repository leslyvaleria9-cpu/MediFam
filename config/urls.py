from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from usuarios.views import registro_usuario_view

urlpatterns = [
    # 1. Administración de Django
    path('admin/', admin.site.urls),
    path('', include('usuarios.urls')),

    # 2. Autenticación Familiar (Login / Logout / Registro - HU-06)
    path('accounts/login/', auth_views.LoginView.as_view(template_name='registration/login.html'), name='login'),
    path('accounts/logout/', auth_views.LogoutView.as_view(next_page='login'), name='logout'),
    path('accounts/registro/', registro_usuario_view, name='registro'),

    # 3. Recuperación de contraseña por correo
    path(
        'accounts/password_reset/',
        auth_views.PasswordResetView.as_view(
            template_name='registration/password_reset_form.html'
        ),
        name='password_reset',
    ),
    path(
        'accounts/password_reset/done/',
        auth_views.PasswordResetDoneView.as_view(
            template_name='registration/password_reset_done.html'
        ),
        name='password_reset_done',
    ),
    path(
        'accounts/reset/<uidb64>/<token>/',
        auth_views.PasswordResetConfirmView.as_view(
            template_name='registration/password_reset_confirm.html'
        ),
        name='password_reset_confirm',
    ),
    path(
        'accounts/reset/done/',
        auth_views.PasswordResetCompleteView.as_view(
            template_name='registration/password_reset_complete.html'
        ),
        name='password_reset_complete',
    ),

    # 4. Módulos de la Aplicación
    path('', include('tomas.urls')),
    path('medicamentos/', include('medicamentos.urls')),
    path('citas/', include('citas.urls')),
]

# Servir archivos multimedia (fotos de cajas y recetas) en modo desarrollo
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)