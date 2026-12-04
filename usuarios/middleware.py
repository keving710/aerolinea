from django.shortcuts import redirect
from django.urls import reverse


class CambioClaveObligatorioMiddleware:
    """Un administrador con clave temporal solo puede cambiarla o cerrar sesión."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        usuario = request.user
        if usuario.is_authenticated and getattr(usuario, "debe_cambiar_clave", False):
            permitidas = {reverse("usuarios:cambiar_clave"), reverse("usuarios:logout")}
            if request.path not in permitidas and not request.path.startswith(("/static/", "/media/")):
                return redirect("usuarios:cambiar_clave")
        return self.get_response(request)
