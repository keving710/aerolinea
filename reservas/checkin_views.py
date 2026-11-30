"""Vistas del check-in (HU 40–45). Solo clientes autenticados."""
from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import Http404, HttpResponse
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


def _tiquete_gestionable(request, pk, consulta=""):
    """Un tiquete propio o encontrado con el código/documento de la búsqueda rápida."""
    tiquete = checkin.autorizados(request.user, [pk], consulta).first()
    if tiquete is None:
        raise Http404
    return tiquete


@SOLO_CLIENTE
@never_cache
def panel(request):
    """HU 42 + HU 41: mis tiquetes comprados y búsqueda rápida por código o documento."""
    consulta = (request.GET.get("q") or "").strip()
    filas_q = None
    if consulta:
        filas_q = [_fila(t) for t in checkin.buscar_rapido(consulta)]
    filas = [_fila(t) for t in checkin.tiquetes_del_cliente(request.user)]
    return render(request, "reservas/checkin.html", {
        "filas": filas, "consulta": consulta, "filas_q": filas_q,
        "cierre": checkin.CIERRE_MINUTOS, "apertura": checkin.APERTURA_HORAS,
    })


@SOLO_CLIENTE
@require_POST
def completar(request):
    """Check-in individual o grupal de los tiquetes marcados."""
    ids = request.POST.getlist("tiquetes")
    consulta = (request.POST.get("q") or "").strip()
    destino = f"{reverse('reservas:checkin')}" + (f"?q={consulta}" if consulta else "")
    permitidos = list(checkin.autorizados(request.user, ids, consulta).values_list("pk", flat=True))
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
    tiquete = _tiquete_gestionable(request, pk, consulta)
    if request.method == "POST":
        try:
            checkin.cambiar_silla(tiquete.pk, request.POST.get("silla"))
        except ValidationError as e:
            messages.error(request, " ".join(e.messages))
        else:
            messages.success(request, "Silla actualizada. Recuerda que no podrás cambiarla de nuevo.")
        url = reverse("reservas:checkin_silla", args=[tiquete.pk])
        return redirect(url + (f"?q={consulta}" if consulta else ""))
    return render(request, "reservas/checkin_silla.html", {
        "t": tiquete, "mapa": checkin.mapa(tiquete), "motivo": checkin.puede_cambiar_silla(tiquete),
        "consulta": consulta, "motivo_checkin": checkin.motivo_no_permitido(tiquete),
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
