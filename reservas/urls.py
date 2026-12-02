from django.urls import path

from . import checkin_views, views

app_name = "reservas"
urlpatterns = [
    path("", views.historial, name="historial"),
    path("carrito/", views.ver_carrito, name="carrito"),
    path("carrito/quitar/<int:indice>/", views.quitar_del_carrito, name="quitar"),
    path("checkin/", checkin_views.panel, name="checkin"),
    path("checkin/completar/", checkin_views.completar, name="checkin_completar"),
    path("checkin/silla/<int:pk>/", checkin_views.silla, name="checkin_silla"),
    path("checkin/pasabordo/<int:pk>/", checkin_views.pasabordo, name="pasabordo"),
    path("vuelo/<str:codigo>/<str:accion>/", views.iniciar, name="iniciar"),
    path("<str:codigo>/", views.detalle, name="detalle"),
    path("<str:codigo>/cancelar/", views.cancelar, name="cancelar"),
    path("<str:codigo>/pagar/", views.pagar, name="pagar"),
]
