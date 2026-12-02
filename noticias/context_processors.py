from . import servicios


def mensajeria(request):
    usuario = getattr(request, "user", None)
    if usuario is None or not usuario.is_authenticated:
        return {}
    return {"mensajes_sin_leer": servicios.sin_leer(usuario)}
