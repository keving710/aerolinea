from django.core.exceptions import PermissionDenied
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.clickjacking import xframe_options_sameorigin
from django.views.decorators.http import require_http_methods, require_POST

from . import motor
from .models import Chat, ChatMensaje

CLAVE = "chat_id"


def _permitido(request):
    """Visitantes y clientes. Root y administradores no usan el asistente."""
    u = request.user
    if u.is_authenticated and not u.es_cliente:
        raise PermissionDenied


def chat_actual(request, crear=True):
    """Historial de la sesión (HU 49): del visitante por sesión, del cliente por su cuenta."""
    user = request.user
    chat = None
    pk = request.session.get(CLAVE)
    if pk:
        chat = Chat.objects.filter(pk=pk).first()
        if chat and chat.usuario_id and chat.usuario_id != getattr(user, "pk", None):
            chat = None
    if chat is None and user.is_authenticated:
        chat = Chat.objects.filter(usuario=user).first()
    if chat is None and crear:
        chat = Chat.objects.create(usuario=user if user.is_authenticated else None)
    if chat is not None:
        if user.is_authenticated and chat.usuario_id is None:
            chat.usuario = user
            chat.save(update_fields=["usuario"])
        request.session[CLAVE] = chat.pk
    return chat


def _ajax(request):
    return request.headers.get("x-requested-with") == "XMLHttpRequest"


@require_http_methods(["GET", "POST"])
@never_cache
@xframe_options_sameorigin
def conversar(request):
    _permitido(request)
    chat = chat_actual(request)
    if request.method == "POST":
        texto = (request.POST.get("texto") or "").strip()[:motor.MAX_TEXTO]
        if texto:
            respuesta = motor.responder(request.user, chat, texto)
            ChatMensaje.objects.create(chat=chat, emisor=ChatMensaje.Emisor.USUARIO, texto=texto)
            ChatMensaje.objects.create(chat=chat, emisor=ChatMensaje.Emisor.BOT, texto=respuesta.texto, enlaces=respuesta.enlaces,
                                      sugerencias=respuesta.sugerencias)
            if _ajax(request):
                return JsonResponse({"texto": respuesta.texto, "enlaces": respuesta.enlaces, "sugerencias": respuesta.sugerencias})
        elif _ajax(request):
            return JsonResponse({"error": "Escribe un mensaje."}, status=400)
        return redirect(request.get_full_path())
    embebido = request.GET.get("embebido") == "1"
    return render(request, "chatbot/chat.html", {
        "mensajes": chat.mensajes.all(), "max_texto": motor.MAX_TEXTO, "embebido": embebido,
        "plantilla": "chatbot/embebido.html" if embebido else "base.html"})


@require_POST
def nueva(request):
    _permitido(request)
    chat = Chat.objects.create(usuario=request.user if request.user.is_authenticated else None)
    request.session[CLAVE] = chat.pk
    return redirect(reverse("chatbot:chat") + ("?embebido=1" if request.POST.get("embebido") == "1" else ""))
