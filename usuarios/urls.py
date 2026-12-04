from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy
from django.views.generic import TemplateView

from . import views
from .forms import NuevaClaveForm, RecuperarForm

app_name = "usuarios"

urlpatterns = [
    path("registro/", views.registro, name="registro"),
    path("ingresar/", views.IngresarView.as_view(), name="login"),
    path("salir/", views.salir, name="logout"),
    path("recuperar/", auth_views.PasswordResetView.as_view(
        template_name="usuarios/recuperar.html", form_class=RecuperarForm,
        email_template_name="usuarios/recuperar_correo.txt", subject_template_name="usuarios/recuperar_asunto.txt",
        success_url=reverse_lazy("usuarios:recuperar_enviado")), name="recuperar"),
    path("recuperar/enviado/", TemplateView.as_view(template_name="usuarios/recuperar_enviado.html"), name="recuperar_enviado"),
    path("recuperar/listo/", TemplateView.as_view(template_name="usuarios/recuperar_listo.html"), name="recuperar_listo"),
    path("recuperar/<uidb64>/<token>/", auth_views.PasswordResetConfirmView.as_view(
        template_name="usuarios/recuperar_nueva.html", form_class=NuevaClaveForm,
        success_url=reverse_lazy("usuarios:recuperar_listo")), name="recuperar_confirmar"),
    path("perfil/", views.perfil, name="perfil"),
    path("cambiar-clave/", views.cambiar_clave, name="cambiar_clave"),
    path("root/credenciales/", views.root_credenciales, name="root_credenciales"),
    path("root/administradores/", views.administradores, name="administradores"),
    path("root/administradores/nuevo/", views.administrador_nuevo, name="administrador_nuevo"),
]
