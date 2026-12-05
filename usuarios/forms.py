import logging
import re
import secrets
from datetime import timedelta

from django import forms
from django.contrib.auth import password_validation
from django.contrib.auth.forms import AuthenticationForm, PasswordResetForm, SetPasswordForm
from django.utils import timezone

from .models import Ciudad, Usuario

OBLIGATORIOS = ["dni", "first_name", "last_name", "fecha_nacimiento", "ciudad_nacimiento", "direccion_facturacion", "genero", "email"]

# HU 1: mensaje claro cuando ya existe una cuenta con esas credenciales.
DUPLICADOS = {
    "dni": {"unique": "Ya existe una cuenta registrada con este documento de identidad."},
    "email": {"unique": "Ya existe una cuenta registrada con este correo electrónico."},
    "username": {"unique": "Ya existe una cuenta con este usuario (ID). Elige otro."},
}


def _correo_libre(form):
    """El correo se guarda en minúsculas y no puede repetirse sin importar mayúsculas."""
    correo = (form.cleaned_data.get("email") or "").strip().lower()
    if correo and Usuario.objects.filter(email__iexact=correo).exclude(pk=form.instance.pk).exists():
        raise forms.ValidationError(DUPLICADOS["email"]["unique"])
    return correo


class LoginForm(AuthenticationForm):
    """Bloquea el usuario unos minutos tras varios intentos fallidos seguidos (fuerza bruta básica)."""

    MAX_INTENTOS = 5
    BLOQUEO_MINUTOS = 10

    username = forms.CharField(label="Usuario (ID)", widget=forms.TextInput(attrs={"autofocus": True}))
    password = forms.CharField(label="Contraseña", strip=False, widget=forms.PasswordInput)

    error_messages = {
        "invalid_login": "Usuario o contraseña incorrectos.",
        "inactive": "Esta cuenta está inactiva.",
    }

    def clean(self):
        nombre = self.cleaned_data.get("username")
        usuario = Usuario.objects.filter(username__iexact=nombre).first() if nombre else None
        if usuario and usuario.bloqueado_hasta and usuario.bloqueado_hasta > timezone.now():
            minutos = max(1, -(-int((usuario.bloqueado_hasta - timezone.now()).total_seconds()) // 60))
            raise forms.ValidationError(
                f"Demasiados intentos fallidos. Por seguridad, espera {minutos} minuto(s) antes de volver a intentar.",
                code="bloqueado",
            )
        try:
            datos = super().clean()
        except forms.ValidationError:
            if usuario:
                self._registrar_intento_fallido(usuario)
            raise
        if usuario and (usuario.intentos_fallidos or usuario.bloqueado_hasta):
            Usuario.objects.filter(pk=usuario.pk).update(intentos_fallidos=0, bloqueado_hasta=None)
        return datos

    def _registrar_intento_fallido(self, usuario):
        usuario.refresh_from_db(fields=["intentos_fallidos"])
        usuario.intentos_fallidos += 1
        if usuario.intentos_fallidos >= self.MAX_INTENTOS:
            usuario.bloqueado_hasta = timezone.now() + timedelta(minutes=self.BLOQUEO_MINUTOS)
        usuario.save(update_fields=["intentos_fallidos", "bloqueado_hasta"])


class RecuperarForm(PasswordResetForm):
    """Recuperar la contraseña por correo. Solo clientes y administradores: la cuenta root se gestiona en
    «Credenciales». Nunca revela si el correo existe, y un fallo del correo no debe delatarlo ni dar error."""
    email = forms.EmailField(label="Correo electrónico", max_length=254,
                             widget=forms.EmailInput(attrs={"autocomplete": "email", "autofocus": True}))

    def get_users(self, email):
        return (u for u in super().get_users(email) if u.rol in (Usuario.Rol.CLIENTE, Usuario.Rol.ADMINISTRADOR))

    def send_mail(self, *args, **kwargs):
        try:
            super().send_mail(*args, **kwargs)
        except Exception:  # pragma: no cover - depende del servidor de correo
            logging.getLogger(__name__).exception("No se pudo enviar el correo de recuperación de contraseña")


class NuevaClaveForm(SetPasswordForm):
    new_password1 = forms.CharField(label="Nueva contraseña", strip=False, widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
                                    help_text=password_validation.password_validators_help_text_html())
    new_password2 = forms.CharField(label="Confirma la nueva contraseña", strip=False,
                                    widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))

    def save(self, commit=True):
        self.user.debe_cambiar_clave = False
        return super().save(commit)


class _ClavesMixin:
    """Valida dos campos de contraseña iguales y seguros."""

    def clean_claves(self, campo1="password1", campo2="password2"):
        p1 = self.cleaned_data.get(campo1)
        p2 = self.cleaned_data.get(campo2)
        if p1 and p2 and p1 != p2:
            self.add_error(campo2, "Las contraseñas no coinciden.")
        elif p1:
            try:
                password_validation.validate_password(p1, getattr(self, "usuario", None))
            except forms.ValidationError as e:
                self.add_error(campo1, e)


class RegistroClienteForm(_ClavesMixin, forms.ModelForm):
    password1 = forms.CharField(
        label="Contraseña", strip=False, widget=forms.PasswordInput,
        help_text=password_validation.password_validators_help_text_html(),
    )
    password2 = forms.CharField(label="Confirmar contraseña", strip=False, widget=forms.PasswordInput)

    field_order = ["dni", "first_name", "last_name", "fecha_nacimiento", "ciudad_nacimiento",
                   "direccion_facturacion", "genero", "email", "username", "password1", "password2", "foto"]

    class Meta:
        model = Usuario
        fields = ["dni", "first_name", "last_name", "fecha_nacimiento", "ciudad_nacimiento", "direccion_facturacion", "genero", "email", "username", "foto"]
        widgets = {"fecha_nacimiento": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")}
        labels = {"username": "Usuario (ID)"}
        help_texts = {"username": "Con este usuario iniciarás sesión."}
        error_messages = DUPLICADOS

    def clean_email(self):
        return _correo_libre(self)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for nombre in OBLIGATORIOS:
            self.fields[nombre].required = True
        self.fields["ciudad_nacimiento"].queryset = Ciudad.objects.select_related("departamento")
        self.fields["ciudad_nacimiento"].empty_label = "Selecciona una ciudad"
        self.fields["foto"].required = False
        self.fields["foto"].widget = forms.FileInput(attrs={"accept": ".jpg,.jpeg,.png"})

    def clean(self):
        datos = super().clean()
        # Usuario temporal para que la contraseña no se parezca a sus datos personales.
        self.usuario = Usuario(
            username=datos.get("username", ""),
            first_name=datos.get("first_name", ""),
            last_name=datos.get("last_name", ""),
            email=datos.get("email"),
        )
        self.clean_claves()
        return datos

    def save(self, commit=True):
        usuario = super().save(commit=False)
        usuario.rol = Usuario.Rol.CLIENTE
        usuario.set_password(self.cleaned_data["password1"])
        if commit:
            usuario.save()
        return usuario


class PerfilForm(forms.ModelForm):
    """Perfil de clientes y administradores (HU 6 y HU 7). La foto es opcional."""

    class Meta:
        model = Usuario
        fields = ["dni", "first_name", "last_name", "fecha_nacimiento", "ciudad_nacimiento", "direccion_facturacion", "genero", "email", "foto"]
        widgets = {"fecha_nacimiento": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")}
        error_messages = DUPLICADOS

    def clean_email(self):
        return _correo_libre(self)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for nombre in OBLIGATORIOS:
            self.fields[nombre].required = True
        self.fields["ciudad_nacimiento"].queryset = Ciudad.objects.select_related("departamento")
        self.fields["ciudad_nacimiento"].empty_label = "Selecciona una ciudad"
        self.fields["foto"].required = False
        self.fields["foto"].widget = forms.FileInput(attrs={"accept": ".jpg,.jpeg,.png"})


class RootCredencialesForm(_ClavesMixin, forms.ModelForm):
    """El root solo puede cambiar su ID (usuario) y su contraseña (HU 4)."""

    password_actual = forms.CharField(label="Contraseña actual", strip=False, widget=forms.PasswordInput)
    password1 = forms.CharField(
        label="Nueva contraseña", strip=False, required=False, widget=forms.PasswordInput,
        help_text="Déjala vacía si solo quieres cambiar el usuario.",
    )
    password2 = forms.CharField(
        label="Confirmar nueva contraseña", strip=False, required=False, widget=forms.PasswordInput
    )

    class Meta:
        model = Usuario
        fields = ["username"]
        labels = {"username": "Usuario (ID)"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.usuario = self.instance

    def clean_password_actual(self):
        actual = self.cleaned_data["password_actual"]
        if not self.instance.check_password(actual):
            raise forms.ValidationError("La contraseña actual no es correcta.")
        return actual

    def clean(self):
        datos = super().clean()
        self.clean_claves()
        return datos

    def save(self, commit=True):
        usuario = super().save(commit=False)
        if self.cleaned_data.get("password1"):
            usuario.set_password(self.cleaned_data["password1"])
        if commit:
            usuario.save()
        return usuario


class AdministradorNuevoForm(forms.ModelForm):
    """El root crea administradores solo con su correo (HU 5): el sistema genera el usuario y una
    contraseña temporal y se los envía por correo."""

    class Meta:
        model = Usuario
        fields = ["email"]
        labels = {"email": "Correo del administrador"}
        error_messages = {"email": DUPLICADOS["email"]}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["email"].required = True
        self.clave_temporal = None

    def clean_email(self):
        return _correo_libre(self)

    def save(self, commit=True):
        usuario = super().save(commit=False)
        usuario.rol = Usuario.Rol.ADMINISTRADOR
        usuario.username = usuario_disponible(usuario.email)
        self.clave_temporal = clave_temporal()
        usuario.set_password(self.clave_temporal)
        usuario.debe_cambiar_clave = True
        if commit:
            usuario.save()
        return usuario


def usuario_disponible(correo):
    """Usuario (ID) a partir de la parte local del correo, sin repetirse."""
    base = re.sub(r"[^a-z0-9._-]", "", correo.split("@")[0].lower())[:40] or "admin"
    if len(base) < 3:
        base = f"admin{base}"
    candidato, n = base, 1
    while Usuario.objects.filter(username__iexact=candidato).exists():
        n += 1
        candidato = f"{base}{n}"
    return candidato


def clave_temporal(largo=12):
    """Contraseña temporal aleatoria con mayúsculas, minúsculas y dígitos (sin caracteres ambiguos)."""
    grupos = ["ABCDEFGHJKLMNPQRSTUVWXYZ", "abcdefghijkmnpqrstuvwxyz", "23456789"]
    todos = "".join(grupos)
    letras = [secrets.choice(g) for g in grupos] + [secrets.choice(todos) for _ in range(largo - len(grupos))]
    secrets.SystemRandom().shuffle(letras)
    return "".join(letras)


class CambioObligatorioForm(_ClavesMixin, forms.Form):
    """Primer ingreso del administrador: elige su usuario y su contraseña definitivos."""

    username = forms.CharField(label="Nuevo usuario (ID)", max_length=150,
                               help_text="Puedes conservar el que te asignamos o elegir otro.")
    password_actual = forms.CharField(label="Contraseña temporal", strip=False, widget=forms.PasswordInput)
    password1 = forms.CharField(label="Nueva contraseña", strip=False, widget=forms.PasswordInput,
                                help_text=password_validation.password_validators_help_text_html())
    password2 = forms.CharField(label="Confirmar nueva contraseña", strip=False, widget=forms.PasswordInput)

    def __init__(self, usuario, *args, **kwargs):
        self.usuario = usuario
        super().__init__(*args, **kwargs)
        self.fields["username"].initial = usuario.username

    def clean_username(self):
        nombre = self.cleaned_data["username"].strip()
        if Usuario.objects.filter(username__iexact=nombre).exclude(pk=self.usuario.pk).exists():
            raise forms.ValidationError(DUPLICADOS["username"]["unique"])
        Usuario._meta.get_field("username").run_validators(nombre)
        return nombre

    def clean_password_actual(self):
        if not self.usuario.check_password(self.cleaned_data["password_actual"]):
            raise forms.ValidationError("La contraseña temporal no es correcta.")
        return self.cleaned_data["password_actual"]

    def clean(self):
        datos = super().clean()
        if datos.get("password1") and datos.get("password1") == datos.get("password_actual"):
            self.add_error("password1", "La nueva contraseña debe ser distinta de la temporal.")
        else:
            self.clean_claves()
        return datos

    def save(self):
        self.usuario.username = self.cleaned_data["username"]
        self.usuario.set_password(self.cleaned_data["password1"])
        self.usuario.debe_cambiar_clave = False
        self.usuario.save()
        return self.usuario
