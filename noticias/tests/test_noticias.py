from django.urls import reverse

from noticias import servicios
from noticias.models import Conversacion, Noticia
from reservas.tests.base import BaseReservas
from usuarios.models import Usuario


class SuscripcionTests(BaseReservas):
    def test_el_cliente_se_suscribe_y_se_desuscribe_desde_su_perfil(self):
        self.client.force_login(self.cliente)
        self.assertContains(self.client.get(reverse("usuarios:perfil")), "No suscrito")
        self.client.post(reverse("noticias:suscripcion"), {"accion": "suscribir", "volver": "perfil"})
        self.cliente.refresh_from_db()
        self.assertTrue(self.cliente.suscrito_noticias)
        self.assertContains(self.client.get(reverse("usuarios:perfil")), "Suscrito")
        self.client.post(reverse("noticias:suscripcion"), {"accion": "cancelar"})
        self.cliente.refresh_from_db()
        self.assertFalse(self.cliente.suscrito_noticias)

    def test_solo_el_cliente_se_suscribe_y_exige_post(self):
        self.client.force_login(self.admin)
        self.assertEqual(self.client.post(reverse("noticias:suscripcion"), {"accion": "suscribir"}).status_code, 403)
        self.client.force_login(self.cliente)
        self.assertEqual(self.client.get(reverse("noticias:suscripcion")).status_code, 405)
        self.client.logout()
        self.assertEqual(self.client.post(reverse("noticias:suscripcion"), {"accion": "suscribir"}).status_code, 302)
        self.assertFalse(Usuario.objects.get(pk=self.cliente.pk).suscrito_noticias)


class NoticiasAutomaticasTests(BaseReservas):
    def test_un_vuelo_nuevo_genera_su_noticia_con_fecha_hora_origen_y_destino(self):
        n = Noticia.objects.get(vuelo=self.vuelo, tipo="vuelo_nuevo")
        for texto in (self.vuelo.codigo, self.vuelo.salida_local, "Pereira", "Bogotá"):
            self.assertIn(texto, n.texto + n.titulo)
        self.client.force_login(self.cliente)
        self.assertContains(self.client.get(reverse("noticias:inicio")), "Pereira → Bogotá")

    def test_no_se_duplica_la_noticia_al_guardar_otra_vez(self):
        self.vuelo.save()
        self.assertEqual(Noticia.objects.filter(vuelo=self.vuelo, tipo="vuelo_nuevo").count(), 1)

    def test_aplicar_promocion_la_publica_sin_otra_accion(self):
        self.client.force_login(self.admin)
        self.client.post(reverse("vuelos:promocion", args=[self.vuelo.codigo]), {"descuento": "25"})
        n = Noticia.objects.get(vuelo=self.vuelo, tipo="promocion", activa=True)
        self.assertEqual(n.descuento, 25)
        self.assertIn("25", n.titulo)
        # Cambiar el porcentaje reemplaza el anuncio; retirarla lo oculta.
        self.client.post(reverse("vuelos:promocion", args=[self.vuelo.codigo]), {"descuento": "40"})
        self.assertEqual(Noticia.objects.filter(vuelo=self.vuelo, tipo="promocion", activa=True).get().descuento, 40)
        self.client.post(reverse("vuelos:promocion", args=[self.vuelo.codigo]), {"descuento": "0"})
        self.assertFalse(Noticia.objects.filter(vuelo=self.vuelo, tipo="promocion", activa=True).exists())

    def test_solo_los_suscritos_ven_las_promociones_vigentes(self):
        self.client.force_login(self.admin)
        self.client.post(reverse("vuelos:promocion", args=[self.vuelo.codigo]), {"descuento": "30"})
        self.client.force_login(self.cliente)
        r = self.client.get(reverse("noticias:inicio"))
        self.assertNotContains(r, "-30%")
        self.assertContains(r, "Solo los usuarios suscritos reciben las promociones")
        servicios.cambiar_suscripcion(self.cliente, True)
        r = self.client.get(reverse("noticias:inicio"))
        self.assertContains(r, "-30%")
        self.assertContains(r, self.vuelo.codigo)

    def test_una_promocion_de_un_vuelo_sin_cupos_o_pasado_no_se_muestra(self):
        self.client.force_login(self.admin)
        self.client.post(reverse("vuelos:promocion", args=[self.vuelo.codigo]), {"descuento": "30"})
        servicios.cambiar_suscripcion(self.cliente, True)
        from vuelos.models import Vuelo
        Vuelo.objects.filter(pk=self.vuelo.pk).update(estado="cancelado")
        self.client.force_login(self.cliente)
        self.assertNotContains(self.client.get(reverse("noticias:inicio")), "-30%")

    def test_visitante_y_root_no_acceden_al_modulo(self):
        self.assertEqual(self.client.get(reverse("noticias:inicio")).status_code, 302)
        self.client.force_login(self.root)
        self.assertEqual(self.client.get(reverse("noticias:inicio")).status_code, 403)


class MensajeriaTests(BaseReservas):
    def test_el_usuario_escribe_el_administrador_responde_y_el_usuario_lo_ve(self):
        self.client.force_login(self.cliente)
        r = self.client.post(reverse("noticias:mensaje_nuevo"), {"asunto": "Duda con mi compra", "texto": "¿Puedo cambiar la fecha?"})
        c = Conversacion.objects.get()
        self.assertRedirects(r, reverse("noticias:conversacion", args=[c.pk]))
        self.assertEqual(servicios.sin_leer(self.cliente), 0)

        self.client.force_login(self.admin)
        self.assertEqual(servicios.sin_leer(self.admin), 1)
        self.assertContains(self.client.get(reverse("noticias:mensajes")), "Duda con mi compra")
        r = self.client.get(reverse("noticias:conversacion", args=[c.pk]))
        self.assertContains(r, "¿Puedo cambiar la fecha?")
        self.assertEqual(servicios.sin_leer(self.admin), 0)
        self.client.post(reverse("noticias:conversacion", args=[c.pk]), {"texto": "No hay cambios de fecha, pero puedes cancelar."})

        self.client.force_login(self.cliente)
        self.assertEqual(servicios.sin_leer(self.cliente), 1)
        self.assertContains(self.client.get(reverse("noticias:conversacion", args=[c.pk])), "No hay cambios de fecha")
        self.assertEqual(servicios.sin_leer(self.cliente), 0)

    def test_otro_cliente_no_ve_la_conversacion(self):
        c = servicios.crear_conversacion(self.cliente, "Privado", "Hola")
        self.client.force_login(self.otro)
        self.assertEqual(self.client.get(reverse("noticias:conversacion", args=[c.pk])).status_code, 404)
        self.assertNotContains(self.client.get(reverse("noticias:mensajes")), "Privado")

    def test_el_root_puede_leer_y_el_administrador_no_inicia_conversaciones(self):
        c = servicios.crear_conversacion(self.cliente, "Hola", "Texto")
        self.client.force_login(self.root)
        self.assertEqual(self.client.get(reverse("noticias:conversacion", args=[c.pk])).status_code, 200)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse("noticias:mensaje_nuevo")).status_code, 403)

    def test_validaciones_y_html_escapado(self):
        self.client.force_login(self.cliente)
        r = self.client.post(reverse("noticias:mensaje_nuevo"), {"asunto": "  ", "texto": "x"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(Conversacion.objects.count(), 0)
        self.client.post(reverse("noticias:mensaje_nuevo"), {"asunto": "XSS", "texto": "<script>alert(1)</script>"})
        c = Conversacion.objects.get()
        self.assertNotContains(self.client.get(reverse("noticias:conversacion", args=[c.pk])), "<script>alert(1)")

    def test_visitante_es_enviado_a_iniciar_sesion(self):
        self.assertEqual(self.client.get(reverse("noticias:mensajes")).status_code, 302)


class EstadoYAvisoTests(BaseReservas):
    def setUp(self):
        super().setUp()
        self.conv = servicios.crear_conversacion(self.cliente, "Duda", "¿Puedo cambiar mi vuelo?")

    def estado(self, usuario=None):
        return servicios.conversaciones_de(usuario or self.admin).get(pk=self.conv.pk).ultimo_admin

    def test_pendiente_hasta_que_un_administrador_responde(self):
        self.assertFalse(self.estado())
        self.assertEqual(servicios.pendientes(self.admin), 1)
        servicios.responder(self.conv, self.admin, "Claro, escríbenos el código.")
        self.assertTrue(self.estado())
        self.assertEqual(servicios.pendientes(self.admin), 0)
        servicios.responder(self.conv, self.cliente, "Gracias")
        self.assertFalse(self.estado())

    def test_filtros_de_la_bandeja(self):
        self.client.force_login(self.admin)
        url = reverse("noticias:mensajes")
        self.assertContains(self.client.get(url, {"estado": "pendiente"}), "Duda")
        self.assertNotContains(self.client.get(url, {"estado": "respondida"}), "Duda")
        servicios.responder(self.conv, self.admin, "Listo")
        self.assertNotContains(self.client.get(url, {"estado": "pendiente"}), "Duda")
        self.assertContains(self.client.get(url, {"estado": "respondida"}), "Duda")
        self.assertContains(self.client.get(url, {"estado": "inventado"}), "Duda")

    def test_correo_al_cliente_y_nombre_del_administrador(self):
        from django.core import mail
        mail.outbox.clear()
        self.client.force_login(self.admin)
        r = self.client.post(reverse("noticias:conversacion", args=[self.conv.pk]), {"texto": "Hola, ya lo revisamos"}, follow=True)
        self.assertContains(r, self.admin.nombre_completo)
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, [self.cliente.email])
        self.assertIn("Duda", mail.outbox[0].subject)
        mail.outbox.clear()
        self.client.force_login(self.cliente)
        self.client.post(reverse("noticias:conversacion", args=[self.conv.pk]), {"texto": "Gracias"})
        self.assertEqual(len(mail.outbox), 0)  # el cliente al escribir no genera correo
