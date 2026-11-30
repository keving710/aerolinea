"""Preguntas frecuentes predefinidas (HU 53). Los textos son editables: no dependen de ninguna otra parte del código."""
from django.urls import reverse

# (clave, palabras que activan la respuesta, respuesta, enlaces[(texto, nombre_url)])
FAQ = [
    ("cancelacion", ("cancelar", "cancelacion", "reembolso", "devolucion", "devuelven"),
     "Puedes cancelar una compra desde «Mis reservas» hasta 1 hora antes de la salida y el dinero se devuelve a la tarjeta con la que pagaste. "
     "Una reserva sin pagar se libera sola a las 24 horas. Si un administrador cancela el vuelo, te reubicamos en otro vuelo o te devolvemos el dinero.",
     [("Mis reservas", "reservas:historial")]),
    ("equipaje", ("equipaje", "maleta", "maletas", "valija", "peso"),
     "Como referencia general, puedes llevar un artículo personal y un equipaje de mano en cabina; el equipaje de bodega puede tener costo según la tarifa. "
     "El sistema no gestiona equipaje: para el detalle exacto escríbele a un administrador.",
     []),
    ("checkin", ("check-in", "checkin", "check in", "pasabordo", "pase de abordar", "abordar"),
     "El check-in está disponible solo para compras confirmadas, desde 48 horas y hasta 60 minutos antes del despegue. "
     "Al completarlo recibes tu pasabordo en PDF por correo y puedes descargarlo desde «Mis reservas».",
     [("Hacer check-in", "reservas:checkin")]),
    ("silla", ("silla", "sillas", "asiento", "asientos"),
     "Durante el check-in puedes confirmar tu silla o cambiarla una sola vez, siempre dentro de tu misma clase y mientras el check-in no esté completado.",
     [("Ir al check-in", "reservas:checkin")]),
    ("limite", ("cuantos tiquetes", "cuantas personas", "maximo", "limite"),
     "Cada cliente puede tener hasta 5 tiquetes activos por vuelo, y los menores de edad deben viajar con un adulto.", []),
    ("pago", ("tarjeta", "pagar", "pago", "saldo", "recargar"),
     "Pagas con una tarjeta registrada en «Mi billetera» (el CVV nunca se guarda). Si el saldo no alcanza, el pago se rechaza sin cobrar nada.",
     [("Mi billetera", "finanzas:panel")]),
    ("promociones", ("promocion", "promociones", "descuento", "oferta", "ofertas"),
     "Las promociones vigentes se muestran en «Noticias» a los clientes suscritos. Puedes suscribirte desde tu perfil.",
     [("Noticias", "noticias:inicio"), ("Mi perfil", "usuarios:perfil")]),
]


def _normalizar(texto):
    import unicodedata
    base = unicodedata.normalize("NFD", texto.lower())
    return "".join(c for c in base if unicodedata.category(c) != "Mn")


def buscar(texto):
    """Primera respuesta cuyas palabras clave aparecen en el texto, o None."""
    limpio = _normalizar(texto)
    for _clave, claves, respuesta, enlaces in FAQ:
        if any(k in limpio for k in claves):
            return respuesta, [{"texto": t, "url": reverse(n)} for t, n in enlaces]
    return None
