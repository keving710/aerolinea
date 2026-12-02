import re
from unittest import mock

from django.core import mail
from django.test import TestCase
from django.urls import reverse

from usuarios.models import Usuario

CLAVE_NUEVA = "NuevaClave#2026"


class RecuperarContrasena(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.cliente = Usuario.objects.create_user("cli", password="ClaveVieja#1", email="cli@example.com",
                                                  first_name="Ana", rol=Usuario.Rol.CLIENTE)
        cls.admin = Usuario.objects.create_user("adm", password="ClaveVieja#1", email="adm@example.com", rol=Usuario.Rol.ADMINISTRADOR)

    def pedir(self, correo):
        return self.client.post(reverse("usuarios:recuperar"), {"email": correo})

    def enlace(self):
        return re.search(r"https?://testserver(\S+)", mail.outbox[-1].body).group(1)

    def test_el_login_ofrece_recuperar_la_contrasena(self):
        r = self.client.get(reverse("usuarios:login"))
        self.assertContains(r, "¿Olvidaste tu contraseña?")
        self.assertContains(r, reverse("usuarios:recuperar"))
        self.assertContains(self.client.get(reverse("usuarios:recuperar")), "Enviar enlace")

    def test_envia_el_enlace_al_correo_del_cliente_y_del_administrador(self):
        for correo in ("cli@example.com", "ADM@example.com"):
            r = self.pedir(correo)
            self.assertRedirects(r, reverse("usuarios:recuperar_enviado"))
        self.assertEqual([m.to for m in mail.outbox], [["cli@example.com"], ["adm@example.com"]])
        self.assertIn("Restablece tu contraseña", mail.outbox[0].subject)
        self.assertIn("Hola Ana", mail.outbox[0].body)
        self.assertIn("/recuperar/", mail.outbox[0].body)

    def test_no_revela_si_el_correo_existe(self):
        r = self.pedir("nadie@example.com")
        self.assertRedirects(r, reverse("usuarios:recuperar_enviado"))
        self.assertEqual(len(mail.outbox), 0)

    def test_no_aplica_a_root_ni_a_cuentas_inactivas_o_sin_clave(self):
        Usuario.objects.create_user("rt", password="ClaveVieja#1", email="root@example.com", rol=Usuario.Rol.ROOT)
        Usuario.objects.create_user("inactivo", password="ClaveVieja#1", email="off@example.com", is_active=False)
        sin_clave = Usuario.objects.create_user("sc", email="sc@example.com", rol=Usuario.Rol.CLIENTE)
        sin_clave.set_unusable_password(); sin_clave.save()
        for correo in ("root@example.com", "off@example.com", "sc@example.com"):
            self.assertRedirects(self.pedir(correo), reverse("usuarios:recuperar_enviado"))
        self.assertEqual(len(mail.outbox), 0)

    def test_un_fallo_del_correo_no_da_error_ni_delata_la_cuenta(self):
        with mock.patch("django.core.mail.message.EmailMultiAlternatives.send", side_effect=OSError("smtp caído")):
            with self.assertLogs("django.contrib.auth", level="ERROR"):
                r = self.pedir("cli@example.com")
        self.assertRedirects(r, reverse("usuarios:recuperar_enviado"))

    def test_flujo_completo_cambia_la_clave_y_el_enlace_es_de_un_solo_uso(self):
        self.pedir("cli@example.com")
        enlace = self.enlace()
        r = self.client.get(enlace, follow=True)           # Django lo redirige a la página con la clave en sesión
        self.assertContains(r, "Crea tu nueva contraseña")
        url_form = r.redirect_chain[-1][0]
        # Contraseña débil: se rechaza y no cambia nada.
        r = self.client.post(url_form, {"new_password1": "abc", "new_password2": "abc"})
        self.assertEqual(r.status_code, 200)
        self.cliente.refresh_from_db()
        self.assertTrue(self.cliente.check_password("ClaveVieja#1"))
        # Contraseñas distintas.
        r = self.client.post(url_form, {"new_password1": CLAVE_NUEVA, "new_password2": CLAVE_NUEVA + "x"})
        self.assertEqual(r.status_code, 200)
        # Correcta.
        r = self.client.post(url_form, {"new_password1": CLAVE_NUEVA, "new_password2": CLAVE_NUEVA})
        self.assertRedirects(r, reverse("usuarios:recuperar_listo"))
        self.cliente.refresh_from_db()
        self.assertTrue(self.cliente.check_password(CLAVE_NUEVA))
        self.assertTrue(self.client.login(username="cli", password=CLAVE_NUEVA))
        # El mismo enlace ya no sirve.
        self.client.logout()
        self.assertContains(self.client.get(enlace, follow=True), "El enlace no es válido")

    def test_enlace_inventado_no_es_valido(self):
        r = self.client.get(reverse("usuarios:recuperar_confirmar", args=["MQ", "no-es-un-token"]))
        self.assertContains(r, "El enlace no es válido")

    def test_el_enlace_vence_en_una_hora(self):
        from django.conf import settings
        self.assertEqual(settings.PASSWORD_RESET_TIMEOUT, 3600)
