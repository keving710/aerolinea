from datetime import timedelta

from django.core import mail
from django.urls import reverse
from django.utils import timezone

from reservas import checkin, servicios
from reservas.models import Reserva, Tiquete
from vuelos.models import Vuelo

from .base import BaseReservas, viajero


class BaseCheckin(BaseReservas):
    def setUp(self):
        super().setUp()
        self.mover(self.vuelo, timedelta(hours=20))

    def mover(self, vuelo, delta):
        salida = timezone.now() + delta
        Vuelo.objects.filter(pk=vuelo.pk).update(salida=salida, llegada=salida + timedelta(hours=1))
        vuelo.refresh_from_db()

    def comprar(self, viajeros=None, cliente=None, vuelo=None):
        vuelo = vuelo or self.vuelo
        linea = {"vuelo": vuelo.codigo, "regreso": "", "viajeros": viajeros or [viajero()]}
        return servicios.comprar(cliente or self.cliente, [linea], self.tarjeta)[0]

    def tiquete(self, **kw):
        return self.comprar(**kw).tiquetes.first()


class VentanaTests(BaseCheckin):
    def test_dentro_de_la_ventana_se_permite(self):
        self.assertEqual(checkin.motivo_no_permitido(self.tiquete()), "")

    def test_antes_de_48_horas_indica_cuando_abre(self):
        t = self.tiquete()
        self.mover(self.vuelo, timedelta(hours=60))
        t.refresh_from_db()
        self.assertIn("abre el", checkin.motivo_no_permitido(t))

    def test_cierra_60_minutos_antes(self):
        t = self.tiquete()
        self.mover(self.vuelo, timedelta(minutes=50))
        t.refresh_from_db()
        self.assertIn("cerró", checkin.motivo_no_permitido(t))
        self.mover(self.vuelo, timedelta(minutes=70))
        t.refresh_from_db()
        self.assertEqual(checkin.motivo_no_permitido(t), "")

    def test_reserva_sin_pagar_no_permite(self):
        r = servicios.reservar(self.cliente, {"vuelo": self.vuelo.codigo, "regreso": "", "viajeros": [viajero("2")]})
        self.assertIn("sin pagar", checkin.motivo_no_permitido(r.tiquetes.first()))

    def test_vuelo_cancelado_o_tiquete_cancelado(self):
        t = self.tiquete()
        Tiquete.objects.filter(pk=t.pk).update(estado="cancelado")
        t.refresh_from_db()
        self.assertIn("cancelado", checkin.motivo_no_permitido(t))
        Tiquete.objects.filter(pk=t.pk).update(estado="activo")
        Vuelo.objects.filter(pk=self.vuelo.pk).update(estado="cancelado")
        t = Tiquete.objects.get(pk=t.pk)
        self.assertIn("vuelo fue cancelado", checkin.motivo_no_permitido(t))


class BusquedaTests(BaseCheckin):
    def test_por_codigo_y_por_documento(self):
        r = self.comprar([viajero("777")])
        self.assertEqual(checkin.buscar_rapido(r.codigo.lower(), "perez").count(), 1)   # sin tilde ni mayúsculas
        self.assertEqual(checkin.buscar_rapido("777", "PÉREZ").count(), 1)
        self.assertEqual(checkin.buscar_rapido("inexistente", "Pérez").count(), 0)

    def test_sin_apellido_o_con_apellido_equivocado_no_hay_resultados(self):
        r = self.comprar([viajero("777")])
        for apellido in ("", " ", "x", "Gómez"):
            self.assertEqual(checkin.buscar_rapido(r.codigo, apellido).count(), 0)
            self.assertEqual(checkin.buscar_rapido("777", apellido).count(), 0)

    def test_con_codigo_basta_el_apellido_de_un_viajero_y_trae_todo_el_grupo(self):
        r = self.comprar([viajero("1"), viajero("2", "Luis", "Gómez")])
        self.assertEqual(checkin.buscar_rapido(r.codigo, "Gómez").count(), 2)
        self.assertEqual(checkin.buscar_rapido("2", "Pérez").count(), 0)  # por documento debe coincidir ese viajero

    def test_tiquete_cancelado_no_aparece(self):
        t = self.tiquete(viajeros=[viajero("888")])
        Tiquete.objects.filter(pk=t.pk).update(estado="cancelado")
        self.assertEqual(checkin.buscar_rapido("888", "Pérez").count(), 0)

    def test_mis_tiquetes_solo_comprados(self):
        self.comprar([viajero("1")])
        servicios.reservar(self.cliente, {"vuelo": self.vuelo.codigo, "regreso": "", "viajeros": [viajero("2")]})
        self.assertEqual(checkin.tiquetes_del_cliente(self.cliente).count(), 1)


class CompletarTests(BaseCheckin):
    def test_individual_envia_pasabordo_pdf(self):
        t = self.tiquete()
        hechos, rechazados = checkin.completar([t.pk])
        self.assertEqual(len(hechos), 1)
        self.assertFalse(rechazados)
        t.refresh_from_db()
        self.assertTrue(t.checkin_completado)
        self.assertEqual(t.estado_checkin, "Completado")
        enviados = [m for m in mail.outbox if "pasabordo" in m.subject.lower()]
        self.assertEqual(len(enviados), 1)
        self.assertEqual(enviados[0].to, [t.correo])
        nombre, contenido, tipo = enviados[0].attachments[0]
        self.assertEqual(tipo, "application/pdf")
        self.assertTrue(contenido.startswith(b"%PDF"))

    def test_grupal_y_repetido_rechazado(self):
        r = self.comprar([viajero("1"), viajero("2", "Luis")])
        ids = list(r.tiquetes.values_list("pk", flat=True))
        hechos, _ = checkin.completar(ids)
        self.assertEqual(len(hechos), 2)
        hechos, rechazados = checkin.completar(ids)
        self.assertEqual(len(hechos), 0)
        self.assertEqual(len(rechazados), 2)
        self.assertIn("ya se completó", rechazados[0][1])

    def test_fuera_de_ventana_no_completa(self):
        t = self.tiquete()
        self.mover(self.vuelo, timedelta(hours=100))
        hechos, rechazados = checkin.completar([t.pk])
        self.assertEqual((len(hechos), len(rechazados)), (0, 1))


class SillaTests(BaseCheckin):
    def test_mapa_estados(self):
        r = self.comprar([viajero("1"), viajero("2", "Luis")])
        t1, t2 = r.tiquetes.order_by("pk")
        otro = self.tarjeta_con_saldo(self.otro, 3_000_000, "5555555555554444")
        servicios.comprar(self.otro, [{"vuelo": self.vuelo.codigo, "regreso": "", "viajeros": [viajero("9", "Eva")]}], otro)
        estados = {s["numero"]: s["estado"] for fila in checkin.mapa(t1) for g in fila for s in g}
        self.assertEqual(estados[t1.silla], "mia")
        self.assertEqual(estados[t2.silla], "reserva")
        self.assertIn("ocupada", estados.values())
        self.assertEqual(estados[1], "no_disponible")  # primera clase para un tiquete económico
        self.assertEqual(len(estados), self.vuelo.capacidad)

    def test_un_solo_cambio(self):
        t = self.tiquete()
        libre = next(n for n in range(30, 60) if n != t.silla)
        checkin.cambiar_silla(t.pk, libre)
        t.refresh_from_db()
        self.assertEqual((t.silla, t.silla_cambiada), (libre, True))
        with self.assertRaises(Exception) as cm:
            checkin.cambiar_silla(t.pk, libre + 1)
        self.assertIn("un cambio", " ".join(cm.exception.messages))

    def test_otra_clase_u_ocupada_rechazada(self):
        r = self.comprar([viajero("1"), viajero("2", "Luis")])
        t1, t2 = r.tiquetes.order_by("pk")
        for destino in (1, t2.silla, 9999, "abc", t1.silla):
            with self.assertRaises(Exception):
                checkin.cambiar_silla(t1.pk, destino)
        t1.refresh_from_db()
        self.assertFalse(t1.silla_cambiada)

    def test_bloqueado_tras_checkin(self):
        t = self.tiquete()
        checkin.completar([t.pk])
        with self.assertRaises(Exception) as cm:
            checkin.cambiar_silla(t.pk, 140)
        self.assertIn("check-in ya se completó", " ".join(cm.exception.messages))


class VistasTests(BaseCheckin):
    def test_visitante_y_admin(self):
        self.assertEqual(self.client.get(reverse("reservas:checkin")).status_code, 302)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse("reservas:checkin")).status_code, 403)

    def test_panel_busqueda_y_completar(self):
        t = self.tiquete(viajeros=[viajero("555")])
        self.client.force_login(self.otro)
        r = self.client.get(reverse("reservas:checkin"), {"q": "555", "apellido": "Pérez"})
        self.assertContains(r, "Listo para check-in")
        r = self.client.post(reverse("reservas:checkin_completar"), {"tiquetes": [t.pk], "q": "555", "apellido": "Pérez"}, follow=True)
        self.assertContains(r, "Check-in completado")
        t.refresh_from_db()
        self.assertTrue(t.checkin_completado)

    def test_busqueda_rapida_sin_apellido_pide_el_apellido(self):
        self.tiquete(viajeros=[viajero("555")])
        self.client.force_login(self.otro)
        r = self.client.get(reverse("reservas:checkin"), {"q": "555"})
        self.assertContains(r, "Escribe también el apellido")
        self.assertNotContains(r, "Listo para check-in")
        r = self.client.get(reverse("reservas:checkin"), {"q": "555", "apellido": "Otro"})
        self.assertContains(r, "No encontramos tiquetes")

    def test_apellido_equivocado_no_permite_completar_ni_cambiar_silla(self):
        t = self.tiquete(viajeros=[viajero("555")])
        self.client.force_login(self.otro)
        self.client.post(reverse("reservas:checkin_completar"), {"tiquetes": [t.pk], "q": "555", "apellido": "Otro"})
        self.assertEqual(self.client.get(reverse("reservas:checkin_silla", args=[t.pk]), {"q": "555", "apellido": "Otro"}).status_code, 404)
        t.refresh_from_db()
        self.assertFalse(t.checkin_completado)

    def test_no_se_gestiona_tiquete_ajeno_sin_codigo(self):
        t = self.tiquete()
        self.client.force_login(self.otro)
        self.client.post(reverse("reservas:checkin_completar"), {"tiquetes": [t.pk]})
        t.refresh_from_db()
        self.assertFalse(t.checkin_completado)
        self.assertEqual(self.client.get(reverse("reservas:checkin_silla", args=[t.pk])).status_code, 404)

    def test_cambio_de_silla_por_la_vista_y_pdf(self):
        t = self.tiquete()
        self.client.force_login(self.cliente)
        self.assertContains(self.client.get(reverse("reservas:checkin_silla", args=[t.pk])), "Mapa de sillas")
        libre = 100 if t.silla != 100 else 101
        self.client.post(reverse("reservas:checkin_silla", args=[t.pk]), {"silla": libre})
        t.refresh_from_db()
        self.assertEqual(t.silla, libre)
        self.assertEqual(self.client.get(reverse("reservas:pasabordo", args=[t.pk])).status_code, 404)
        checkin.completar([t.pk])
        r = self.client.get(reverse("reservas:pasabordo", args=[t.pk]))
        self.assertEqual(r["Content-Type"], "application/pdf")
        self.assertTrue(r.content.startswith(b"%PDF"))
        self.client.force_login(self.otro)
        self.assertEqual(self.client.get(reverse("reservas:pasabordo", args=[t.pk])).status_code, 404)

    def test_historial_refleja_estado(self):
        t = self.tiquete()
        self.client.force_login(self.cliente)
        self.assertContains(self.client.get(reverse("reservas:detalle", args=[t.reserva.codigo])), "Pendiente")
        checkin.completar([t.pk])
        self.assertContains(self.client.get(reverse("reservas:detalle", args=[t.reserva.codigo])), "Pasabordo PDF")


class AutocompletadoTests(BaseCheckin):
    def test_primer_viajero_con_datos_del_perfil(self):
        Usuario = type(self.cliente)
        Usuario.objects.filter(pk=self.cliente.pk).update(dni="123456789", first_name="Clara", last_name="Gómez", telefono="3001112233")
        self.client.force_login(self.cliente)
        r = self.client.get(reverse("reservas:iniciar", args=[self.vuelo.codigo, "comprar"]), {"viajeros": 2})
        self.assertContains(r, 'value="123456789"')
        self.assertContains(r, 'value="Clara"')
        self.assertContains(r, 'value="c3@correo.com"')
