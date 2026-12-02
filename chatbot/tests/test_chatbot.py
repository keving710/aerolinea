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


class ComprensionTests(BaseReservas):
    def setUp(self):
        super().setUp()
        self.madrid = self.crear_vuelo(origen="Pereira", destino="Madrid", tipo="internacional", costo="3000000", dias=20)
        self.chat = Chat.objects.create(usuario=self.cliente)

    def preguntar(self, texto):
        return motor.responder(self.cliente, self.chat, texto)

    def test_corrige_errores_de_ortografia(self):
        self.assertEqual(motor.corregir("Vuleos a Medelin"), "vuelos a medellin")
        self.assertIn(self.madrid.codigo, self.preguntar("vuleos de Pereira a Madrdi").texto)
        self.assertIn("1 hora", self.preguntar("¿puedo canselar mi compra?").texto)
        self.assertIn("48 horas", self.preguntar("como hago el chekin").texto)

    def test_sinonimos(self):
        self.assertIn("1 hora", self.preguntar("quiero anular mi pasaje").texto)
        self.assertIn("una sola vez", self.preguntar("cambiar mi puesto").texto)
        self.assertIn(self.madrid.codigo, self.preguntar("viajes a Madrid").texto)
        self.assertNotIn("sale", self.preguntar("estado de mis boletos").texto.split("\n")[0])  # va a «estado», no a vuelos

    def test_no_cambia_palabras_normales(self):
        for frase in ("quién ganó el partido de anoche", "cuando llueve hace frío", "el perro corre"):
            self.assertEqual(motor.corregir(frase), motor._n(frase))

    def test_saludo_y_preguntas_frecuentes(self):
        r = self.preguntar("hola")
        self.assertIn("asistente", r.texto)
        self.assertEqual(r.sugerencias, motor.sugerir())
        r = self.preguntar("preguntas frecuentes")
        self.assertEqual(r.sugerencias, motor.SUGERENCIAS_FAQ)

    def test_todas_las_sugerencias_tienen_respuesta_propia(self):
        for sug in motor.SUGERENCIAS_BASE + motor.SUGERENCIAS_FAQ:
            r = self.preguntar(sug)
            self.assertNotIn("se sale de lo que puedo responder", r.texto, sug)

    def test_botones_en_la_pagina_y_se_pueden_pulsar(self):
        self.client.force_login(self.cliente)
        self.client.post(reverse("chatbot:chat"), {"texto": "hola"})
        r = self.client.get(reverse("chatbot:chat"))
        self.assertContains(r, 'name="texto" value="Buscar vuelos"')
        self.client.post(reverse("chatbot:chat"), {"texto": "Preguntas frecuentes"})
        self.assertContains(self.client.get(reverse("chatbot:chat")), "¿Cómo cancelo mi compra?")
        # Solo el último mensaje del asistente muestra botones.
        self.assertEqual(self.client.get(reverse("chatbot:chat")).content.decode().count('value="Buscar vuelos"'), 0)


class ChatEnVivoTests(BaseReservas):
    AJAX = {"HTTP_X_REQUESTED_WITH": "XMLHttpRequest"}

    def test_respuesta_json_sin_recargar(self):
        self.client.force_login(self.cliente)
        r = self.client.post(reverse("chatbot:chat"), {"texto": "¿cómo reservo?"}, **self.AJAX)
        self.assertEqual(r.status_code, 200)
        datos = r.json()
        self.assertIn("24 horas", datos["texto"])
        self.assertTrue(datos["enlaces"])
        self.assertTrue(datos["sugerencias"])
        # El mensaje queda en el historial como en una carga normal.
        self.assertContains(self.client.get(reverse("chatbot:chat")), "24 horas")
        self.assertEqual(self.client.post(reverse("chatbot:chat"), {"texto": "  "}, **self.AJAX).status_code, 400)

    def test_visitante_tambien_y_sin_ajax_redirige(self):
        r = self.client.post(reverse("chatbot:chat"), {"texto": "hola"}, **self.AJAX)
        self.assertIn("asistente", r.json()["texto"])
        r = self.client.post(reverse("chatbot:chat") + "?embebido=1", {"texto": "hola"})
        self.assertRedirects(r, reverse("chatbot:chat") + "?embebido=1")

    def test_modo_panel_se_puede_incrustar_y_no_trae_la_barra(self):
        r = self.client.get(reverse("chatbot:chat"), {"embebido": "1"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.headers.get("X-Frame-Options"), "SAMEORIGIN")
        self.assertNotContains(r, "navbar")
        self.assertContains(r, "js/chat.js")

    def test_boton_flotante_solo_para_visitantes_y_clientes(self):
        self.assertContains(self.client.get(reverse("inicio")), "chat-panel")
        self.client.force_login(self.cliente)
        self.assertContains(self.client.get(reverse("inicio")), "chat-panel")
        self.client.force_login(self.admin)
        self.assertNotContains(self.client.get(reverse("inicio")), "chat-panel")

    def test_el_panel_no_se_expone_a_otros_sitios(self):
        # Las demás páginas siguen sin poder incrustarse (X-Frame-Options por defecto).
        self.assertEqual(self.client.get(reverse("inicio")).headers.get("X-Frame-Options"), "DENY")


class SugerenciasPorDefectoTests(BaseReservas):
    def test_toda_respuesta_trae_botones_salvo_la_derivacion(self):
        chat = Chat.objects.create(usuario=self.cliente)
        self.assertTrue(motor.responder(self.cliente, chat, "vuelos a Leticia").sugerencias)   # sin resultados
        self.assertTrue(motor.responder(self.cliente, chat, "¿cuánto equipaje?").sugerencias)
        self.assertEqual(motor.responder(self.cliente, chat, "quiero un asesor").sugerencias, [])


class EnlacesEnPanelTests(BaseReservas):
    def test_enlaces_del_historial_salen_del_panel(self):
        """Dentro del iframe, los enlaces deben abrirse en la página completa: el resto del sitio no se puede incrustar."""
        self.client.force_login(self.cliente)
        self.client.post(reverse("chatbot:chat"), {"texto": "quiero hablar con un administrador"})
        panel = self.client.get(reverse("chatbot:chat"), {"embebido": "1"})
        self.assertContains(panel, 'target="_top"')
        completa = self.client.get(reverse("chatbot:chat"))
        self.assertNotContains(completa, 'target="_top"')
