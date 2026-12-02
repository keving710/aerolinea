"""Noticias automáticas, suscripción y mensajería."""
from django.db import transaction
from django.db.models import Count, OuterRef, Q, Subquery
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


def conversaciones_de(usuario, estado=""):
    """Conversaciones visibles para `usuario`, anotadas con `ultimo_admin` (¿el último mensaje fue de un administrador?).

    `estado`: "pendiente" (esperan respuesta de un administrador) o "respondida"; vacío trae todas.
    """
    ultimo = Mensaje.objects.filter(conversacion=OuterRef("pk")).order_by("-creado_en", "-pk").values("de_administrador")[:1]
    qs = Conversacion.objects.select_related("usuario").annotate(ultimo_admin=Subquery(ultimo))
    if not es_personal(usuario):
        qs = qs.filter(usuario=usuario)
    if estado == "pendiente":
        qs = qs.filter(ultimo_admin=False)
    elif estado == "respondida":
        qs = qs.filter(ultimo_admin=True)
    return qs


def pendientes(usuario):
    """Conversaciones que esperan respuesta de un administrador (solo para el personal)."""
    return conversaciones_de(usuario, "pendiente").count() if es_personal(usuario) else 0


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
    if mensaje.de_administrador:
        _avisar_respuesta(conversacion, autor)
    return mensaje


def _avisar_respuesta(conversacion, administrador):
    """Correo al cliente cuando un administrador le responde (un fallo de correo no afecta la respuesta)."""
    from django.core.mail import EmailMessage
    from reservas.servicios import _enviar
    cliente = conversacion.usuario
    if not cliente.email:
        return
    cuerpo = (f"Hola {cliente.first_name or cliente.username},\n\n{administrador.nombre_completo} (administrador) respondió tu mensaje "
              f"«{conversacion.asunto}».\nEntra a «Mensajes» en la plataforma para leer la respuesta.\n\nTiquetes aéreos")
    _enviar([EmailMessage(f"Respuesta a tu mensaje: {conversacion.asunto}", cuerpo, to=[cliente.email])])


def marcar_leidos(conversacion, lector):
    """Marca como leído lo que escribió el otro lado."""
    de_admin = not es_personal(lector)
    return conversacion.mensajes.filter(de_administrador=de_admin, leido=False).update(leido=True)
