from django.conf import settings
from django.db import models


class Chat(models.Model):
    """Conversación con el asistente. Es anónima (por sesión) hasta que el visitante inicia sesión (HU 49)."""
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.CASCADE, related_name="chats")
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-creado", "-pk"]


class ChatMensaje(models.Model):
    class Emisor(models.TextChoices):
        USUARIO = "usuario", "Usuario"
        BOT = "bot", "Asistente"

    chat = models.ForeignKey(Chat, on_delete=models.CASCADE, related_name="mensajes")
    emisor = models.CharField(max_length=7, choices=Emisor.choices)
    texto = models.TextField(max_length=2000)
    enlaces = models.JSONField(default=list, blank=True)   # [{"texto": ..., "url": ...}]
    sugerencias = models.JSONField(default=list, blank=True)  # botones de respuesta rápida (textos)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["creado", "pk"]
