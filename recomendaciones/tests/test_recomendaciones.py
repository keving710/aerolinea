from datetime import timedelta

from django.urls import reverse

from recomendaciones import servicios
from recomendaciones.models import BusquedaReciente
from reservas import servicios as reservas
from reservas.tests.base import BaseReservas, viajero


class RecomendacionesTests(BaseReservas):
    def setUp(self):
        super().setUp()
        self.madrid = self.crear_vuelo(origen="Bogotá", destino="Madrid", tipo="internacional", costo="3000000", dias=20)
        self.medellin = self.crear_vuelo(origen="Pereira", destino="Medellín", dias=12)
        self.cali = self.crear_vuelo(origen="Cali", destino="Cartagena", dias=15)

    def comprar(self, vuelo, doc="1"):
        reservas.comprar(self.cliente, [{"vuelo": vuelo.codigo, "regreso": "", "viajeros": [viajero(doc)]}], self.tarjeta)

    def codigos(self, usuario=None, limite=10):
        return [v.codigo for v, _ in servicios.recomendar(usuario or self.cliente, limite)]

    def test_sin_historial_no_hay_recomendaciones(self):
        self.assertEqual(self.codigos(), [])

    def test_visitante_y_admin_no_reciben(self):
        from django.contrib.auth.models import AnonymousUser
        self.assertEqual(servicios.recomendar(AnonymousUser()), [])
        self.assertEqual(servicios.recomendar(self.admin), [])

    def test_desde_historial_de_compras(self):
        self.comprar(self.vuelo)  # Pereira → Bogotá
        lista = servicios.recomendar(self.cliente)
        codigos = [v.codigo for v, _ in lista]
        self.assertIn(self.medellin.codigo, codigos)      # mismo origen
        self.assertNotIn(self.vuelo.codigo, codigos)      # ya lo tiene
        self.assertTrue(all(m.startswith("Porque") for _, m in lista))

    def test_desde_busquedas_recientes(self):
        servicios.registrar_busqueda(self.cliente, {"destino": "Madrid"})
        self.assertEqual(self.codigos(), [self.madrid.codigo])

    def test_busqueda_manual_registra_solo_clientes(self):
        self.client.get(reverse("vuelos:busqueda"), {"destino": "Madrid"})
        self.assertEqual(BusquedaReciente.objects.count(), 0)
        self.client.force_login(self.cliente)
        self.client.get(reverse("vuelos:busqueda"), {"destino": "Madrid"})
        self.client.get(reverse("vuelos:busqueda"), {"destino": "Madrid"})
        self.client.get(reverse("vuelos:busqueda"))
        self.assertEqual(BusquedaReciente.objects.count(), 1)

    def test_no_recomienda_vuelos_agotados_ni_cancelados(self):
        servicios.registrar_busqueda(self.cliente, {"destino": "Madrid"})
        self.madrid.estado = "cancelado"
        self.madrid.save()
        self.assertEqual(self.codigos(), [])

    def test_pagina_y_bloque_en_inicio(self):
        self.client.force_login(self.cliente)
        self.assertContains(self.client.get(reverse("recomendaciones:lista")), "Aún no tenemos recomendaciones")
        servicios.registrar_busqueda(self.cliente, {"destino": "Madrid"})
        self.assertContains(self.client.get(reverse("recomendaciones:lista")), "Porque buscaste vuelos a Madrid")
        self.assertContains(self.client.get(reverse("inicio")), "Recomendado para ti")
        self.client.logout()
        self.assertNotContains(self.client.get(reverse("inicio")), "Recomendado para ti")
        self.assertEqual(self.client.get(reverse("recomendaciones:lista")).status_code, 302)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse("recomendaciones:lista")).status_code, 403)

    def test_purga_de_busquedas_antiguas(self):
        for i in range(40):
            BusquedaReciente.objects.create(usuario=self.cliente, destino=f"X{i}")
        servicios.registrar_busqueda(self.cliente, {"destino": "Madrid"})
        self.assertLessEqual(BusquedaReciente.objects.filter(usuario=self.cliente).count(), servicios.MAX_GUARDADAS)
