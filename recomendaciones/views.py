from django.shortcuts import render
from django.views.decorators.cache import never_cache

from usuarios.models import Usuario
from usuarios.permisos import rol_requerido

from . import servicios

SOLO_CLIENTE = rol_requerido(Usuario.Rol.CLIENTE)


@SOLO_CLIENTE
@never_cache
def lista(request):
    """HU 48: recomendaciones en el panel del cliente, aparte de la búsqueda manual."""
    return render(request, "recomendaciones/lista.html", {"recomendaciones": servicios.recomendar(request.user, 12)})
