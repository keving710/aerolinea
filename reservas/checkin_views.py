"""Vistas del check-in (HU 40–45). Solo clientes autenticados."""
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import Http404, HttpResponse
from urllib.parse import urlencode

from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from usuarios.models import Usuario
from usuarios.permisos import rol_requerido

from . import checkin
from .models import Tiquete

SOLO_CLIENTE = rol_requerido(Usuario.Rol.CLIENTE)


def _fila(tiquete):
    return {"t": tiquete, "motivo": checkin.motivo_no_permitido(tiquete),
            "silla_motivo": checkin.puede_cambiar_silla(tiquete)}


def _qs(consulta, apellido):
    """Parámetros de la búsqueda rápida para conservarla entre páginas."""
    return "?" + urlencode({"q": consulta, "apellido": apellido}) if consulta else ""


def _tiquete_gestionable(request, pk, consulta="", apellido=""):
    """Un tiquete propio o encontrado con el código/documento (y apellido) de la búsqueda rápida."""
    tiquete = checkin.autorizados(request.user, [pk], consulta, apellido).first()
    if tiquete is None:
        raise Http404
    return tiquete


@SOLO_CLIENTE
@never_cache
def panel(request):
    """HU 42 + HU 41: mis tiquetes comprados y búsqueda rápida por código o documento."""
    consulta = (request.GET.get("q") or "").strip()
    apellido = (request.GET.get("apellido") or "").strip()
    filas_q, falta_apellido = None, False
    if consulta and len(apellido) < 2:
        falta_apellido = True
    elif consulta:
        filas_q = [_fila(t) for t in checkin.buscar_rapido(consulta, apellido)]
    filas = [_fila(t) for t in checkin.tiquetes_del_cliente(request.user)]
    return render(request, "reservas/checkin.html", {
        "filas": filas, "consulta": consulta, "apellido": apellido, "filas_q": filas_q, "falta_apellido": falta_apellido,
        "qs": _qs(consulta, apellido),
        "cierre": checkin.CIERRE_MINUTOS, "apertura": checkin.APERTURA_HORAS,
    })


@SOLO_CLIENTE
@require_POST
def completar(request):
    """Check-in individual o grupal de los tiquetes marcados."""
    ids = request.POST.getlist("tiquetes")
    consulta = (request.POST.get("q") or "").strip()
    apellido = (request.POST.get("apellido") or "").strip()
    destino = reverse("reservas:checkin") + _qs(consulta, apellido)
    permitidos = list(checkin.autorizados(request.user, ids, consulta, apellido).values_list("pk", flat=True))
    if not permitidos:
        messages.error(request, "Marca al menos un tiquete para hacer el check-in.")
        return redirect(destino)
    hechos, rechazados = checkin.completar(permitidos)
    if hechos:
        sillas = ", ".join(f"{t.nombre_completo} (silla {t.silla})" for t in hechos)
        messages.success(request, f"Check-in completado: {sillas}. Enviamos el pasabordo en PDF al correo de cada viajero.")
    for t, motivo in rechazados:
        messages.error(request, f"{t.nombre_completo} · {t.vuelo.codigo}: {motivo}")
    return redirect(destino)


@SOLO_CLIENTE
@never_cache
def silla(request, pk):
    """HU 43–44: mapa de sillas y cambio de silla."""
    consulta = (request.GET.get("q") or request.POST.get("q") or "").strip()
    apellido = (request.GET.get("apellido") or request.POST.get("apellido") or "").strip()
    tiquete = _tiquete_gestionable(request, pk, consulta, apellido)
    if request.method == "POST":
        try:
            checkin.cambiar_silla(tiquete.pk, request.POST.get("silla"))
        except ValidationError as e:
            messages.error(request, " ".join(e.messages))
        else:
            messages.success(request, "Silla actualizada. Recuerda que no podrás cambiarla de nuevo.")
        return redirect(reverse("reservas:checkin_silla", args=[tiquete.pk]) + _qs(consulta, apellido))
    return render(request, "reservas/checkin_silla.html", {
        "t": tiquete, "mapa": checkin.mapa(tiquete), "motivo": checkin.puede_cambiar_silla(tiquete),
        "consulta": consulta, "apellido": apellido, "qs": _qs(consulta, apellido), "motivo_checkin": checkin.motivo_no_permitido(tiquete),
    })


@SOLO_CLIENTE
def pasabordo(request, pk):
    """HU 45: descarga del pasabordo en PDF (solo el dueño de la compra, con check-in completado)."""
    from .pasabordo import generar_pdf
    tiquete = get_object_or_404(Tiquete.objects.select_related("reserva", "vuelo"), pk=pk, reserva__cliente=request.user)
    if not tiquete.checkin_completado:
        raise Http404
    respuesta = HttpResponse(generar_pdf(tiquete), content_type="application/pdf")
    respuesta["Content-Disposition"] = f'inline; filename="pasabordo-{tiquete.vuelo.codigo}-{tiquete.silla}.pdf"'
    return respuesta
