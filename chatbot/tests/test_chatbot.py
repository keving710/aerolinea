from datetime import timedelta

from django.urls import reverse

from chatbot import motor
from chatbot.models import Chat
from noticias.models import Conversacion
from reservas import servicios
from reservas.tests.base import BaseReservas, viajero
from vuelos.catalogo import buscar


class ChatbotTests(BaseReservas):
    def setUp(self):
        super().setUp()
        self.madrid = self.crear_vuelo(origen="Pereira", destino="Madrid", tipo="internacional", costo="3000000", dias=20)
        self.chat = Chat.objects.create(usuario=self.cliente)

    def preguntar(self, texto, usuario=None):
        return motor.responder(usuario or self.cliente, self.chat, texto)

    def test_vuelos_coinciden_con_la_busqueda_real(self):
        r = self.preguntar("vuelos de Pereira a Madrid")
        esperado = [v.codigo for v in buscar({"origen": "Pereira", "destino": "Madrid"})]
        self.assertEqual(esperado, [self.madrid.codigo])
        self.assertIn(self.madrid.codigo, r.texto)
        r = self.preguntar("hay vuelos a Bogotá?")
        self.assertIn(self.vuelo.codigo, r.texto)
        self.assertNotIn(self.madrid.codigo, r.texto)

    def test_vuelos_sin_resultados_y_sin_criterios(self):
        self.assertIn("No encontré", self.preguntar("vuelos a Leticia").texto)
        self.assertIn("origen, el destino", self.preguntar("quiero ver vuelos").texto)

    def test_alias_y_fecha(self):
        self.assertEqual(motor.interpretar_vuelo("vuelo a cartagena")["destino"], "Cartagena de Indias")
        d = motor.interpretar_vuelo("vuelos de Cali a Bogotá el 2026-12-20")
        self.assertEqual((d["origen"], d["destino"], d["fecha"].isoformat()), ("Cali", "Bogotá", "2026-12-20"))

    def test_guia_de_compra(self):
        r = self.preguntar("¿cómo puedo reservar?")
        self.assertIn("24 horas", r.texto)
        self.assertTrue(r.enlaces)

    def test_estado_para_cliente_y_visitante(self):
        reserva = servicios.comprar(self.cliente, [{"vuelo": self.vuelo.codigo, "regreso": "", "viajeros": [viajero()]}], self.tarjeta)[0]
        r = self.preguntar("estado de mis compras")
        self.assertIn(reserva.codigo, r.texto)
        self.assertIn("comprada", r.texto)
        r = self.preguntar(f"qué pasó con {reserva.codigo}")
        self.assertIn(reserva.codigo, r.texto)
        from django.contrib.auth.models import AnonymousUser
        self.assertIn("iniciar sesión", self.preguntar("estado de mis reservas", AnonymousUser()).texto)

    def test_estado_no_revela_reservas_ajenas(self):
        reserva = servicios.comprar(self.cliente, [{"vuelo": self.vuelo.codigo, "regreso": "", "viajeros": [viajero()]}], self.tarjeta)[0]
        r = self.preguntar(f"estado de {reserva.codigo}", self.otro)
        self.assertIn("No encontré", r.texto)
        self.assertNotIn(self.vuelo.codigo, r.texto)

    def test_preguntas_frecuentes(self):
        for pregunta, clave in [("¿puedo cancelar mi compra?", "1 hora"), ("¿cuánto equipaje puedo llevar?", "equipaje"),
                                ("¿cuándo abre el check-in?", "48 horas"), ("quiero cambiar mi silla", "una sola vez")]:
            self.assertIn(clave, self.preguntar(pregunta).texto)

    def test_derivar_a_administrador(self):
        r = self.preguntar("quiero hablar con un administrador")
        c = Conversacion.objects.get()
        self.assertEqual((c.usuario, c.origen), (self.cliente, Conversacion.Origen.CHATBOT))
        self.assertIn("administradores", r.texto)
        self.assertIn(str(c.pk), r.enlaces[0]["url"])

    def test_visitante_no_deriva(self):
        from django.contrib.auth.models import AnonymousUser
        r = self.preguntar("quiero un asesor", AnonymousUser())
        self.assertIn("iniciar sesión", r.texto)
        self.assertEqual(Conversacion.objects.count(), 0)

    def test_fuera_de_alcance_no_bloquea(self):
        r = self.preguntar("¿quién ganó el partido de anoche?")
        self.assertIn("se sale de lo que puedo responder", r.texto)
        self.assertIn("Puedo ayudarte", r.texto)
        self.assertIn(self.madrid.codigo, self.preguntar("vuelos a Madrid").texto)


class ChatVistasTests(BaseReservas):
    def test_visitante_con_historial_de_sesion(self):
        self.client.post(reverse("chatbot:chat"), {"texto": "¿puedo reservar un vuelo?"})
        r = self.client.get(reverse("chatbot:chat"))
        self.assertContains(r, "puedo reservar un vuelo")
        self.assertContains(r, "24 horas")
        self.client.post(reverse("chatbot:nueva"))
        self.assertNotContains(self.client.get(reverse("chatbot:chat")), "puedo reservar un vuelo")

    def test_cliente_conserva_historial_entre_sesiones(self):
        self.client.force_login(self.cliente)
        self.client.post(reverse("chatbot:chat"), {"texto": "equipaje"})
        self.client.logout()
        self.client.force_login(self.cliente)
        self.assertContains(self.client.get(reverse("chatbot:chat")), "equipaje")

    def test_historial_privado_entre_usuarios(self):
        self.client.force_login(self.cliente)
        self.client.post(reverse("chatbot:chat"), {"texto": "mensaje secreto de cliente"})
        chat_id = self.client.session["chat_id"]
        self.client.force_login(self.otro)
        s = self.client.session
        s["chat_id"] = chat_id
        s.save()
        self.assertNotContains(self.client.get(reverse("chatbot:chat")), "mensaje secreto de cliente")

    def test_admin_y_xss(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse("chatbot:chat")).status_code, 403)
        self.client.force_login(self.cliente)
        self.client.post(reverse("chatbot:chat"), {"texto": "<script>alert(1)</script>"})
        r = self.client.get(reverse("chatbot:chat"))
        self.assertNotContains(r, "<script>alert(1)</script>")
        self.assertContains(r, "&lt;script&gt;")
