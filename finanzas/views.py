from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Sum
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.formats import number_format
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_http_methods

from usuarios.models import Usuario
from usuarios.permisos import rol_requerido
from . import services
from .forms import OperacionForm, TarjetaForm
from .models import Movimiento, Tarjeta

SOLO_CLIENTE = rol_requerido(Usuario.Rol.CLIENTE)


@never_cache
@SOLO_CLIENTE
@require_http_methods(["GET"])
def panel(request):
    tarjetas = Tarjeta.objects.filter(cliente=request.user)
    movimientos = Movimiento.objects.filter(tarjeta__cliente=request.user).select_related("tarjeta")
    return render(request, "finanzas/panel.html", {
        "tarjetas": tarjetas, "saldo_total": tarjetas.aggregate(total=Sum("saldo"))["total"] or 0,
        "page_obj": Paginator(movimientos, 15).get_page(request.GET.get("page")),
    })


@sensitive_post_parameters("numero", "cvv")
@never_cache
@SOLO_CLIENTE
@require_http_methods(["GET", "POST"])
def nueva_tarjeta(request):
    # Si se llegó desde una compra o una reserva, al guardar se vuelve ahí (solo direcciones propias del sitio).
    siguiente = request.POST.get("next") or request.GET.get("next") or ""
    if not url_has_allowed_host_and_scheme(siguiente, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        siguiente = ""
    form = TarjetaForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        mes, anio = d["vencimiento"]
        try:
            tarjeta = services.registrar_tarjeta(request.user, d["numero"], d["tipo"], d["saldo"],
                                                 mes=mes, anio=anio, cvv=d["cvv"])
        except ValidationError as exc:
            form.add_error(None, exc)
        else:
            messages.success(request, f"Tarjeta {tarjeta} registrada correctamente."
                             + (" Ya puedes continuar con tu pago." if siguiente else ""))
            return redirect(siguiente or "finanzas:panel")
    return render(request, "finanzas/operacion.html", {
        "form": form, "titulo": "Registrar tarjeta", "boton": "Guardar tarjeta ficticia", "es_tarjeta": True,
        "siguiente": siguiente,
    })


@never_cache
@SOLO_CLIENTE
@require_http_methods(["GET", "POST"])
def operacion(request, pago=False):
    form = OperacionForm(request.user, request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        try:
            movimiento = (services.cobrar if pago else services.recargar)(
                request.user, d["tarjeta"].pk, d["valor"], d["referencia"])
        except ValidationError as exc:
            form.add_error(None, exc)
        else:
            messages.success(request, f"{'Pago simulado' if pago else 'Recarga'} registrado. "
                             f"Saldo resultante de la operación: COP {number_format(movimiento.saldo_resultante, 2, force_grouping=True)}.")
            return redirect("finanzas:panel")
    return render(request, "finanzas/operacion.html", {
        "form": form, "titulo": "Simular pago" if pago else "Recargar saldo",
        "boton": "Confirmar pago simulado" if pago else "Confirmar recarga",
        "sin_tarjetas": not form.fields["tarjeta"].queryset.exists(), "pago": pago,
    })
