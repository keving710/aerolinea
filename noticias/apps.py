from django.apps import AppConfig


class NoticiasConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "noticias"
    verbose_name = "Noticias y mensajería"

    def ready(self):
        from . import signals  # noqa: F401
