"""Conversor de URL para ciudades: en la dirección va un nombre sin tildes (bogota, cucuta, san-jose-del-guaviare)
y la vista recibe el nombre real. Así la dirección de la portada es ASCII y no depende de cómo el servidor
(Vercel) decodifique las tildes de la ruta."""
import re
import unicodedata

from . import reglas


def _slug(nombre):
    base = unicodedata.normalize("NFKD", str(nombre)).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", base.lower()).strip("-")


def _ciudades():
    return {_slug(c): c for c in (*reglas.CIUDADES_NACIONALES, *reglas.ORIGENES_INTERNACIONALES, *reglas.DESTINOS_INTERNACIONALES)}


class CiudadConverter:
    regex = "[a-z0-9-]+"

    def to_python(self, value):
        try:
            return _ciudades()[value]
        except KeyError:
            raise ValueError(value)   # sin coincidencia: Django responde 404

    def to_url(self, value):
        return _slug(value)
