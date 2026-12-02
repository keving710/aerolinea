"""Lectura opcional de un archivo `.env` local (sin dependencias).

Cada línea `CLAVE=valor` se agrega al entorno solo si esa variable no estaba ya definida, así que las variables
reales (por ejemplo las de Vercel) siempre ganan. El archivo `.env` está en `.gitignore`: no se sube a GitHub.
"""
import os
from pathlib import Path


def cargar_env(ruta):
    """Carga `ruta` si existe. Devuelve cuántas variables nuevas definió."""
    ruta = Path(ruta)
    if not ruta.is_file():
        return 0
    nuevas = 0
    for linea in ruta.read_text(encoding="utf-8-sig").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#") or "=" not in linea:
            continue
        clave, _, valor = linea.partition("=")
        clave, valor = clave.strip(), valor.strip()
        if len(valor) >= 2 and valor[0] == valor[-1] and valor[0] in "\"'":
            valor = valor[1:-1]
        if clave and clave not in os.environ:
            os.environ[clave] = valor
            nuevas += 1
    return nuevas
