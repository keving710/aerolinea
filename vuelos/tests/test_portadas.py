import itertools
import xml.etree.ElementTree as ET

from django.test import SimpleTestCase
from django.urls import reverse

from vuelos import reglas


def rutas_nacionales():
    return [(o, d) for o, d in itertools.permutations(reglas.CIUDADES_NACIONALES, 2)]


def rutas_internacionales():
    ida = [(o, d) for o in reglas.ORIGENES_INTERNACIONALES for d in reglas.DESTINOS_INTERNACIONALES]
    return ida + [(d, o) for o, d in ida]


class PortadasTests(SimpleTestCase):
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

    def test_nombre_malicioso_no_inyecta_marcado(self):
        self.assertEqual(self.pedir("nacional", "<script>", "Bogotá").status_code, 404)
