"""Asistente basado en reglas (sin servicios externos de IA).

Orden de intenciones: derivar a un administrador → estado de compras/reservas → guía de compra →
preguntas frecuentes → consulta de vuelos → mensaje fuera de alcance (HU 50–55).
"""
import difflib
import functools
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime
from urllib.parse import urlencode

from django.urls import reverse

from noticias import servicios as noticias
from noticias.models import Conversacion
from reservas.models import Reserva
from vuelos import reglas
from vuelos.catalogo import buscar as buscar_vuelos

from . import faq

MAX_RESULTADOS = 5
MAX_TEXTO = 500


@dataclass
class Respuesta:
    texto: str
    enlaces: list = field(default_factory=list)
    sugerencias: list | None = None   # botones de respuesta rápida; None = los básicos, [] = ninguno


SUGERENCIAS_BASE = ["Buscar vuelos", "Estado de mis compras", "¿Cómo reservo?", "Preguntas frecuentes", "Hablar con un administrador"]
SUGERENCIAS_FAQ = ["¿Cómo cancelo mi compra?", "¿Cómo es el check-in?", "¿Qué equipaje puedo llevar?", "¿Cómo cambio mi silla?",
                   "¿Cómo pago?", "¿Hay promociones?"]


def sugerir(*excluir):
    """Sugerencias base sin las que ya corresponden a la respuesta actual."""
    return [s for s in SUGERENCIAS_BASE if s not in excluir]


def _n(texto):
    base = unicodedata.normalize("NFD", (texto or "").lower())
    return "".join(c for c in base if unicodedata.category(c) != "Mn")


SINONIMOS = {
    "boleto": "tiquete", "boletos": "tiquetes", "pasaje": "tiquete", "pasajes": "tiquetes", "ticket": "tiquete", "tickets": "tiquetes",
    "viaje": "vuelo", "viajes": "vuelos", "trayecto": "vuelo", "trayectos": "vuelos",
    "puesto": "silla", "puestos": "sillas", "anular": "cancelar", "anulo": "cancelar", "anulacion": "cancelacion",
    "costo": "precio", "costos": "precio", "cuesta": "precio", "cuestan": "precio", "tarifa": "precio", "tarifas": "precio",
    "equipajes": "equipaje", "valijas": "equipaje", "devolver": "reembolso", "plata": "reembolso",
    "reservacion": "reserva", "reservaciones": "reservas", "pedido": "compra", "pedidos": "compras",
}
_PROPIAS = {"vuelo", "vuelos", "tiquete", "tiquetes", "compra", "compras", "reserva", "reservas", "reservar", "comprar", "cancelar",
            "cancelacion", "reembolso", "equipaje", "maleta", "maletas", "silla", "sillas", "asiento", "asientos", "pasabordo",
            "administrador", "administradores", "asesor", "humano", "estado", "precio", "barato", "disponible", "disponibles",
            "internacional", "nacional", "promocion", "promociones", "descuento", "descuentos", "tarjeta", "saldo", "recargar",
            "ayuda", "opciones", "frecuentes", "preguntas", "checkin", "devolucion", "agente", "reservo", "compro", "pagar"}


@functools.cache
def _vocabulario():
    palabras = set(_PROPIAS)
    for clave in _ciudades():
        palabras.update(w for w in clave.split() if len(w) >= 4)
    return sorted(palabras)


def corregir(texto):
    """Texto normalizado (minúsculas, sin tildes) con sinónimos unificados y errores de ortografía corregidos.

    Ejemplo: «Vuleos a Medelin» → «vuelos a medellin». Solo toca palabras de 5+ letras que se parecen mucho
    (≥ 83 %) a una palabra que el asistente conoce, para no cambiar el sentido de lo escrito.
    """
    vocab, salida = _vocabulario(), []
    for palabra in re.findall(r"[\w'-]+", _n(texto)):
        palabra = SINONIMOS.get(palabra, palabra)
        if len(palabra) >= 5 and palabra.isalpha() and palabra not in vocab:
            cercana = difflib.get_close_matches(palabra, vocab, n=1, cutoff=0.83)
            if cercana:
                palabra = cercana[0]
        salida.append(palabra)
    return " ".join(salida)


def _enlace(texto, url):
    return {"texto": texto, "url": url}


def _tiene(texto, *palabras):
    return any(re.search(rf"\b{re.escape(p)}\b", texto) for p in palabras)


# ------------------------------------------------------------------ ciudades y fechas
@functools.cache
def _ciudades():
    nombres = set(reglas.CIUDADES_NACIONALES) | set(reglas.DESTINOS_INTERNACIONALES) | set(reglas.ORIGENES_INTERNACIONALES)
    tabla = {_n(c): c for c in nombres}
    tabla["cartagena"] = "Cartagena de Indias"
    tabla["nueva york"] = "New York"
    tabla["ny"] = "New York"
    tabla["san jose"] = "San José del Guaviare"
    return dict(sorted(tabla.items(), key=lambda kv: -len(kv[0])))  # primero los nombres largos


def extraer_ciudades(texto):
    """[(posición, ciudad)] en orden de aparición, sin solapamientos."""
    limpio, usados, hallados = _n(texto), [], []
    for clave, nombre in _ciudades().items():
        for m in re.finditer(rf"(?<!\w){re.escape(clave)}(?!\w)", limpio):
            if not any(m.start() < f and m.end() > i for i, f in usados):
                usados.append((m.start(), m.end()))
                hallados.append((m.start(), nombre))
    return sorted(hallados)


def extraer_fecha(texto):
    m = re.search(r"(\d{4})-(\d{1,2})-(\d{1,2})", texto)
    if m:
        anio, mes, dia = map(int, m.groups())
    else:
        m = re.search(r"(\d{1,2})[/-](\d{1,2})[/-](\d{4})", texto)
        if not m:
            return None
        dia, mes, anio = map(int, m.groups())
    try:
        return date(anio, mes, dia)
    except ValueError:
        return None


def interpretar_vuelo(texto):
    """Criterios para la misma búsqueda que usa el sitio: origen, destino, tipo y fecha."""
    limpio, ciudades = _n(texto), extraer_ciudades(texto)
    datos = {}
    origen = destino = None
    for pos, ciudad in ciudades:
        previo = limpio[max(0, pos - 12):pos]
        if re.search(r"\b(desde|de|saliendo de|origen)\s*$", previo) and not origen:
            origen = ciudad
        elif re.search(r"\b(a|al|hacia|para|con destino a|destino)\s*$", previo) and not destino:
            destino = ciudad
    if not origen and not destino:
        if len(ciudades) == 1:
            destino = ciudades[0][1]
        elif len(ciudades) >= 2:
            origen, destino = ciudades[0][1], ciudades[1][1]
    elif origen and not destino and len(ciudades) >= 2:
        destino = next((c for _, c in ciudades if c != origen), None)
    elif destino and not origen and len(ciudades) >= 2:
        origen = next((c for _, c in ciudades if c != destino), None)
    if origen:
        datos["origen"] = origen
    if destino:
        datos["destino"] = destino
    if _tiene(limpio, "internacional"):
        datos["tipo"] = "internacional"
    elif _tiene(limpio, "nacional"):
        datos["tipo"] = "nacional"
    fecha = extraer_fecha(texto)
    if fecha:
        datos["fecha"] = fecha
    return datos


# ------------------------------------------------------------------ intenciones
def _derivar(usuario, chat, texto):
    if not (usuario.is_authenticated and usuario.es_cliente):
        return Respuesta("Para hablar con un administrador necesitas iniciar sesión como cliente. Después podré enviarle esta conversación.",
                         [_enlace("Iniciar sesión", reverse("usuarios:login")), _enlace("Crear cuenta", reverse("usuarios:registro"))])
    previos = list(chat.mensajes.order_by("-creado", "-pk")[:10])[::-1]
    resumen = "\n".join(f"{'Yo' if m.emisor == 'usuario' else 'Asistente'}: {m.texto}" for m in previos)
    cuerpo = f"Solicité hablar con un administrador desde el chatbot.\n\nConversación reciente:\n{resumen}\nYo: {texto}"
    conversacion = noticias.crear_conversacion(usuario, "Consulta derivada del chatbot", cuerpo[:4000],
                                               origen=Conversacion.Origen.CHATBOT)
    return Respuesta("Listo, envié esta conversación a los administradores. Te responderán en tus mensajes.",
                     [_enlace("Ver mi conversación", reverse("noticias:conversacion", args=[conversacion.pk]))], [])


def _estado(usuario, texto):
    if not (usuario.is_authenticated and usuario.es_cliente):
        return Respuesta("Para consultar tus compras y reservas debes iniciar sesión como cliente.",
                         [_enlace("Iniciar sesión", reverse("usuarios:login"))])
    codigo = re.search(r"RES-[A-Z0-9]{8}", texto.upper())
    if codigo:
        reserva = Reserva.objects.filter(cliente=usuario, codigo=codigo.group()).first()
        if not reserva:
            return Respuesta(f"No encontré la reserva {codigo.group()} en tu cuenta. Revisa el código.",
                             [_enlace("Mis reservas", reverse("reservas:historial"))])
        reservas = [reserva]
    else:
        reservas = list(Reserva.objects.filter(cliente=usuario)[:5])
    if not reservas:
        return Respuesta("Aún no tienes compras ni reservas.", [_enlace("Buscar vuelos", reverse("vuelos:busqueda"))])
    lineas, enlaces = [], []
    for r in reservas:
        tiquetes = r.tiquetes.select_related("vuelo").order_by("vuelo__salida")
        vuelos = ", ".join(sorted({f"{t.vuelo.codigo} ({t.vuelo.origen}→{t.vuelo.destino})" for t in tiquetes}))
        extra = f" Se libera el {r.expira_en.astimezone(reglas.TZ_COLOMBIA):%d/%m/%Y %H:%M}." if r.estado == Reserva.Estado.RESERVADA and r.expira_en else ""
        lineas.append(f"• {r.codigo}: {r.get_estado_display().lower()} · {vuelos}.{extra}")
        enlaces.append(_enlace(r.codigo, reverse("reservas:detalle", args=[r.codigo])))
    return Respuesta("Esto es lo que encuentro:\n" + "\n".join(lineas), enlaces, sugerir("Estado de mis compras"))


def _guia(usuario):
    pasos = ("Comprar o reservar es así:\n1. Busca un vuelo y ábrelo.\n2. Elige «Comprar» o «Reservar» y llena los datos de cada viajero (hasta 5).\n"
             "3. Si compras, paga con una tarjeta de tu billetera; si reservas, tienes 24 horas para pagar.\n"
             "4. Recibes la confirmación por correo y ves todo en «Mis reservas».")
    enlaces = [_enlace("Buscar vuelos", reverse("vuelos:busqueda")), _enlace("Mis reservas", reverse("reservas:historial"))]
    if not (usuario.is_authenticated and usuario.es_cliente):
        pasos += "\nPara comprar o reservar necesitas una cuenta de cliente."
        enlaces.insert(0, _enlace("Crear cuenta", reverse("usuarios:registro")))
    return Respuesta(pasos, enlaces, sugerir("¿Cómo reservo?"))


def _vuelos(texto):
    datos = interpretar_vuelo(texto)
    if not datos:
        return Respuesta("Dime el origen, el destino o la fecha (por ejemplo: «vuelos de Pereira a Madrid» o «vuelos a Cali el 2026-12-20») y te muestro lo disponible.",
                         [_enlace("Buscar vuelos", reverse("vuelos:busqueda"))])
    consulta = {k: (v.isoformat() if isinstance(v, date) else v) for k, v in datos.items()}
    enlace_busqueda = _enlace("Ver todos los resultados", f"{reverse('vuelos:busqueda')}?{urlencode(consulta)}")
    vuelos = list(buscar_vuelos(datos)[:MAX_RESULTADOS + 1])
    if not vuelos:
        return Respuesta("No encontré vuelos disponibles con esos criterios. Prueba otras fechas o ciudades.", [enlace_busqueda])
    mas = len(vuelos) > MAX_RESULTADOS
    lineas = [f"• {v.codigo} · {v.origen} → {v.destino} · sale {v.salida_local} · ${v.costo_vigente:,.0f} COP".replace(",", ".")
              for v in vuelos[:MAX_RESULTADOS]]
    enlaces = [_enlace(v.codigo, reverse("vuelos:publico", args=[v.codigo])) for v in vuelos[:MAX_RESULTADOS]]
    if mas:
        lineas.append(f"Hay más: te muestro los primeros {MAX_RESULTADOS}.")
        enlaces.append(enlace_busqueda)
    return Respuesta("Encontré estos vuelos:\n" + "\n".join(lineas), enlaces, sugerir("Buscar vuelos"))


def _fuera_de_alcance():
    return Respuesta("Eso se sale de lo que puedo responder. Puedo ayudarte con vuelos, compras y reservas, check-in, "
                     "preguntas frecuentes, o pasar tu consulta a un administrador. ¿Con cuál sigo?",
                     [_enlace("Buscar vuelos", reverse("vuelos:busqueda"))], sugerir())


def _saludo():
    return Respuesta("¡Hola! Soy el asistente de la aerolínea. Puedo buscar vuelos, explicarte cómo comprar o reservar, "
                     "consultar el estado de tus compras, resolver dudas frecuentes o pasarte con un administrador.",
                     [], sugerir())


def _menu_faq():
    return Respuesta("Estas son las dudas más frecuentes. Elige una o escribe la tuya.", [], SUGERENCIAS_FAQ)


def responder(usuario, chat, texto):
    """Respuesta del asistente a `texto`. Nunca falla: lo que no entiende recibe el mensaje fuera de alcance."""
    respuesta = _responder(usuario, chat, texto)
    if respuesta.sugerencias is None:
        respuesta.sugerencias = sugerir()
    return respuesta


def _responder(usuario, chat, texto):
    texto = (texto or "").strip()[:MAX_TEXTO]
    limpio = corregir(texto)
    if _tiene(limpio, "administrador", "administradores", "humano", "asesor", "agente", "persona real", "hablar con alguien"):
        return _derivar(usuario, chat, texto)
    if re.search(r"RES-[A-Z0-9]{8}", texto.upper()):
        return _estado(usuario, texto)
    if _tiene(limpio, "preguntas frecuentes", "faq", "dudas frecuentes"):
        return _menu_faq()
    respuesta_faq = faq.buscar(limpio)
    if respuesta_faq:
        return Respuesta(*respuesta_faq, sugerencias=sugerir())
    if (_tiene(limpio, "mis", "mi") and _tiene(limpio, "compra", "compras", "reserva", "reservas", "tiquete", "tiquetes", "estado")) \
            or _tiene(limpio, "estado de"):
        return _estado(usuario, texto)
    hay_ciudad = bool(extraer_ciudades(limpio))
    if _tiene(limpio, "comprar", "compro", "reservar", "reservo", "pagar", "pago") and not hay_ciudad \
            and _tiene(limpio, "como", "pasos", "puedo", "quiero", "guia", "ayuda"):
        return _guia(usuario)
    if hay_ciudad or _tiene(limpio, "vuelo", "vuelos", "disponible", "disponibles", "precio", "barato", "fecha", "nacional", "internacional"):
        return _vuelos(limpio)
    if _tiene(limpio, "comprar", "reservar", "compro", "reservo"):
        return _guia(usuario)
    if _tiene(limpio, "hola", "buenas", "buenos dias", "buenas tardes", "buenas noches", "ayuda", "menu", "opciones", "que puedes hacer", "gracias"):
        return _saludo()
    return _fuera_de_alcance()
