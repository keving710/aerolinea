# Iteración 4 — Noticias, mensajería, check-in, recomendaciones y chatbot (HU 8, 20–23, 40–55)

Con esta iteración quedan cubiertas las 55 historias de usuario.

## Cómo probar

```powershell
$env:DEBUG = "1"
python manage.py migrate
python manage.py cargar_clientes_demo      # usuarios y datos de prueba (clave Demo2026!)
python manage.py runserver
python manage.py test
```

`cliente_demo` ya tiene: suscripción a noticias, una promoción publicada, 2 tiquetes con el check-in abierto
(vuelo Pereira → Cali que sale en ~20 h), una búsqueda reciente a Miami y compras previas.

## Mapa de historias

| HU | Qué hace | Dónde |
|----|----------|-------|
| 8 | Suscribirse/desuscribirse a noticias desde el perfil | `usuarios/perfil` · `noticias:suscripcion` |
| 20 | Al crear un vuelo se publica una noticia (fecha, hora, origen, destino) | `noticias/signals.py` |
| 21 | Al aplicar una promoción se publica sola | `vuelos/iteracion3_views.py` → `noticias.publicar_promocion` |
| 22 | Promociones solo para suscritos | `noticias.servicios.puede_ver_promociones` |
| 23 | Mensajes cliente ↔ administradores, con las conversaciones derivadas del chatbot | `/noticias/mensajes/` |
| 40 | Elegibilidad y ventana de check-in con el motivo si no se puede | `reservas/checkin.py::motivo_no_permitido` |
| 41 | Check-in rápido por código de reserva o documento, más el apellido de un viajero | `/reservas/checkin/` |
| 42 | Mis tiquetes, check-in individual o grupal; primer viajero autocompletado con el perfil | `/reservas/checkin/` · `reservas/views.py` |
| 43 | Mapa gráfico de sillas (disponible / tuya / de tu reserva / ocupada / otra clase) | `/reservas/checkin/silla/<id>/` |
| 44 | Cambio de silla: misma clase, **un solo cambio**, bloqueado tras el check-in | `checkin.cambiar_silla` |
| 45 | Pasabordo PDF por correo y descargable; estado pendiente/completado en el historial | `reservas/pasabordo.py` |
| 46–47 | Recomendaciones desde compras y búsquedas recientes | `recomendaciones/servicios.py` |
| 48 | Listado en el panel del cliente, aparte de la búsqueda; nada para visitantes | inicio y `/recomendaciones/` |
| 49 | Chat con historial de sesión (visitante y cliente) | `/asistente/` |
| 50 | Consulta de vuelos con **la misma búsqueda** del sitio (`vuelos.catalogo.buscar`) | `chatbot/motor.py` |
| 51 | Guía de compra y reserva con enlaces | `chatbot/motor.py::_guia` |
| 52 | Estado de compras/reservas (solo autenticados; al visitante se le pide iniciar sesión) | `chatbot/motor.py::_estado` |
| 53 | Preguntas frecuentes predefinidas | `chatbot/faq.py` |
| 54 | Derivar la conversación a un administrador (solo clientes) | `chatbot/motor.py::_derivar` |
| 55 | Mensaje claro fuera de alcance sin bloquear la conversación | `chatbot/motor.py::_fuera_de_alcance` |

## Decisiones y supuestos

- **Cierre del check-in: 60 minutos antes del despegue.** El PDF deja «X minutos» sin definir; es la constante
  `CIERRE_MINUTOS` en `reservas/checkin.py` (apertura: `APERTURA_HORAS = 48`). Conviene confirmarlo con el profesor.
- **Chatbot basado en reglas**, sin servicio externo de IA: reconoce intenciones por palabras clave, ciudades
  (con alias como «Cartagena») y fechas (`2026-12-20` o `20/12/2026`). Es predecible y se puede sustentar.
- **Textos de las preguntas frecuentes** (`chatbot/faq.py`): son editables. En equipaje el sistema no define
  políticas, así que la respuesta es general y remite a un administrador.
- **Check-in rápido**: cualquier cliente autenticado que conozca un código de reserva o un
  documento Y el apellido de un viajero puede hacer el check-in de esos tiquetes (ver docs/MEJORAS.md); el PDF solo lo descarga el dueño de la compra.
- Los correos se imprimen en consola salvo que se configure `EMAIL_HOST`. El PDF usa `reportlab`.
- Recomendaciones: puntaje por coincidencia con compras (destino 3, origen 2, tipo 1) y búsquedas recientes
  (destino 2, origen 1); no se recomiendan vuelos en los que el cliente ya tiene tiquetes.

## Límites conocidos

- SQLite no demuestra concurrencia real; en producción se recomienda PostgreSQL (los bloqueos `select_for_update` ya están).
- El chatbot no entiende frases arbitrarias: lo que no reconoce recibe el mensaje de «fuera de alcance».
