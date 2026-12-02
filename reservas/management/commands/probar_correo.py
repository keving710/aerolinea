"""Envía un correo de prueba para comprobar que el envío real funciona.

    python manage.py probar_correo tucorreo@gmail.com

A diferencia de los correos de la aplicación (que registran el error y siguen), este comando muestra el error
exacto del servidor de correo para poder corregir la configuración.
"""
from django.conf import settings
from django.core.mail import send_mail
from django.core.management.base import BaseCommand, CommandError
from django.core.validators import validate_email
from django.core.exceptions import ValidationError


class Command(BaseCommand):
    help = "Envía un correo de prueba con la configuración actual (EMAIL_HOST, etc.)."

    def add_arguments(self, parser):
        parser.add_argument("destino", help="Dirección que debe recibir el correo de prueba.")

    def handle(self, *args, destino, **opciones):
        try:
            validate_email(destino)
        except ValidationError:
            raise CommandError(f"«{destino}» no es una dirección de correo válida.")
        real = settings.EMAIL_BACKEND.endswith("smtp.EmailBackend")
        self.stdout.write(f"Servidor: {settings.EMAIL_HOST}:{settings.EMAIL_PORT} (usuario {settings.EMAIL_HOST_USER})"
                          if real else "Sin EMAIL_HOST: el correo solo se imprimirá aquí, NO llegará a ninguna bandeja.")
        try:
            send_mail("Prueba de correo · Tiquetes aéreos",
                      "Si lees esto, el envío de correos de Tiquetes aéreos funciona.\n\nTiquetes aéreos",
                      settings.DEFAULT_FROM_EMAIL, [destino], fail_silently=False)
        except Exception as error:
            raise CommandError(f"No se pudo enviar: {error}")
        if real:
            self.stdout.write(self.style.SUCCESS(f"Enviado a {destino}. Revisa la bandeja (y la carpeta de spam)."))
        else:
            self.stdout.write(self.style.WARNING("Configura EMAIL_HOST para enviar de verdad (ver docs/CORREO.md)."))
