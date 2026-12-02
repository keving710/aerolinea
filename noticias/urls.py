from django.urls import path

from . import views

app_name = "noticias"
urlpatterns = [
    path("", views.inicio, name="inicio"),
    path("suscripcion/", views.suscripcion, name="suscripcion"),
    path("mensajes/", views.mensajes, name="mensajes"),
    path("mensajes/nuevo/", views.mensaje_nuevo, name="mensaje_nuevo"),
    path("mensajes/<int:pk>/", views.conversacion, name="conversacion"),
]
