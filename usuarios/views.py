import os
import re
from django import forms
from django.contrib import messages
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render

from .models import Hogar, MembresiaHogar, PerfilSalud

MAX_FOTO_SIZE = 5 * 1024 * 1024  # 5 MB
EXTENSIONES_FOTO_PERMITIDAS = {'.jpg', '.jpeg', '.png', '.webp'}
EMAIL_REGEX = re.compile(r'^[^@\s]+@[^@\s]+\.[^@\s]+$')


def _validar_foto_perfil(archivo):
    """Valida extensión y tamaño de imagen en el servidor."""
    if not archivo:
        return True, None

    if archivo.size <= 0 or archivo.size > MAX_FOTO_SIZE:
        return False, "La foto de perfil debe pesar entre 1 byte y 5 MB."

    ext = os.path.splitext((archivo.name or '').strip())[1].lower()
    if ext not in EXTENSIONES_FOTO_PERMITIDAS:
        permitidas = ", ".join(sorted(EXTENSIONES_FOTO_PERMITIDAS))
        return False, f"Formato de imagen no permitido. Usa: {permitidas}."

    return True, None


class RegistroFamiliarForm(forms.Form):
    nombre_completo = forms.CharField(
        max_length=150,
        label="Tu Nombre Completo",
        widget=forms.TextInput(attrs={
            'class': 'form-control rounded-3 py-2',
            'placeholder': 'Ej: Patricio Araya',
        }),
    )
    email = forms.EmailField(
        required=True,
        label="Correo Electrónico",
        widget=forms.EmailInput(attrs={
            'class': 'form-control rounded-3 py-2',
            'placeholder': 'Ej: patricio@correo.cl',
        }),
    )
    username = forms.CharField(
        max_length=100,
        label="Nombre de Usuario",
        widget=forms.TextInput(attrs={
            'class': 'form-control rounded-3 py-2',
            'placeholder': 'Ej: paraya',
        }),
    )
    password = forms.CharField(
        label="Contraseña",
        widget=forms.PasswordInput(attrs={
            'class': 'form-control rounded-3 py-2',
            'placeholder': '••••••••',
        }),
    )
    modo_hogar = forms.ChoiceField(
        choices=[
            ('CREAR', 'Crear un nuevo Hogar familiar'),
            ('UNIRSE', 'Unirme a un Hogar existente con código'),
        ],
        initial='CREAR',
        widget=forms.RadioSelect(attrs={
            'class': 'form-check-input',
            'onchange': 'toggleModoHogar()',
        }),
    )
    nombre_hogar = forms.CharField(
        max_length=120,
        required=False,
        label="Nombre de tu Hogar Familiar",
        widget=forms.TextInput(attrs={
            'class': 'form-control rounded-3 py-2',
            'placeholder': 'Ej: Familia Araya',
        }),
    )
    codigo_invitacion = forms.CharField(
        max_length=10,
        required=False,
        label="Código de Invitación del Hogar",
        widget=forms.TextInput(attrs={
            'class': 'form-control rounded-3 py-2 text-uppercase',
            'placeholder': 'Ej: A3F9C1',
        }),
    )

    def clean_nombre_completo(self):
        nombre = (self.cleaned_data.get('nombre_completo') or '').strip()
        if not nombre:
            raise forms.ValidationError("Ingresa tu nombre completo.")
        return nombre

    def clean_email(self):
        email = (self.cleaned_data.get('email') or '').strip().lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Ese correo electrónico ya está registrado.")
        return email

    def clean_username(self):
        username = (self.cleaned_data.get('username') or '').strip()
        if not username:
            raise forms.ValidationError("Ingresa un nombre de usuario.")
        if User.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("Ese nombre de usuario ya está en uso.")
        return username

    def clean_password(self):
        password = self.cleaned_data.get('password') or ''
        try:
            validate_password(password)
        except ValidationError as exc:
            raise forms.ValidationError(list(exc.messages))
        return password

    def clean(self):
        cleaned = super().clean()
        modo = cleaned.get('modo_hogar')

        if modo == 'CREAR' and not (cleaned.get('nombre_hogar') or '').strip():
            self.add_error('nombre_hogar', "Ingresa un nombre para tu nuevo hogar.")

        if modo == 'UNIRSE':
            codigo = (cleaned.get('codigo_invitacion') or '').strip().upper()
            if not codigo or not Hogar.objects.filter(codigo_invitacion=codigo).exists():
                self.add_error('codigo_invitacion', "Código de invitación inválido o no encontrado.")
            cleaned['codigo_invitacion'] = codigo

        return cleaned


def registro_usuario_view(request):
    if request.user.is_authenticated:
        return redirect('home')

    if request.method == 'POST':
        form = RegistroFamiliarForm(request.POST)
        if form.is_valid():
            with transaction.atomic():
                nombre_completo = form.cleaned_data['nombre_completo']

                user = User.objects.create_user(
                    username=form.cleaned_data['username'],
                    email=form.cleaned_data['email'],
                    password=form.cleaned_data['password'],
                    first_name=nombre_completo,
                )

                if form.cleaned_data['modo_hogar'] == 'UNIRSE':
                    hogar = Hogar.objects.get(codigo_invitacion=form.cleaned_data['codigo_invitacion'])
                    rol = 'APOYO'
                else:
                    hogar = Hogar.objects.create(
                        nombre_hogar=form.cleaned_data['nombre_hogar'].strip()[:120],
                    )
                    rol = 'ADMIN'

                MembresiaHogar.objects.create(
                    usuario=user,
                    hogar=hogar,
                    rol=rol,
                )

                perfil = PerfilSalud.objects.create(
                    hogar=hogar,
                    nombre_completo=nombre_completo,
                    usuario=user,
                )
                request.session['perfil_activo_id'] = str(perfil.pk)

                login(request, user)
                messages.success(request, "¡Cuenta creada con éxito!")
                return redirect('home')
    else:
        form = RegistroFamiliarForm()

    return render(request, 'registration/registro.html', {'form': form})


def login_usuario_view(request):
    """Inicia sesión y permite mantener la sesión o cerrarla al cerrar el navegador."""
    if request.user.is_authenticated:
        return redirect('home')

    error = None
    if request.method == 'POST':
        username = (request.POST.get('username') or '').strip()[:150]
        password = request.POST.get('password') or ''
        user = authenticate(request, username=username, password=password)

        if user is not None:
            request.session.pop('perfil_activo_id', None)
            login(request, user)
            if request.POST.get('mantener_sesion'):
                request.session.set_expiry(1209600)
            else:
                request.session.set_expiry(0)
            return redirect('home')
        error = "Usuario o contraseña incorrectos."

    return render(request, 'registration/login.html', {'error': error})


@login_required
def logout_usuario_view(request):
    """Cierra la sesión actual limpiando el perfil activo en sesión."""
    if request.method == 'POST':
        request.session.pop('perfil_activo_id', None)
        logout(request)
        return redirect('login')
    return redirect('home')


@login_required
def editar_perfil_view(request, pk):
    """Permite editar datos clínicos, contacto SOS, correo (si tiene usuario) y foto."""
    perfil = get_object_or_404(PerfilSalud, pk=pk)

    pertenece_al_hogar = MembresiaHogar.objects.filter(
        usuario=request.user,
        hogar=perfil.hogar,
    ).exists()
    if not pertenece_al_hogar:
        messages.error(request, "No tienes permiso para editar este perfil.")
        return redirect('/hogar/')

    if request.method == 'POST':
        nuevo_nombre = (request.POST.get('nombre_completo') or '').strip()[:150]
        if not nuevo_nombre:
            messages.error(request, "El nombre completo no puede quedar vacío.")
            return render(request, 'hogar/perfil_editar.html', {'perfil': perfil})

        archivo_foto = request.FILES.get('foto_perfil') or request.FILES.get('foto')
        es_valida_foto, error_foto = _validar_foto_perfil(archivo_foto)
        if not es_valida_foto:
            messages.error(request, error_foto)
            return render(request, 'hogar/perfil_editar.html', {'perfil': perfil})

        nuevo_email = None
        if perfil.usuario and 'email' in request.POST:
            nuevo_email = (request.POST.get('email') or '').strip().lower()[:254]
            if nuevo_email and not EMAIL_REGEX.match(nuevo_email):
                messages.error(request, "Ingresa un correo electrónico válido.")
                return render(request, 'hogar/perfil_editar.html', {'perfil': perfil})

            email_en_uso = (
                User.objects.filter(email__iexact=nuevo_email)
                .exclude(pk=perfil.usuario.pk)
                .exists()
            )
            if nuevo_email and email_en_uso:
                messages.error(request, "Ese correo electrónico ya está en uso por otra cuenta.")
                return render(request, 'hogar/perfil_editar.html', {'perfil': perfil})

        perfil.nombre_completo = nuevo_nombre
        if hasattr(perfil, 'condiciones_medicas'):
            perfil.condiciones_medicas = (request.POST.get('condiciones_medicas') or '').strip()[:500]
        if hasattr(perfil, 'alergias'):
            perfil.alergias = (request.POST.get('alergias') or '').strip()[:500]
        if hasattr(perfil, 'contacto_emergencia_nombre'):
            perfil.contacto_emergencia_nombre = (request.POST.get('contacto_emergencia_nombre') or '').strip()[:150]
        if hasattr(perfil, 'contacto_emergencia_telefono'):
            perfil.contacto_emergencia_telefono = (request.POST.get('contacto_emergencia_telefono') or '').strip()[:40]

        if perfil.usuario and nuevo_email:
            perfil.usuario.email = nuevo_email
            perfil.usuario.save(update_fields=['email'])

        if archivo_foto:
            if hasattr(perfil, 'foto_perfil'):
                perfil.foto_perfil = archivo_foto
            elif hasattr(perfil, 'foto'):
                perfil.foto = archivo_foto

        perfil.save()
        messages.success(request, "Perfil actualizado correctamente.")
        return redirect('/hogar/')

    return render(request, 'hogar/perfil_editar.html', {'perfil': perfil})


@login_required
def eliminar_perfil_hogar_view(request, pk):
    """Elimina una ficha de integrante (PerfilSalud) del hogar del usuario."""
    perfil_obj = get_object_or_404(PerfilSalud, pk=pk)

    membresia = MembresiaHogar.objects.filter(
        usuario=request.user,
        hogar=perfil_obj.hogar,
    ).first()
    if not membresia:
        messages.error(request, "No tienes permiso para realizar esta acción.")
        return redirect('/hogar/')

    if request.method == 'POST':
        if request.session.get('perfil_activo_id') == str(perfil_obj.pk):
            request.session.pop('perfil_activo_id', None)
        perfil_obj.delete()
        messages.success(request, "Ficha eliminada del hogar.")

    return redirect('/hogar/')


@login_required
def eliminar_hogar_view(request, hogar_id):
    """Permite que un ADMIN elimine el hogar mediante confirmación POST."""
    hogar = get_object_or_404(Hogar, pk=hogar_id)
    es_admin = MembresiaHogar.objects.filter(
        usuario=request.user,
        hogar=hogar,
        rol='ADMIN',
    ).exists()

    if not es_admin:
        messages.error(request, "Solo el administrador del hogar puede eliminar la casa.")
        return redirect('/hogar/')

    if request.method == 'POST':
        request.session.pop('perfil_activo_id', None)
        hogar.delete()
        messages.success(request, "Hogar eliminado.")
        return redirect('home')

    return render(request, 'hogar/confirmar_eliminar_hogar.html', {'hogar': hogar})


@login_required
def eliminar_cuenta_view(request):
    """Elimina la cuenta del usuario autenticado tras confirmación POST."""
    if request.method == 'POST':
        with transaction.atomic():
            user = request.user

            membresias_admin = MembresiaHogar.objects.filter(usuario=user, rol='ADMIN')
            for mem in membresias_admin:
                otro = MembresiaHogar.objects.filter(hogar=mem.hogar).exclude(usuario=user).first()
                if otro and not MembresiaHogar.objects.filter(hogar=mem.hogar, rol='ADMIN').exclude(usuario=user).exists():
                    otro.rol = 'ADMIN'
                    otro.save()

            request.session.pop('perfil_activo_id', None)
            logout(request)
            user.delete()
            return redirect('login')

    return render(request, 'registration/confirmar_eliminar_cuenta.html')