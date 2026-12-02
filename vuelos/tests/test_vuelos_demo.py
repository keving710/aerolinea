from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone

from vuelos import reglas
from vuelos.catalogo import disponibles
from vuelos.models import Vuelo


class CargarVuelosDemo(TestCase):
    def cargar(self, *args):
        call_command("cargar_vuelos_demo", "--semilla", "7", *args, stdout=StringIO())

    def test_crea_vuelos_validos_y_publicados(self):
        self.cargar("--nacionales", "20", "--internacionales", "5")
        self.assertEqual(Vuelo.objects.filter(tipo="nacional").count(), 20)
        self.assertEqual(Vuelo.objects.filter(tipo="internacional").count(), 10)
        ahora = timezone.now()
        for v in Vuelo.objects.all():
            self.assertGreater(v.salida, ahora)
            self.assertGreater(v.llegada, v.salida)
            self.assertNotEqual(v.origen, v.destino)
            self.assertLessEqual(v.tiquetes_vendidos, v.capacidad)
            if v.tipo == "nacional":
                self.assertIn(v.origen, reglas.CIUDADES_NACIONALES)
                self.assertEqual(v.capacidad, reglas.CAPACIDAD_NACIONAL)
        self.assertTrue(disponibles().exists())

    def test_cada_internacional_tiene_regreso_posterior(self):
        self.cargar("--nacionales", "0", "--internacionales", "4")
        idas = Vuelo.objects.filter(vuelo_ida__isnull=True)
        self.assertEqual(idas.count(), 4)
        for ida in idas:
            regreso = ida.vuelo_regreso
            self.assertEqual((regreso.origen, regreso.destino), (ida.destino, ida.origen))
            self.assertGreater(regreso.salida, ida.llegada)

    def test_limpiar_reemplaza_los_vuelos(self):
        self.cargar("--nacionales", "10", "--internacionales", "2")
        Vuelo.objects.update(tiquetes_vendidos=0)
        self.cargar("--limpiar", "--nacionales", "3", "--internacionales", "1")
        self.assertEqual(Vuelo.objects.count(), 5)


class CargarTodasLasRutas(TestCase):
    def cargar(self, *args):
        call_command("cargar_todas_las_rutas", "--semilla", "3", *args, stdout=StringIO())

    def test_crea_un_vuelo_por_cada_ruta_posible(self):
        self.cargar()
        n, o, d = len(reglas.CIUDADES_NACIONALES), len(reglas.ORIGENES_INTERNACIONALES), len(reglas.DESTINOS_INTERNACIONALES)
        self.assertEqual(Vuelo.objects.filter(tipo="nacional").count(), n * (n - 1))
        self.assertEqual(Vuelo.objects.filter(tipo="internacional").count(), 2 * o * d)
        rutas = set(Vuelo.objects.filter(tipo="nacional").values_list("origen", "destino"))
        self.assertEqual(len(rutas), n * (n - 1))
        ahora = timezone.now()
        for v in Vuelo.objects.all():
            self.assertGreater(v.salida, ahora)
            self.assertGreater(v.llegada, v.salida)
            self.assertGreater(v.duracion_minutos, 0)
            self.assertGreater(v.costo_persona, 0)

    def test_es_repetible_y_solo_crea_lo_que_falta(self):
        self.cargar()
        total = Vuelo.objects.count()
        self.cargar()
        self.assertEqual(Vuelo.objects.count(), total)
        self.cargar("--por-ruta", "2")
        n = len(reglas.CIUDADES_NACIONALES)
        self.assertEqual(Vuelo.objects.filter(tipo="nacional").count(), 2 * n * (n - 1))

    def test_cada_internacional_tiene_su_regreso(self):
        self.cargar()
        for ida in Vuelo.objects.filter(tipo="internacional", vuelo_ida__isnull=True):
            self.assertEqual((ida.vuelo_regreso.origen, ida.vuelo_regreso.destino), (ida.destino, ida.origen))
            self.assertGreater(ida.vuelo_regreso.salida, ida.llegada)


class InicioVerMas(TestCase):
    def test_el_inicio_muestra_maximo_6_vuelos_y_el_boton_ver_mas_solo_si_hay_mas(self):
        from django.urls import reverse
        call_command("cargar_vuelos_demo", "--semilla", "1", "--nacionales", "4", "--internacionales", "0", stdout=StringIO())
        r = self.client.get(reverse("inicio"))
        self.assertNotContains(r, "Ver más vuelos")
        call_command("cargar_vuelos_demo", "--semilla", "2", "--nacionales", "15", "--internacionales", "0", stdout=StringIO())
        r = self.client.get(reverse("inicio"))
        self.assertEqual(len(r.context["vuelos"]), 6)
        self.assertContains(r, "Ver más vuelos")
        self.assertContains(r, reverse("vuelos:busqueda"))
