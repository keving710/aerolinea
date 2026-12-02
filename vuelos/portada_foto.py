"""Portada de vuelo sobre una foto real, con «origen → destino» encima.

Las fotos base están en `vuelos/portadas_base/` (cualquier .jpg, .jpeg, .png o .webp): para usar otras,
basta con soltarlas en esa carpeta. Cada ruta escoge siempre la misma foto (según su nombre), así que una
ruta se ve igual cada vez. Si la carpeta está vacía, la vista usa la ilustración SVG de `portada.py`.
"""
import functools
import io
import zlib
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

BASE = Path(__file__).resolve().parent
CARPETA = BASE / "portadas_base"
FUENTE_TITULO = BASE / "fuentes" / "FiraSans-ExtraBold.ttf"
FUENTE_DETALLE = BASE / "fuentes" / "FiraSans-Medium.ttf"
EXTENSIONES = {".jpg", ".jpeg", ".png", ".webp"}

# Dónde recortar cada foto (0 = pegado arriba, 1 = pegado abajo) para que el avión quede sobre la franja del texto:
# (tarjeta 2:1, banner alargado). Una foto que no esté aquí se recorta por el centro.
FOCO_VERTICAL = {"avion-1.jpg": (0.44, 0.34), "avion-2.jpg": (0.95, 0.60)}

# Formatos con la misma proporción con la que se muestran en el sitio, para que el navegador no recorte el texto.
FORMATOS = {"tarjeta": (960, 480), "banner": (1200, 350)}

BLANCO, AMBAR, AMBAR_CLARO = (255, 248, 236), (255, 196, 107), (255, 226, 184)


def fotos():
    """Fotos base disponibles, en orden estable."""
    if not CARPETA.is_dir():
        return []
    return sorted(p for p in CARPETA.iterdir() if p.suffix.lower() in EXTENSIONES)


def disponible():
    return bool(fotos())


def escoger(origen, destino):
    lista = fotos()
    return lista[zlib.crc32(f"{origen}|{destino}".encode()) % len(lista)]


def _recortar(foto, w, h, foco):
    """Recorte «cover» a la proporción w:h, conservando todo el ancho cuando la foto es más alta."""
    ancho, alto = foto.size
    if ancho / alto > w / h:                       # más ancha que el objetivo: recortar a los lados
        nuevo = round(alto * w / h)
        izq = round((ancho - nuevo) / 2)
        caja = (izq, 0, izq + nuevo, alto)
    else:                                          # más alta: recortar arriba/abajo según el foco
        nuevo = round(ancho * h / w)
        arriba = round((alto - nuevo) * foco)
        caja = (0, arriba, ancho, arriba + nuevo)
    return foto.crop(caja).resize((w, h), Image.LANCZOS).filter(ImageFilter.UnsharpMask(radius=1.2, percent=60, threshold=2))


def _ancho(texto, fuente, espacio):
    return sum(fuente.getlength(c) + espacio for c in texto) - espacio


def _dibujar(draw, x, y, texto, fuente, relleno, espacio):
    for c in texto:
        draw.text((x, y), c, font=fuente, fill=relleno)
        x += fuente.getlength(c) + espacio
    return x


def _cargar(ruta, tamano):
    try:
        return ImageFont.truetype(str(ruta), tamano)
    except OSError:                                 # sin la fuente incluida: la de Pillow para no fallar
        return ImageFont.load_default(tamano)


def _texto_ruta(imagen, origen, destino, detalle):
    w, h = imagen.size
    # Degradado oscuro abajo para que el texto se lea sobre cualquier foto.
    degradado = Image.new("L", (1, h))
    for y in range(h):
        t = max(0.0, (y / h - 0.52) / 0.48)
        degradado.putpixel((0, y), int(215 * t ** 1.4))
    sombra_base = Image.new("RGBA", (w, h), (8, 14, 28, 0))
    sombra_base.putalpha(degradado.resize((w, h)))
    imagen.alpha_composite(sombra_base)

    partes = [(origen.upper(), BLANCO), ("  →  ", AMBAR), (destino.upper(), BLANCO)]
    tamano = int(h * (0.20 if w / h < 3 else 0.14))
    while True:
        fuente = _cargar(FUENTE_TITULO, tamano)
        espacio = max(1, tamano // 28)
        total = sum(_ancho(t, fuente, espacio) + espacio for t, _ in partes) - espacio
        if total <= w * 0.90 or tamano <= 16:
            break
        tamano -= 2
    sub_tam = max(11, int(tamano * 0.30))
    # El bloque título + subtítulo se apoya abajo con un margen, sea cual sea el tamaño del título.
    y0 = h * 0.955 - (tamano * 1.30 + (sub_tam * 1.6 if detalle else 0))
    x0 = (w - total) / 2

    capa = Image.new("RGBA", (w, h), (0, 0, 0, 0))     # sombra suave del texto
    sombra = ImageDraw.Draw(capa)
    x = x0
    for t, _ in partes:
        x = _dibujar(sombra, x, y0 + 3, t, fuente, (0, 0, 0, 190), espacio) + espacio
    imagen.alpha_composite(capa.filter(ImageFilter.GaussianBlur(max(2, tamano // 14))))

    draw = ImageDraw.Draw(imagen)
    x = x0
    for t, color in partes:
        x = _dibujar(draw, x, y0, t, fuente, color, espacio) + espacio
    if detalle:
        f2 = _cargar(FUENTE_DETALLE, sub_tam)
        e2 = max(2, tamano // 10)
        texto = detalle.upper()
        _dibujar(draw, (w - _ancho(texto, f2, e2)) / 2, y0 + tamano * 1.25, texto, f2, AMBAR_CLARO, e2)


@functools.lru_cache(maxsize=96)
def generar(origen, destino, detalle="", w=960, h=480):
    """Bytes JPEG de la portada de una ruta."""
    ruta = escoger(origen, destino)
    foco = FOCO_VERTICAL.get(ruta.name, (0.5, 0.5))[0 if w / h < 3 else 1]
    with Image.open(ruta) as original:
        foto = _recortar(original.convert("RGB"), w, h, foco).convert("RGBA")
    _texto_ruta(foto, origen, destino, detalle)
    salida = io.BytesIO()
    foto.convert("RGB").save(salida, "JPEG", quality=88, optimize=True, progressive=True)
    return salida.getvalue()
