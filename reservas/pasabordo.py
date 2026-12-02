"""Pasabordo en PDF (HU 45)."""
from io import BytesIO

from reportlab.lib.colors import HexColor, white
from reportlab.pdfgen import canvas

ANCHO, ALTO = 600, 260
AZUL, GRIS = HexColor("#0d3b66"), HexColor("#5b6b7b")


def _texto(c, x, y, etiqueta, valor, tam=14):
    c.setFillColor(GRIS)
    c.setFont("Helvetica", 7.5)
    c.drawString(x, y + tam + 3, etiqueta.upper())
    c.setFillColor(HexColor("#1b2a3a"))
    c.setFont("Helvetica-Bold", tam)
    c.drawString(x, y, str(valor))


def generar_pdf(tiquete):
    """Devuelve los bytes del PDF con nombre, vuelo, origen, destino, fecha, hora y silla."""
    vuelo = tiquete.vuelo
    buffer = BytesIO()
    c = canvas.Canvas(buffer, pagesize=(ANCHO, ALTO))
    c.setTitle(f"Pasabordo {vuelo.codigo}")
    c.setFillColor(AZUL)
    c.rect(0, ALTO - 48, ANCHO, 48, stroke=0, fill=1)
    c.setFillColor(white)
    c.setFont("Helvetica-Bold", 20)
    c.drawString(24, ALTO - 31, "PASABORDO")
    c.setFont("Helvetica", 10)
    c.drawRightString(ANCHO - 24, ALTO - 31, f"Tiquetes aéreos · Reserva {tiquete.reserva.codigo}")

    _texto(c, 24, ALTO - 90, "Pasajero", tiquete.nombre_completo.upper(), 16)
    _texto(c, 24, ALTO - 130, "Origen", vuelo.origen, 20)
    c.setFillColor(AZUL)
    c.setFont("Helvetica-Bold", 22)
    c.drawString(228, ALTO - 130, ">")
    _texto(c, 260, ALTO - 130, "Destino", vuelo.destino, 20)
    _texto(c, 24, ALTO - 180, "Vuelo", vuelo.codigo, 15)
    _texto(c, 130, ALTO - 180, "Fecha y hora de salida", vuelo.salida_local, 15)
    _texto(c, 340, ALTO - 180, "Documento", tiquete.documento, 15)
    _texto(c, 24, ALTO - 228, "Llegada (hora del destino)", vuelo.llegada_local, 12)
    _texto(c, 340, ALTO - 228, "Clase", tiquete.get_clase_display(), 12)

    c.setFillColor(AZUL)
    c.roundRect(ANCHO - 130, ALTO - 150, 106, 80, 10, stroke=0, fill=1)
    c.setFillColor(white)
    c.setFont("Helvetica", 9)
    c.drawCentredString(ANCHO - 77, ALTO - 92, "SILLA")
    c.setFont("Helvetica-Bold", 38)
    c.drawCentredString(ANCHO - 77, ALTO - 134, str(tiquete.silla))
    # Franja decorativa con el código de la reserva (no es un código de barras real).
    x = ANCHO - 130
    for i, ch in enumerate(tiquete.reserva.codigo * 3):
        c.setFillColor(HexColor("#1b2a3a"))
        c.rect(x + i * 2.6, 24, 1 + (ord(ch) % 3), 34, stroke=0, fill=1)
    c.showPage()
    c.save()
    return buffer.getvalue()
