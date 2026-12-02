"""Check-in, mapa de sillas y cambio de silla (HU 40–45).

Un tiquete puede hacer check-in si pertenece a una compra confirmada (no a una reserva sin pagar),
está activo, su vuelo no fue cancelado ni ha salido, aún no lo hizo y estamos dentro de la ventana:
desde 48 horas y hasta CIERRE_MINUTOS antes del despegue (valor por defecto 60; el PDF lo deja por
definir con el Product Owner).
"""
import logging
import re
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.core.mail import EmailMessage, get_connection
from django.db import IntegrityError, transaction
from django.utils import timezone

from vuelos import reglas
from vuelos.models import Vuelo

from .models import Reserva, Tiquete

logger = logging.getLogger(__name__)

APERTURA_HORAS = 48
CIERRE_MINUTOS = 60  # «X minutos» antes del despegue: pendiente de definir con el Product Owner.


def ventana(vuelo):
    """(apertura, cierre) del check-in de un vuelo."""
    return vuelo.salida - timedelta(hours=APERTURA_HORAS), vuelo.salida - timedelta(minutes=CIERRE_MINUTOS)


def _hora(dt, vuelo):
    return reglas.formatear(dt, vuelo.zona_origen)


def motivo_no_permitido(tiquete, ahora=None):
    """HU 40: texto con el motivo, o '' si el check-in está permitido."""
    ahora = ahora or timezone.now()
    vuelo = tiquete.vuelo
    if tiquete.estado != Tiquete.Estado.ACTIVO:
        return "Este tiquete está cancelado."
    if tiquete.reserva.estado == Reserva.Estado.RESERVADA:
        return "Este tiquete pertenece a una reserva sin pagar: el check-in solo aplica a compras confirmadas."
    if tiquete.reserva.estado != Reserva.Estado.COMPRADA:
        return "Este tiquete no pertenece a una compra vigente."
    if vuelo.estado == Vuelo.Estado.CANCELADO:
        return "El vuelo fue cancelado."
    if vuelo.estado == Vuelo.Estado.REALIZADO or vuelo.salida <= ahora:
        return "El vuelo ya salió."
    if tiquete.checkin_completado:
        return "El check-in de este tiquete ya se completó."
    apertura, cierre = ventana(vuelo)
    if ahora < apertura:
        return f"El check-in abre el {_hora(apertura, vuelo)} (hora de {vuelo.origen}), {APERTURA_HORAS} horas antes del vuelo."
    if ahora > cierre:
        return f"El check-in cerró el {_hora(cierre, vuelo)} (hora de {vuelo.origen}), {CIERRE_MINUTOS} minutos antes del despegue."
    return ""


# ------------------------------------------------------------------ búsqueda
def _normalizar(texto):
    return re.sub(r"\s+", "", (texto or "").strip()).upper()


def _sin_tildes(texto):
    import unicodedata
    base = unicodedata.normalize("NFD", (texto or "").strip().lower())
    return " ".join("".join(c for c in base if unicodedata.category(c) != "Mn").split())


def buscar_rapido(texto, apellido=""):
    """HU 41: tiquetes vigentes de un código de reserva (RES-XXXXXXXX) o de un documento de viajero.

    Como cualquier cliente puede usar la búsqueda, se exige además el apellido de un viajero de esa reserva
    (o del titular del documento), sin importar tildes ni mayúsculas.
    """
    clave, apellido = _normalizar(texto), _sin_tildes(apellido)
    if not clave or len(apellido) < 2:
        return Tiquete.objects.none()
    base = (Tiquete.objects.filter(estado=Tiquete.Estado.ACTIVO,
                                   reserva__estado__in=[Reserva.Estado.COMPRADA, Reserva.Estado.RESERVADA])
            .select_related("reserva", "vuelo").order_by("vuelo__salida", "pk"))
    if clave.startswith("RES-"):
        candidatos = base.filter(reserva__codigo=clave)
        if not any(apellido in _sin_tildes(t.apellidos) for t in candidatos):
            return Tiquete.objects.none()
        return candidatos
    return base.filter(pk__in=[t.pk for t in base.filter(documento__iexact=clave) if apellido in _sin_tildes(t.apellidos)])


def tiquetes_del_cliente(cliente):
    """HU 42: tiquetes comprados y vigentes del cliente (individual o grupal)."""
    return (Tiquete.objects.filter(reserva__cliente=cliente, reserva__estado=Reserva.Estado.COMPRADA,
                                   estado=Tiquete.Estado.ACTIVO, vuelo__estado=Vuelo.Estado.PROGRAMADO,
                                   vuelo__salida__gt=timezone.now())
            .select_related("reserva", "vuelo").order_by("vuelo__salida", "pk"))


def autorizados(cliente, ids, consulta="", apellido=""):
    """Tiquetes que este cliente puede gestionar: los suyos o los que coinciden con el código/documento dado."""
    ids = [int(i) for i in ids if str(i).isdigit()]
    propios = Tiquete.objects.filter(pk__in=ids, reserva__cliente=cliente)
    if consulta:
        propios = propios | buscar_rapido(consulta, apellido).filter(pk__in=ids)
    return propios.select_related("reserva", "vuelo").order_by("vuelo__salida", "pk").distinct()


# ------------------------------------------------------------------ mapa de sillas (HU 43)
def distribucion(vuelo):
    """Sillas por fila: nacional 3-3, internacional 3-4-3."""
    return (3, 3) if vuelo.tipo == Vuelo.Tipo.NACIONAL else (3, 4, 3)


def puede_cambiar_silla(tiquete):
    """'' si se puede cambiar la silla; si no, el motivo."""
    if tiquete.checkin_completado:
        return "El check-in ya se completó: la silla no se puede cambiar."
    motivo = motivo_no_permitido(tiquete)
    if motivo:
        return motivo
    if tiquete.silla_cambiada:
        return "Solo se permite un cambio de silla por tiquete y ya usaste el tuyo."
    return ""


def mapa(tiquete):
    """Filas del mapa con el estado de cada silla respecto de `tiquete`.

    Estados: mia (este tiquete), reserva (otras sillas de la misma reserva), ocupada (otro viajero),
    disponible (libre y de su misma clase) y no_disponible (libre pero de otra clase).
    """
    vuelo = tiquete.vuelo
    activos = Tiquete.objects.filter(vuelo=vuelo, estado=Tiquete.Estado.ACTIVO).values_list("silla", "reserva_id")
    ocupadas = {silla: reserva for silla, reserva in activos}
    rango = vuelo.rango_clase(tiquete.clase)
    grupos = distribucion(vuelo)
    por_fila = sum(grupos)
    primera_hasta = vuelo.primera_clase_hasta
    filas = []
    for inicio in range(1, vuelo.capacidad + 1, por_fila):
        fila, n = [], inicio
        for tam in grupos:
            grupo = []
            for silla in range(n, min(n + tam, vuelo.capacidad + 1)):
                if silla == tiquete.silla:
                    estado = "mia"
                elif silla in ocupadas:
                    estado = "reserva" if ocupadas[silla] == tiquete.reserva_id else "ocupada"
                elif rango[0] <= silla <= rango[1]:
                    estado = "disponible"
                else:
                    estado = "no_disponible"
                grupo.append({"numero": silla, "estado": estado, "primera": silla <= primera_hasta})
            fila.append(grupo)
            n += tam
        filas.append(fila)
    return filas


@transaction.atomic
def cambiar_silla(tiquete_id, nueva):
    """HU 44: un solo cambio por tiquete, de la misma clase, a una silla libre y antes de completar el check-in."""
    tiquete = Tiquete.objects.select_related("reserva").get(pk=tiquete_id)
    vuelo = Vuelo.objects.select_for_update().get(pk=tiquete.vuelo_id)
    tiquete = Tiquete.objects.select_for_update().select_related("reserva", "vuelo").get(pk=tiquete_id)
    motivo = puede_cambiar_silla(tiquete)
    if motivo:
        raise ValidationError(motivo)
    try:
        nueva = int(nueva)
    except (TypeError, ValueError):
        raise ValidationError("Elige una silla del mapa.")
    inicio, fin = vuelo.rango_clase(tiquete.clase)
    if not 1 <= nueva <= vuelo.capacidad:
        raise ValidationError("Esa silla no existe en este vuelo.")
    if not inicio <= nueva <= fin:
        raise ValidationError(f"Solo puedes cambiar a una silla de tu misma clase ({tiquete.get_clase_display().lower()}).")
    if nueva == tiquete.silla:
        raise ValidationError("Ya tienes asignada esa silla.")
    if Tiquete.objects.filter(vuelo=vuelo, silla=nueva, estado=Tiquete.Estado.ACTIVO).exists():
        raise ValidationError("Esa silla ya no está disponible. Elige otra.")
    tiquete.silla, tiquete.silla_cambiada = nueva, True
    try:
        with transaction.atomic():
            tiquete.save(update_fields=["silla", "silla_cambiada"])
    except IntegrityError:
        raise ValidationError("Esa silla acaba de ser tomada por otro viajero. Elige otra.")
    return tiquete


# ------------------------------------------------------------------ check-in (HU 40–45)
def completar(tiquete_ids):
    """Completa el check-in de varios tiquetes. Devuelve (completados, rechazados[(tiquete, motivo)])."""
    completados, rechazados = [], []
    with transaction.atomic():
        vuelos = {v.pk: v for v in Vuelo.objects.select_for_update().filter(tiquetes__pk__in=tiquete_ids).order_by("pk")}
        for tiquete in (Tiquete.objects.select_for_update().select_related("reserva", "vuelo").filter(pk__in=tiquete_ids)
                        .order_by("vuelo__salida", "pk")):
            tiquete.vuelo = vuelos.get(tiquete.vuelo_id, tiquete.vuelo)
            motivo = motivo_no_permitido(tiquete)
            if motivo:
                rechazados.append((tiquete, motivo))
                continue
            tiquete.checkin_completado, tiquete.checkin_en = True, timezone.now()
            tiquete.save(update_fields=["checkin_completado", "checkin_en"])
            completados.append(tiquete)
    enviar_pasabordos(completados)
    return completados, rechazados


def enviar_pasabordos(tiquetes):
    """HU 45: un correo por viajero con su pasabordo en PDF. Un fallo de correo no revierte el check-in."""
    from .pasabordo import generar_pdf
    mensajes = []
    for t in tiquetes:
        cuerpo = (f"Hola {t.nombres},\n\nTu check-in del vuelo {t.vuelo.codigo} ({t.vuelo.origen} → {t.vuelo.destino}) quedó completo.\n"
                  f"Silla {t.silla} · {t.get_clase_display()}.\nSalida: {t.vuelo.salida_local} (hora de {t.vuelo.origen}).\n\n"
                  "Adjuntamos tu pasabordo en PDF.\n\nTiquetes aéreos")
        correo = EmailMessage(f"Tu pasabordo {t.vuelo.codigo}", cuerpo, to=[t.correo])
        correo.attach(f"pasabordo-{t.vuelo.codigo}-{t.silla}.pdf", generar_pdf(t), "application/pdf")
        mensajes.append(correo)
    if not mensajes:
        return 0
    try:
        return get_connection().send_messages(mensajes) or 0
    except Exception:  # pragma: no cover - depende del servidor de correo
        logger.exception("No se pudieron enviar los pasabordos")
        return 0
