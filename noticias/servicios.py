"""Noticias automáticas, suscripción y mensajería."""
from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone
from django.utils.formats import number_format

from vuelos.catalogo import disponibles
from vuelos.models import Vuelo

from .models import Conversacion, Mensaje, Noticia


def publicar_vuelo_nuevo(vuelo):
    """HU 20: noticia con fecha, hora, origen y destino del vuelo programado."""
    if Noticia.objects.filter(vuelo=vuelo, tipo=Noticia.Tipo.VUELO_NUEVO).exists():
        return None
    return Noticia.objects.create(
        vuelo=vuelo, tipo=Noticia.Tipo.VUELO_NUEVO, titulo=f"Nuevo vuelo {vuelo.origen} → {vuelo.destino}",
        texto=f"Vuelo {vuelo.codigo} · sale el {vuelo.salida_local} (hora de {vuelo.origen}) · "
              f"{vuelo.origen} → {vuelo.destino}.")


def publicar_promocion(vuelo):
    """HU 21: publica la promoción vigente del vuelo; si se retira, deja de mostrarse."""
    with transaction.atomic():
        Noticia.objects.filter(vuelo=vuelo, tipo=Noticia.Tipo.PROMOCION, activa=True).update(activa=False)
        if vuelo.descuento_porcentaje <= 0:
            return None
        precio = number_format(vuelo.costo_vigente, 0, force_grouping=True)
        return Noticia.objects.create(
            vuelo=vuelo, tipo=Noticia.Tipo.PROMOCION, descuento=vuelo.descuento_porcentaje,
            titulo=f"{vuelo.descuento_porcentaje.normalize():f}% de descuento en {vuelo.origen} → {vuelo.destino}",
            texto=f"Vuelo {vuelo.codigo} · sale el {vuelo.salida_local} · ahora COP {precio} por persona.")


def novedades(limite=20):
    """Vuelos nuevos que todavía se pueden comprar."""
    return (Noticia.objects.filter(tipo=Noticia.Tipo.VUELO_NUEVO, vuelo__estado=Vuelo.Estado.PROGRAMADO,
                                   vuelo__salida__gt=timezone.now()).select_related("vuelo")[:limite])


def promociones_vigentes():
    """HU 22: vuelos con descuento que aún tienen cupos, con su anuncio."""
    vuelos = disponibles().filter(descuento_porcentaje__gt=0).order_by("salida")
    return vuelos


def puede_ver_promociones(usuario):
    """Solo los usuarios suscritos reciben las promociones (HU 8 y 22); el administrador las gestiona."""
    return usuario.is_authenticated and (usuario.es_administrador or (usuario.es_cliente and usuario.suscrito_noticias))


def cambiar_suscripcion(usuario, suscrito):
    usuario.suscrito_noticias = bool(suscrito)
    usuario.save(update_fields=["suscrito_noticias"])
    return usuario.suscrito_noticias


# ---------------------------------------------------------------- mensajería
def es_personal(usuario):
    return usuario.is_authenticated and (usuario.es_administrador or usuario.es_root)


def conversaciones_de(usuario):
    qs = Conversacion.objects.select_related("usuario")
    return qs if es_personal(usuario) else qs.filter(usuario=usuario)


def sin_leer(usuario):
    """Mensajes que esperan lectura de este usuario (clientes) o de los administradores."""
    if not usuario.is_authenticated:
        return 0
    if es_personal(usuario):
        return Mensaje.objects.filter(de_administrador=False, leido=False).count()
    if usuario.es_cliente:
        return Mensaje.objects.filter(conversacion__usuario=usuario, de_administrador=True, leido=False).count()
    return 0


@transaction.atomic
def crear_conversacion(usuario, asunto, texto, origen=Conversacion.Origen.USUARIO):
    conversacion = Conversacion.objects.create(usuario=usuario, asunto=asunto.strip()[:120], origen=origen)
    Mensaje.objects.create(conversacion=conversacion, autor=usuario, texto=texto.strip())
    return conversacion


@transaction.atomic
def responder(conversacion, autor, texto):
    mensaje = Mensaje.objects.create(conversacion=conversacion, autor=autor, texto=texto.strip(),
                                     de_administrador=es_personal(autor))
    conversacion.save(update_fields=["actualizada_en"])
    return mensaje


def marcar_leidos(conversacion, lector):
    """Marca como leído lo que escribió el otro lado."""
    de_admin = not es_personal(lector)
    return conversacion.mensajes.filter(de_administrador=de_admin, leido=False).update(leido=True)
