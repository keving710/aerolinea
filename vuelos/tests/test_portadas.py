import io
import itertools
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

from django.test import SimpleTestCase
from django.urls import reverse
from PIL import Image

from reservas import middleware
from vuelos import portada_foto, reglas


def rutas_nacionales():
    return [(o, d) for o, d in itertools.permutations(reglas.CIUDADES_NACIONALES, 2)]


def rutas_internacionales():
    ida = [(o, d) for o in reglas.ORIGENES_INTERNACIONALES for d in reglas.DESTINOS_INTERNACIONALES]
    return ida + [(d, o) for o, d in ida]


class SinMantenimiento:
    """Estas pruebas no usan la base de datos: se evita que el middleware dispare su mantenimiento periódico."""

    def setUp(self):
        super().setUp()
        parche = mock.patch.object(middleware, "_ultimo", time.monotonic())
        parche.start()
        self.addCleanup(parche.stop)


class PortadasTests(SinMantenimiento, SimpleTestCase):
    """Sin fotos base, cada ruta cae en la ilustración SVG de respaldo."""

    def setUp(self):
        super().setUp()
        carpeta_vacia = mock.patch.object(portada_foto, "CARPETA", Path(tempfile.mkdtemp()))
        carpeta_vacia.start()
        self.addCleanup(carpeta_vacia.stop)

    def pedir(self, tipo, origen, destino):
        return self.client.get(reverse("vuelos:portada", args=[tipo, origen, destino]))

    def test_cada_ruta_posible_genera_una_portada_valida_con_su_texto(self):
        casos = [("nacional", o, d) for o, d in rutas_nacionales()] + [("internacional", o, d) for o, d in rutas_internacionales()]
        self.assertEqual(len(casos), 992 + 50)
        for tipo, origen, destino in casos:
            r = self.pedir(tipo, origen, destino)
            self.assertEqual(r.status_code, 200, (origen, destino))
            self.assertEqual(r["Content-Type"], "image/svg+xml")
            raiz = ET.fromstring(r.content)  # XML bien formado
            texto = "".join(raiz.itertext())
            self.assertIn(origen.upper(), texto)
            self.assertIn(destino.upper(), texto)

    def test_es_publica_y_se_guarda_en_cache(self):
        r = self.pedir("nacional", "Pereira", "Bogotá")
        self.assertIn("max-age", r["Cache-Control"])

    def test_rutas_inexistentes_dan_404(self):
        for args in (("nacional", "Pereira", "Pereira"), ("nacional", "Atlantis", "Bogotá"), ("internacional", "Bogotá", "Medellín"),
                     ("internacional", "Madrid", "Londres"), ("otro", "Pereira", "Bogotá")):
            self.assertEqual(self.pedir(*args).status_code, 404, args)

    def test_la_direccion_de_la_portada_no_lleva_tildes(self):
        """En Vercel las tildes de la ruta no llegan bien a Django: la dirección usa nombres sin tildes."""
        url = reverse("vuelos:portada", args=["nacional", "Bogotá", "Cúcuta"])
        self.assertEqual(url, "/vuelos/portada/nacional/bogota/cucuta.svg")
        self.assertTrue(url.isascii())
        self.assertEqual(self.client.get(url).status_code, 200)
        self.assertEqual(self.client.get(reverse("vuelos:portada", args=["nacional", "San José del Guaviare", "Bogotá"])).status_code, 200)

    def test_nombre_malicioso_no_inyecta_marcado(self):
        self.assertEqual(self.pedir("nacional", "<script>", "Bogotá").status_code, 404)


class PortadasConFotoTests(SinMantenimiento, SimpleTestCase):
    def pedir(self, tipo, origen, destino):
        return self.client.get(reverse("vuelos:portada", args=[tipo, origen, destino]))

    def test_las_fotos_incluidas_estan_y_se_pueden_abrir(self):
        fotos = portada_foto.fotos()
        self.assertGreaterEqual(len(fotos), 2)
        for ruta in fotos:
            with Image.open(ruta) as im:
                self.assertGreaterEqual(im.width, 400)

    def test_la_portada_es_una_foto_jpeg_del_tamano_esperado(self):
        r = self.pedir("nacional", "Pereira", "Bogotá")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r["Content-Type"], "image/jpeg")
        self.assertIn("max-age", r["Cache-Control"])
        imagen = Image.open(io.BytesIO(r.content))
        self.assertEqual((imagen.format, imagen.size), ("JPEG", (960, 480)))

    def test_el_formato_banner_tiene_la_proporcion_de_la_pagina_de_detalle(self):
        r = self.client.get(reverse("vuelos:portada", args=["nacional", "Pereira", "Bogotá"]) + "?f=banner")
        self.assertEqual(Image.open(io.BytesIO(r.content)).size, (1200, 350))
        r = self.client.get(reverse("vuelos:portada", args=["nacional", "Pereira", "Bogotá"]) + "?f=cualquiera")
        self.assertEqual(Image.open(io.BytesIO(r.content)).size, (960, 480))

    def test_nombres_largos_y_cortos_se_componen_sin_error(self):
        rutas = [("nacional", "San José del Guaviare", "Cartagena de Indias"), ("nacional", "Cali", "Pasto"),
                 ("internacional", "Cartagena de Indias", "Buenos Aires"), ("internacional", "Madrid", "Medellín")]
        for tipo, origen, destino in rutas:
            r = self.pedir(tipo, origen, destino)
            self.assertEqual(r.status_code, 200, (origen, destino))
            self.assertEqual(Image.open(io.BytesIO(r.content)).size, (960, 480))

    def test_cada_ruta_usa_siempre_la_misma_foto_y_el_texto_cambia_la_imagen(self):
        self.assertEqual(portada_foto.escoger("Cali", "Pasto"), portada_foto.escoger("Cali", "Pasto"))
        a, b = self.pedir("nacional", "Pereira", "Bogotá").content, self.pedir("nacional", "Pereira", "Cali").content
        self.assertNotEqual(a, b)

    def test_la_ruta_invalida_sigue_dando_404(self):
        self.assertEqual(self.pedir("nacional", "Pereira", "Pereira").status_code, 404)

    def test_si_la_foto_falla_se_usa_la_ilustracion(self):
        with mock.patch.object(portada_foto, "generar", side_effect=OSError("foto dañada")):
            r = self.pedir("nacional", "Pereira", "Bogotá")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r["Content-Type"], "image/svg+xml")

    def test_una_foto_mas_alta_que_ancha_tambien_se_recorta(self):
        vertical = Image.new("RGB", (300, 600), (30, 90, 160))
        self.assertEqual(portada_foto._recortar(vertical, 960, 360, 0.5).size, (960, 360))
        ancha = Image.new("RGB", (2000, 400), (30, 90, 160))
        self.assertEqual(portada_foto._recortar(ancha, 960, 360, 0.5).size, (960, 360))
