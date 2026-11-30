from django.conf import settings
from django.db import models
from django.db.models import Q


class Noticia(models.Model):
    """Publicación automática del módulo de noticias (HU 20 y 21)."""

    class Tipo(models.TextChoices):
        VUELO_NUEVO = "vuelo_nuevo", "Vuelo nuevo"
        PROMOCION = "promocion", "Promoción"

    tipo = models.CharField(max_length=12, choices=Tipo.choices)
    vuelo = models.ForeignKey("vuelos.Vuelo", on_delete=models.CASCADE, related_name="noticias")
    titulo = models.CharField(max_length=160)
    texto = models.CharField(max_length=300)
    descuento = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    # Una promoción retirada o reemplazada deja de mostrarse.
    activa = models.BooleanField(default=True)
    creada_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-creada_en", "-pk"]
        constraints = [
            models.CheckConstraint(condition=Q(tipo__in=["vuelo_nuevo", "promocion"]), name="noticia_tipo_valido"),
        ]

    def __str__(self):
        return self.titulo


class Conversacion(models.Model):
    """Hilo de mensajes entre un usuario registrado y los administradores (HU 23 y 54)."""

    class Origen(models.TextChoices):
        USUARIO = "usuario", "Escrita por el usuario"
        CHATBOT = "chatbot", "Derivada del chatbot"

    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="conversaciones")
    asunto = models.CharField(max_length=120)
    origen = models.CharField(max_length=10, choices=Origen.choices, default=Origen.USUARIO)
    creada_en = models.DateTimeField(auto_now_add=True)
    actualizada_en = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-actualizada_en", "-pk"]

    def __str__(self):
        return f"#{self.pk} {self.asunto}"


class Mensaje(models.Model):
    conversacion = models.ForeignKey(Conversacion, on_delete=models.CASCADE, related_name="mensajes")
    autor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    de_administrador = models.BooleanField(default=False)
    texto = models.TextField(max_length=2000)
    creado_en = models.DateTimeField(auto_now_add=True)
    # Lo marca como leído quien está al otro lado de la conversación.
    leido = models.BooleanField(default=False)

    class Meta:
        ordering = ["creado_en", "pk"]
