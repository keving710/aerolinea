"""Crea vuelos simulados para TODAS las rutas posibles: cada par de ciudades nacionales (en ambos sentidos)
y cada ruta internacional con su regreso. Es repetible: solo crea los vuelos que faltan.

Uso:
    python manage.py cargar_todas_las_rutas                      # 1 vuelo por ruta, en los próximos 60 días
    python manage.py cargar_todas_las_rutas --por-ruta 2 --dias 90
Las duraciones y los precios de las rutas que no están en `cargar_vuelos_demo` se estiman por la distancia
aproximada entre ciudades; son datos simulados, como el resto de los vuelos de demostración.
"""
import math
import random
from datetime import date, datetime, timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from usuarios.models import Usuario
from vuelos import reglas
from vuelos.management.commands.cargar_vuelos_demo import (
    HORAS_SALIDA, RUTAS_INTERNACIONALES, RUTAS_NACIONALES, _precio, _vendidos)
from vuelos.models import Vuelo

# Coordenadas aproximadas (latitud, longitud) para estimar distancias; no se usan para nada más.
COORDENADAS = {
    "Arauca": (7.09, -70.76), "Armenia": (4.53, -75.68), "Barranquilla": (10.96, -74.80), "Bogotá": (4.71, -74.07),
    "Bucaramanga": (7.12, -73.12), "Cali": (3.45, -76.53), "Cartagena de Indias": (10.39, -75.48),
    "Cúcuta": (7.89, -72.50), "Florencia": (1.61, -75.61), "Ibagué": (4.44, -75.24), "Inírida": (3.87, -67.92),
    "Leticia": (-4.21, -69.94), "Manizales": (5.07, -75.52), "Medellín": (6.24, -75.58), "Mitú": (1.25, -70.23),
    "Mocoa": (1.15, -76.65), "Montería": (8.75, -75.88), "Neiva": (2.93, -75.28), "Pasto": (1.21, -77.28),
    "Pereira": (4.81, -75.69), "Popayán": (2.44, -76.61), "Puerto Carreño": (6.19, -67.49),
    "Quibdó": (5.69, -76.66), "Riohacha": (11.54, -72.91), "San Andrés": (12.58, -81.70),
    "San José del Guaviare": (2.57, -72.64), "Santa Marta": (11.24, -74.20), "Sincelejo": (9.30, -75.40),
    "Tunja": (5.54, -73.36), "Valledupar": (10.48, -73.25), "Villavicencio": (4.15, -73.63), "Yopal": (5.34, -72.40),
}

CONOCIDAS_NACIONALES = {(o, d): (m, p) for o, d, m, p in RUTAS_NACIONALES}
CONOCIDAS_NACIONALES.update({(d, o): v for (o, d), v in list(CONOCIDAS_NACIONALES.items()) if (d, o) not in CONOCIDAS_NACIONALES})
PRECIOS_INTERNACIONALES = {(o, d): p for o, d, _m, p in RUTAS_INTERNACIONALES}


def kilometros(a, b):
    (la1, lo1), (la2, lo2) = (math.radians(x) for x in COORDENADAS[a]), (math.radians(x) for x in COORDENADAS[b])
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(h))


def estimar_nacional(origen, destino):
    """(minutos, precio base COP) de una ruta nacional: el valor conocido o una estimación por distancia."""
    if (origen, destino) in CONOCIDAS_NACIONALES:
        return CONOCIDAS_NACIONALES[(origen, destino)]
    km = kilometros(origen, destino)
    minutos = int(round((35 + km / 11) / 5) * 5)
    precio = int(round(150_000 + km * 280, -4))
    return max(minutos, 35), max(precio, 150_000)


def estimar_internacional(origen, destino):
    minutos = reglas.duracion_estimada(origen, destino)
    precio = PRECIOS_INTERNACIONALES.get((origen, destino)) or int(round(minutos * 5_200, -4))
    return minutos, precio


class Command(BaseCommand):
    help = "Crea vuelos simulados para todas las rutas posibles (solo los que faltan)."

    def add_arguments(self, parser):
        parser.add_argument("--dias", type=int, default=60, help="Ventana de días hacia adelante (por defecto 60).")
        parser.add_argument("--por-ruta", type=int, default=1, help="Vuelos futuros que debe tener cada ruta (por defecto 1).")
        parser.add_argument("--semilla", type=int, default=None, help="Semilla aleatoria para resultados repetibles.")

    def _creador(self):
        usuario = (Usuario.objects.filter(rol=Usuario.Rol.ADMINISTRADOR).order_by("pk").first()
                   or Usuario.objects.filter(rol=Usuario.Rol.ROOT).order_by("pk").first())
        if usuario is None:
            raise CommandError("No hay usuario root ni administrador. Ejecuta primero `python manage.py migrate`.")
        return usuario

    def handle(self, *args, **opciones):
        if opciones["dias"] < 2 or opciones["por_ruta"] < 1:
            raise CommandError("--dias debe ser al menos 2 y --por-ruta al menos 1.")
        rng = random.Random(opciones["semilla"])
        creador = self._creador()
        ahora = timezone.now()
        hoy = date.today()
        n_dias = opciones["dias"]

        futuros = Vuelo.objects.filter(estado=Vuelo.Estado.PROGRAMADO, salida__gt=ahora)
        existentes = {}
        for origen, destino, ida in futuros.values_list("origen", "destino", "vuelo_ida_id"):
            existentes[(origen, destino, ida is None)] = existentes.get((origen, destino, ida is None), 0) + 1

        def dias_para(faltan):
            return rng.sample(range(1, n_dias + 1), min(faltan, n_dias)) + [rng.randint(1, n_dias) for _ in range(max(0, faltan - n_dias))]

        def salida_local(dia):
            return datetime.combine(hoy + timedelta(days=dia), rng.choice(HORAS_SALIDA))

        nacionales = internacionales = 0
        ciudades = reglas.CIUDADES_NACIONALES
        for origen in ciudades:
            for destino in ciudades:
                if origen == destino:
                    continue
                faltan = opciones["por_ruta"] - existentes.get((origen, destino, True), 0)
                if faltan <= 0:
                    continue
                minutos, base = estimar_nacional(origen, destino)
                for dia in dias_para(faltan):
                    salida_utc = reglas.a_utc(salida_local(dia), reglas.TZ_COLOMBIA)
                    Vuelo.objects.create(
                        tipo=Vuelo.Tipo.NACIONAL, origen=origen, destino=destino, salida=salida_utc,
                        llegada=salida_utc + timedelta(minutes=minutos), duracion_minutos=minutos,
                        costo_persona=_precio(base, rng), capacidad=reglas.CAPACIDAD_NACIONAL,
                        tiquetes_vendidos=_vendidos(reglas.CAPACIDAD_NACIONAL, rng), creado_por=creador)
                    nacionales += 1
            self.stdout.write(f"  {origen}: listo")

        for origen in reglas.ORIGENES_INTERNACIONALES:
            for destino in reglas.DESTINOS_INTERNACIONALES:
                faltan = opciones["por_ruta"] - existentes.get((origen, destino, True), 0)
                if faltan <= 0:
                    continue
                minutos, base = estimar_internacional(origen, destino)
                zona_destino = reglas.zona_de(destino)
                for dia in dias_para(faltan):
                    salida_ida, llegada_ida = reglas.calcular_llegada_internacional(
                        salida_local(dia), reglas.zona_de(origen), destino, minutos)
                    dia_regreso = llegada_ida.astimezone(zona_destino).date() + timedelta(days=rng.randint(3, 15))
                    minutos_r = minutos + rng.choice([-20, -10, 0, 15, 30])
                    salida_r, llegada_r = reglas.calcular_llegada_internacional(
                        datetime.combine(dia_regreso, rng.choice(HORAS_SALIDA)), zona_destino, origen, minutos_r)
                    with transaction.atomic():
                        ida = Vuelo.objects.create(
                            tipo=Vuelo.Tipo.INTERNACIONAL, origen=origen, destino=destino, salida=salida_ida,
                            llegada=llegada_ida, duracion_minutos=minutos, costo_persona=_precio(base, rng),
                            capacidad=reglas.CAPACIDAD_INTERNACIONAL,
                            tiquetes_vendidos=_vendidos(reglas.CAPACIDAD_INTERNACIONAL, rng), creado_por=creador)
                        Vuelo.objects.create(
                            tipo=Vuelo.Tipo.INTERNACIONAL, origen=destino, destino=origen, salida=salida_r,
                            llegada=llegada_r, duracion_minutos=minutos_r, costo_persona=_precio(base, rng),
                            capacidad=reglas.CAPACIDAD_INTERNACIONAL,
                            tiquetes_vendidos=_vendidos(reglas.CAPACIDAD_INTERNACIONAL, rng),
                            creado_por=creador, vuelo_ida=ida)
                    internacionales += 2

        self.stdout.write(self.style.SUCCESS(
            f"Vuelos creados: {nacionales} nacionales y {internacionales} internacionales "
            f"({internacionales // 2} con regreso). Creador: {creador.username}."))
