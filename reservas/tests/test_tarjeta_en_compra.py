from django.urls import reverse

from finanzas.models import Tarjeta

from .base import BaseReservas, datos_post, viajero


class TarjetaDesdeLaCompraTests(BaseReservas):
    """Añadir tarjeta directamente desde el carrito / la reserva y volver."""

    def datos(self, **extra):
        return {"numero": "4111 1111 1111 1111", "vencimiento": "08/39", "cvv": "123",
                "tipo": "credito", "saldo": "500000", **extra}

    def llenar_carrito(self, usuario):
        self.client.force_login(usuario)
        return self.client.post(reverse("reservas:iniciar", args=[self.vuelo.codigo, "comprar"]),
                                datos_post([viajero()]), follow=True)

    def test_sin_tarjeta_el_carrito_ofrece_anadir_y_vuelve(self):
        self.llenar_carrito(self.otro)
        r = self.client.get(reverse("reservas:carrito"))
        enlace = f"{reverse('finanzas:nueva_tarjeta')}?next={reverse('reservas:carrito')}"
        self.assertContains(r, "Añadir tarjeta")
        self.assertContains(r, enlace)
        r = self.client.post(enlace, self.datos(next=reverse("reservas:carrito")))
        self.assertRedirects(r, reverse("reservas:carrito"), fetch_redirect_response=False)
        self.assertTrue(Tarjeta.objects.filter(cliente=self.otro).exists())

    def test_con_tarjeta_hay_enlace_para_anadir_otra(self):
        self.llenar_carrito(self.cliente)
        self.assertContains(self.client.get(reverse("reservas:carrito")), "Añadir otra tarjeta")

    def test_formulario_conserva_next_y_enlace_de_regreso(self):
        self.client.force_login(self.cliente)
        r = self.client.get(f"{reverse('finanzas:nueva_tarjeta')}?next=/reservas/carrito/")
        self.assertContains(r, 'name="next" value="/reservas/carrito/"')
        self.assertContains(r, "Volver a mi compra")

    def test_next_externo_se_ignora(self):
        self.client.force_login(self.otro)
        numeros = ("4111 1111 1111 1111", "5555 5555 5555 4444")
        for malo, numero in zip(("https://malo.example/x", "//malo.example/x"), numeros):
            r = self.client.post(reverse("finanzas:nueva_tarjeta"), self.datos(next=malo, numero=numero))
            self.assertRedirects(r, reverse("finanzas:panel"), fetch_redirect_response=False)

    def test_mensaje_al_agregar_sin_tarjeta(self):
        r = self.llenar_carrito(self.otro)
        self.assertContains(r, "primero añade una tarjeta")
        self.assertNotContains(r, "elige tu tarjeta para pagar")
