from django.db.models.signals import post_save
from django.dispatch import receiver

from vuelos.models import Vuelo


@receiver(post_save, sender=Vuelo, dispatch_uid="noticia_vuelo_nuevo")
def noticia_de_vuelo_nuevo(sender, instance, created, raw=False, **kwargs):
    """HU 20: al programarse un vuelo, la noticia aparece sin acción del administrador."""
    if created and not raw:
        from . import servicios
        servicios.publicar_vuelo_nuevo(instance)
