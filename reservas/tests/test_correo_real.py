import os
import tempfile
from io import StringIO
from pathlib import Path
from unittest import mock

from django.core import mail
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, override_settings

from config.entorno import cargar_env


class CargarEnvTests(SimpleTestCase):
    def escribir(self, texto):
        carpeta = tempfile.mkdtemp()
        ruta = Path(carpeta) / ".env"
        ruta.write_text(texto, encoding="utf-8")
        return ruta

    def test_lee_claves_comentarios_y_comillas(self):
        ruta = self.escribir('# comentario\nPRUEBA_A=uno\n\nPRUEBA_B = "dos palabras"\nPRUEBA_C=\'tres\'\nsin_igual\nPRUEBA_D=a=b\n')
        with mock.patch.dict(os.environ, {}, clear=False):
            self.assertEqual(cargar_env(ruta), 4)
            self.assertEqual((os.environ["PRUEBA_A"], os.environ["PRUEBA_B"], os.environ["PRUEBA_C"], os.environ["PRUEBA_D"]),
                             ("uno", "dos palabras", "tres", "a=b"))
            for k in ("PRUEBA_A", "PRUEBA_B", "PRUEBA_C", "PRUEBA_D"):
                del os.environ[k]

    def test_las_variables_reales_tienen_prioridad(self):
        ruta = self.escribir("PRUEBA_E=del_archivo\n")
        with mock.patch.dict(os.environ, {"PRUEBA_E": "del_entorno"}):
            self.assertEqual(cargar_env(ruta), 0)
            self.assertEqual(os.environ["PRUEBA_E"], "del_entorno")

    def test_sin_archivo_no_pasa_nada(self):
        self.assertEqual(cargar_env(Path(tempfile.mkdtemp()) / "no_existe.env"), 0)


class ProbarCorreoTests(SimpleTestCase):
    def ejecutar(self, destino):
        salida = StringIO()
        call_command("probar_correo", destino, stdout=salida)
        return salida.getvalue()

    def test_envia_y_avisa_cuando_no_es_envio_real(self):
        texto = self.ejecutar("alguien@ejemplo.com")      # en las pruebas el backend es locmem, no SMTP
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ["alguien@ejemplo.com"])
        self.assertIn("EMAIL_HOST", texto)

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.smtp.EmailBackend", EMAIL_HOST="smtp.invalido.test", EMAIL_PORT=587)
    def test_muestra_el_error_real_si_el_servidor_falla(self):
        with mock.patch("reservas.management.commands.probar_correo.send_mail", side_effect=OSError("Credenciales rechazadas")):
            with self.assertRaisesMessage(CommandError, "Credenciales rechazadas"):
                self.ejecutar("alguien@ejemplo.com")

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.smtp.EmailBackend", EMAIL_HOST="smtp.gmail.com", EMAIL_HOST_USER="a@b.com")
    def test_con_smtp_confirma_el_envio(self):
        with mock.patch("reservas.management.commands.probar_correo.send_mail", return_value=1) as envio:
            self.assertIn("Enviado a alguien@ejemplo.com", self.ejecutar("alguien@ejemplo.com"))
        self.assertFalse(envio.call_args.kwargs["fail_silently"])

    def test_direccion_invalida(self):
        with self.assertRaisesMessage(CommandError, "no es una dirección"):
            self.ejecutar("esto-no-es-un-correo")
