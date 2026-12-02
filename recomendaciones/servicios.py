"""Recomendaciones personalizadas (HU 46–48).

Puntaje por vuelo disponible: coincidencias con las compras del cliente (destino 3, origen 2, tipo 1) y con
sus búsquedas recientes (destino 2, origen 1). Sin compras ni búsquedas no hay recomendaciones, y nunca se
recomienda un vuelo en el que el cliente ya tiene tiquetes activos.
"""
from collections import Counter

from reservas.models import Reserva, Tiquete
from vuelos.catalogo import disponibles

from .models import BusquedaReciente

MAX_BUSQUEDAS = 10      # solo cuentan las más recientes
MAX_GUARDADAS = 30      # se purgan las más antiguas


def registrar_busqueda(usuario, datos):
    """Guarda la búsqueda manual si el usuario es cliente y filtró por origen, destino o tipo."""
    if not (usuario.is_authenticated and usuario.es_cliente):
        return None
    origen, destino, tipo = (datos.get(c) or "" for c in ("origen", "destino", "tipo"))
    if not (origen or destino or tipo):
        return None
    reciente = BusquedaReciente.objects.filter(usuario=usuario).first()
    if reciente and (reciente.origen, reciente.destino, reciente.tipo) == (origen, destino, tipo):
        return reciente
    busqueda = BusquedaReciente.objects.create(usuario=usuario, origen=origen, destino=destino, tipo=tipo)
    viejas = BusquedaReciente.objects.filter(usuario=usuario).values_list("pk", flat=True)[MAX_GUARDADAS:]
    if viejas:
        BusquedaReciente.objects.filter(pk__in=list(viejas)).delete()
    return busqueda


def _perfil(usuario):
    compras = (Tiquete.objects.filter(reserva__cliente=usuario, reserva__estado=Reserva.Estado.COMPRADA)
               .values_list("vuelo__origen", "vuelo__destino", "vuelo__tipo"))
    comp_origen, comp_destino, comp_tipo = Counter(), Counter(), Counter()
    for origen, destino, tipo in compras.distinct():
        comp_origen[origen] += 1
        comp_destino[destino] += 1
        comp_tipo[tipo] += 1
    busq_origen, busq_destino = Counter(), Counter()
    for b in BusquedaReciente.objects.filter(usuario=usuario)[:MAX_BUSQUEDAS]:
        if b.origen:
            busq_origen[b.origen] += 1
        if b.destino:
            busq_destino[b.destino] += 1
    return comp_origen, comp_destino, comp_tipo, busq_origen, busq_destino


def recomendar(usuario, limite=6):
    """Lista de (vuelo, motivo). Vacía para visitantes, administradores y clientes sin historial."""
    if not (usuario.is_authenticated and usuario.es_cliente):
        return []
    comp_o, comp_d, comp_t, busq_o, busq_d = _perfil(usuario)
    if not (comp_o or busq_o or busq_d):
        return []
    ya_tiene = set(Tiquete.objects.filter(reserva__cliente=usuario, estado=Tiquete.Estado.ACTIVO,
                                          reserva__estado__in=[Reserva.Estado.COMPRADA, Reserva.Estado.RESERVADA])
                   .values_list("vuelo_id", flat=True))
    candidatos = []
    for vuelo in disponibles().exclude(pk__in=ya_tiene).order_by("salida")[:400]:
        puntos, motivos = 0, []
        if comp_d.get(vuelo.destino):
            puntos += 3
            motivos.append(f"ya compraste vuelos a {vuelo.destino}")
        if comp_o.get(vuelo.origen):
            puntos += 2
            motivos.append(f"has viajado desde {vuelo.origen}")
        if comp_t.get(vuelo.tipo) and puntos:
            puntos += 1
        if busq_d.get(vuelo.destino):
            puntos += 2
            motivos.append(f"buscaste vuelos a {vuelo.destino}")
        if busq_o.get(vuelo.origen):
            puntos += 1
            motivos.append(f"buscaste vuelos desde {vuelo.origen}")
        if puntos:
            candidatos.append((-puntos, vuelo.salida, vuelo, "Porque " + " y ".join(motivos[:2]) + "."))
    candidatos.sort(key=lambda c: (c[0], c[1]))
    return [(v, motivo) for _, _, v, motivo in candidatos[:limite]]
