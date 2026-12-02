from django.contrib import messages
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods, require_POST

from usuarios.models import Usuario
from usuarios.permisos import rol_requerido

from . import servicios
from .forms import NuevaConversacionForm, RespuestaForm

REGISTRADOS = rol_requerido(Usuario.Rol.CLIENTE, Usuario.Rol.ADMINISTRADOR)
CON_MENSAJES = rol_requerido(Usuario.Rol.CLIENTE, Usuario.Rol.ADMINISTRADOR, Usuario.Rol.ROOT)


@REGISTRADOS
def inicio(request):
    ve_promociones = servicios.puede_ver_promociones(request.user)
    return render(request, "noticias/inicio.html", {
        "novedades": servicios.novedades(), "ve_promociones": ve_promociones,
        "promociones": servicios.promociones_vigentes() if ve_promociones else [],
    })


@rol_requerido(Usuario.Rol.CLIENTE)
@require_POST
def suscripcion(request):
    suscrito = servicios.cambiar_suscripcion(request.user, request.POST.get("accion") == "suscribir")
    messages.success(request, "Te suscribiste: recibirás las promociones en el módulo de noticias." if suscrito
                     else "Cancelaste tu suscripción: ya no recibirás las promociones.")
    return redirect("usuarios:perfil" if request.POST.get("volver") == "perfil" else "noticias:inicio")


@CON_MENSAJES
def mensajes(request):
    estado = request.GET.get("estado", "")
    estado = estado if estado in ("pendiente", "respondida") else ""
    pagina = Paginator(servicios.conversaciones_de(request.user, estado), 15).get_page(request.GET.get("page"))
    return render(request, "noticias/mensajes.html", {
        "page_obj": pagina, "personal": servicios.es_personal(request.user), "estado": estado,
        "pendientes": servicios.pendientes(request.user)})


@rol_requerido(Usuario.Rol.CLIENTE)
@require_http_methods(["GET", "POST"])
def mensaje_nuevo(request):
    form = NuevaConversacionForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        c = servicios.crear_conversacion(request.user, form.cleaned_data["asunto"], form.cleaned_data["texto"])
        messages.success(request, "Enviamos tu mensaje a los administradores. Verás la respuesta en esta misma conversación.")
        return redirect("noticias:conversacion", pk=c.pk)
    return render(request, "noticias/mensaje_nuevo.html", {"form": form})


@CON_MENSAJES
@require_http_methods(["GET", "POST"])
def conversacion(request, pk):
    c = get_object_or_404(servicios.conversaciones_de(request.user), pk=pk)
    personal = servicios.es_personal(request.user)
    form = RespuestaForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        servicios.responder(c, request.user, form.cleaned_data["texto"])
        if personal:
            messages.success(request, "Respuesta enviada. Avisamos al cliente por correo.")
        return redirect("noticias:conversacion", pk=c.pk)
    servicios.marcar_leidos(c, request.user)
    return render(request, "noticias/conversacion.html", {
        "c": c, "form": form, "mensajes": c.mensajes.select_related("autor"), "personal": servicios.es_personal(request.user)})
