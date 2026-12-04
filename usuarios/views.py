import logging

from django.contrib import messages
from django.contrib.auth import login, logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.core.mail import send_mail
from django.db import transaction
from django.shortcuts import redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .forms import (
    AdministradorNuevoForm,
    CambioObligatorioForm,
    LoginForm,
    PerfilForm,
    RegistroClienteForm,
    RootCredencialesForm,
)
from .models import Usuario
from .permisos import rol_requerido

logger = logging.getLogger(__name__)


def destino_por_rol(usuario):
    if usuario.es_root:
        return reverse("usuarios:administradores")
    if usuario.es_administrador:
        return reverse("vuelos:lista")
    return reverse("inicio")


PASOS_INICIO = [
    ("bi-search", "Busca", "Consulta vuelos nacionales e internacionales con sus horarios y precios."),
    ("bi-ticket-perforated", "Compra o reserva", "Paga con tu tarjeta o reserva tus tiquetes por 24 horas."),
    ("bi-check2-square", "Haz check-in", "Elige tu silla y descarga tu pasabordo antes de viajar."),
]


def inicio(request):
    from vuelos.catalogo import disponibles
    todos = disponibles()
    contexto = {"vuelos": todos[:6], "hay_mas_vuelos": todos.count() > 6}
    if request.user.is_authenticated and request.user.es_cliente:
        from recomendaciones.servicios import recomendar
        contexto["recomendaciones"] = recomendar(request.user, 3)
    return render(request, "inicio.html", contexto)


def acceso_restringido(request, exception=None):
    return render(request, "403.html", status=403)


def registro(request):
    if request.user.is_authenticated:
        return redirect(destino_por_rol(request.user))
    form = RegistroClienteForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        usuario = form.save()
        login(request, usuario)
        messages.success(request, "¡Registro exitoso! Ya puedes buscar y comprar vuelos.")
        siguiente = request.GET.get("next", "")
        if siguiente and url_has_allowed_host_and_scheme(siguiente, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
            return redirect(siguiente)
        return redirect("inicio")
    return render(request, "usuarios/registro.html", {"form": form})


class IngresarView(LoginView):
    template_name = "usuarios/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True

    def get_success_url(self):
        return self.get_redirect_url() or destino_por_rol(self.request.user)

    def form_valid(self, form):
        # HU 2: mensaje de inicio de sesión exitoso.
        respuesta = super().form_valid(form)
        messages.success(self.request, f"¡Hola, {self.request.user.nombre_completo}! Iniciaste sesión correctamente.")
        return respuesta


@require_POST
def salir(request):
    logout(request)
    messages.info(request, "Cerraste sesión correctamente.")
    return redirect("inicio")


@rol_requerido(Usuario.Rol.CLIENTE, Usuario.Rol.ADMINISTRADOR)
def perfil(request):
    form = PerfilForm(request.POST or None, request.FILES or None, instance=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Tu perfil se guardó correctamente.")
        return redirect("usuarios:perfil")
    return render(request, "usuarios/perfil.html", {"form": form})


@rol_requerido(Usuario.Rol.ROOT)
def root_credenciales(request):
    form = RootCredencialesForm(request.POST or None, instance=request.user)
    if request.method == "POST" and form.is_valid():
        usuario = form.save()
        update_session_auth_hash(request, usuario)
        messages.success(request, "Credenciales actualizadas.")
        return redirect("usuarios:root_credenciales")
    return render(request, "usuarios/root_credenciales.html", {"form": form})


@rol_requerido(Usuario.Rol.ROOT)
def administradores(request):
    lista = Usuario.objects.filter(rol=Usuario.Rol.ADMINISTRADOR).order_by("username")
    return render(request, "usuarios/administradores.html", {"administradores": lista})


@rol_requerido(Usuario.Rol.ROOT)
def administrador_nuevo(request):
    form = AdministradorNuevoForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                admin = form.save()
                _enviar_credenciales(request, admin, form.clave_temporal)
        except Exception:
            # Sin correo no hay forma de entregar la clave temporal: no se crea la cuenta.
            logger.exception("No se pudo enviar el correo con las credenciales del administrador")
            form.add_error("email", "No pudimos enviar el correo. Revisa la dirección e inténtalo de nuevo.")
        else:
            messages.success(request, f"Administrador creado. Enviamos su usuario «{admin.username}» y una contraseña "
                                      f"temporal a {admin.email}.")
            return redirect("usuarios:administradores")
    return render(request, "usuarios/administrador_nuevo.html", {"form": form})


def _enviar_credenciales(request, admin, clave):
    contexto = {"usuario": admin, "clave": clave, "enlace": request.build_absolute_uri(reverse("usuarios:login"))}
    send_mail(
        render_to_string("usuarios/admin_asunto.txt", contexto).strip(),
        render_to_string("usuarios/admin_correo.txt", contexto),
        None, [admin.email], fail_silently=False,
    )


@login_required
def cambiar_clave(request):
    """Primer ingreso de un administrador creado por el root: debe elegir usuario y contraseña definitivos."""
    if not request.user.debe_cambiar_clave:
        return redirect("usuarios:perfil")
    form = CambioObligatorioForm(request.user, request.POST or None)
    if request.method == "POST" and form.is_valid():
        usuario = form.save()
        update_session_auth_hash(request, usuario)
        messages.success(request, "Listo: tu usuario y tu contraseña quedaron actualizados. Completa tu perfil para continuar.")
        return redirect("usuarios:perfil")
    return render(request, "usuarios/cambiar_clave.html", {"form": form})
