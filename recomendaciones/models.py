from django.conf import settings
from django.db import models


class BusquedaReciente(models.Model):
    """Búsqueda manual de un cliente autenticado; alimenta las recomendaciones (HU 47)."""
    usuario = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="busquedas_recientes")
    origen = models.CharField(max_length=60, blank=True)
    destino = models.CharField(max_length=60, blank=True)
    tipo = models.CharField(max_length=15, blank=True)
    creado = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-creado", "-pk"]
        indexes = [models.Index(fields=["usuario", "-creado"])]

    def __str__(self):
        return f"{self.usuario_id}: {self.origen or '*'} → {self.destino or '*'}"
