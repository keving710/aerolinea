# Mejoras posteriores a la iteración 4

Rama `mejoras` (parte de `iteracion-4`). No cambia el alcance de las 55 HU; refina cuatro puntos.

## 1. Mensajería con estado y aviso (HU 23)
- Cada conversación está **pendiente** (el último mensaje es del cliente) o **respondida** (lo es de un administrador).
  Los administradores filtran la bandeja por «Pendientes de respuesta» / «Respondidas» y ven cuántas hay pendientes.
- El cliente ve **qué administrador respondió** (nombre y rol) y recibe un **correo** cuando le responden
  (por consola salvo que se configure `EMAIL_HOST`). Un fallo de correo no impide guardar la respuesta.
- Sigue sin haber asignación: cualquier administrador o el root puede responder.

## 2. Check-in rápido con apellido (HU 41)
- La búsqueda rápida exige, además del código de reserva o el documento, el **apellido de un viajero**
  (sin importar tildes ni mayúsculas). Con el código basta el apellido de cualquiera de los viajeros y se
  traen todos los de la reserva (check-in grupal); con el documento debe ser el apellido de ese viajero.
- El apellido también se exige para completar el check-in y para ver o cambiar la silla de un tiquete ajeno.

## 3. Chatbot que entiende mejor (HU 50–55)
- **Ortografía**: corrige errores como «vuleos a Medelin» o «chekin» (solo palabras de 5+ letras muy parecidas
  a una que el asistente conoce).
- **Sinónimos**: boleto/pasaje/ticket → tiquete, puesto → silla, anular → cancelar, viaje → vuelo, tarifa → precio…
- **Botones de respuesta rápida** en cada respuesta (Buscar vuelos, Estado de mis compras, ¿Cómo reservo?,
  Preguntas frecuentes, Hablar con un administrador) y un menú de preguntas frecuentes. Además hay un saludo/ayuda.

## 4. Chat sin recargar la página
- Los mensajes se envían con JavaScript (`static/js/chat.js`) y la respuesta aparece sin recargar, con
  «Escribiendo…». Sin JavaScript el formulario sigue funcionando con recarga normal.
- El botón flotante abre el asistente en un **panel** (`static/js/chat_panel.js`) sin salir de la página;
  se cierra con la X o con Escape. Solo ese panel puede incrustarse (`X-Frame-Options: SAMEORIGIN`); el resto
  del sitio sigue protegido contra incrustación.
- La barra superior colapsa por debajo de 1400 px para que los enlaces nuevos no se amontonen.

## 5. Logo del chatbot
- El logo del asistente (`static/img/chatbot-logo.png`) está en el botón flotante, en el encabezado del panel y en la página del chat.

## 6. Portadas de vuelo con foto real
- La portada de cada ruta es ahora una **foto real de avión** con «ORIGEN → DESTINO» y el tipo de vuelo encima
  (`vuelos/portada_foto.py`), con una franja oscura abajo para que el texto se lea. Cada ruta usa siempre la misma foto.
- Las fotos están en `vuelos/portadas_base/`. **Para agregar más basta soltarlas ahí** (.jpg, .png o .webp); si la
  foto tiene el avión en otra posición se puede ajustar el recorte en `FOCO_VERTICAL`. Convienen fotos horizontales
  de al menos 1200 px de ancho (las actuales son de 500 px y se ven un poco suaves).
- Se generan dos formatos con la proporción exacta con que se muestran (tarjeta 2:1 y banner alargado en la página del
  vuelo), así que el navegador ya no recorta el texto.
- Si la carpeta queda vacía o una foto falla, se usa la ilustración SVG anterior. La imagen que suba el administrador
  para un vuelo sigue teniendo prioridad.
- Fuente: Fira Sans (licencia OFL, incluida en `vuelos/fuentes/`).

## Pendiente (no es código)
- Revisión manual en celular y con lector de pantalla del mapa de sillas y del panel del chat.
- Confirmar con el profesor el cierre del check-in (60 minutos) y los textos de preguntas frecuentes.

## 7. Vuelos para todas las rutas y «Ver más» en el inicio
- `python manage.py cargar_todas_las_rutas` crea un vuelo para **cada ruta posible**: 992 nacionales (32 ciudades, ambos sentidos)
  y 50 internacionales (25 idas con su regreso), repartidos en los próximos 60 días. Es repetible (solo crea lo que falta);
  `--por-ruta 2` deja 2 vuelos por ruta y `--dias 90` amplía la ventana. Las duraciones y los precios de las rutas sin dato
  se estiman por la distancia aproximada entre ciudades (datos simulados).
- El inicio muestra como máximo **6 vuelos** y, si hay más, un botón **Ver más vuelos** que lleva a la búsqueda (paginada).

## 8. ¿Olvidaste tu contraseña?
- Enlace en el inicio de sesión → `/recuperar/`: se escribe el correo de la cuenta y llega un enlace para crear una contraseña
  nueva (vale **1 hora** y **un solo uso**; la contraseña nueva cumple las mismas reglas de seguridad del registro).
- Aplica a **clientes y administradores**; la cuenta **root** se gestiona en «Credenciales». No revela si un correo existe
  (siempre responde igual) y un fallo del servidor de correo no produce error.
- Usa el mismo envío de correo configurado en `docs/CORREO.md` (en Vercel, las variables de Brevo).

## 9. Búsqueda: aviso y alternativas cuando no hay vuelos en esa fecha
- Si la fecha (u hora) buscada no tiene vuelos pero la misma ruta y demás filtros sí tienen en otras fechas, aparece un aviso
  destacado («En la fecha que buscaste no coincide ningún vuelo, pero tenemos disponibles en otras fechas que te pueden
  interesar») y debajo hasta 6 vuelos, los más cercanos a la fecha buscada. Si no hay nada que ofrecer, se mantiene el mensaje de siempre.
- «Búsqueda avanzada» ya no se abre sola al pulsar Buscar: solo se abre si se usó un filtro avanzado (el orden por defecto no cuenta).

## 10. Añadir tarjeta directamente al comprar

Un cliente recién registrado que llegaba al carrito solo veía «Pagar» sin una salida clara.

- Sin tarjeta vigente, el carrito y el detalle de la reserva muestran un aviso y un botón grande **Añadir tarjeta**.
- Con tarjetas, junto al selector aparece **Añadir otra tarjeta**.
- El formulario recibe `?next=` y, al guardar, vuelve al carrito/reserva (solo se aceptan direcciones del propio sitio; las externas se ignoran).
- El mensaje al agregar al carrito ya no dice «elige tu tarjeta» si el usuario no tiene ninguna.

## 11. Primera clase más cara

La primera clase valía lo mismo que la económica. Ahora vale **1,5 veces** el valor vigente del vuelo (`reglas.FACTOR_PRIMERA_CLASE`), y la económica conserva el valor vigente.

- `Vuelo.valor_clase(clase)` calcula el valor; con promoción, el 1,5 se aplica sobre el valor ya rebajado.
- El valor de cada tiquete (`Tiquete.valor`) se guarda al comprar o reservar, así que reintegros y reubicaciones usan lo que de verdad se pagó.
- El formulario de viajeros muestra los dos valores y el carrito suma cada viajero según su clase.
- Solo aplica a compras y reservas nuevas; las ya existentes conservan su valor.

## 12. Administradores creados solo con el correo (corrección del profesor)

- El root escribe únicamente el **correo** del nuevo administrador. El sistema genera el usuario (parte local del correo, con número si ya existe) y una **contraseña temporal** de 12 caracteres, y se las envía por correo.
- Si el correo no se puede enviar, la cuenta **no se crea** (no habría forma de entregar la clave).
- En el primer ingreso, un *middleware* (`usuarios.middleware`) solo deja ir a `/cambiar-clave/` o cerrar sesión hasta que el administrador elija su usuario y una contraseña nueva, distinta de la temporal. Después completa su perfil como antes.
- La lista de administradores muestra «Aún no ha ingresado» mientras la clave temporal siga vigente.
- Nuevo campo `Usuario.debe_cambiar_clave` (migración `0007`). Recuperar la contraseña por correo también lo apaga.
- En Vercel/Neon hay que correr `python manage.py migrate` después del merge.

## 13. Bloqueo temporal tras varios intentos de ingreso fallidos

Protección básica contra fuerza bruta en `/ingresar/` (hallazgo de la revisión de seguridad).

- Tras **5 intentos fallidos seguidos** con el mismo usuario, el ingreso queda bloqueado **10 minutos**, aunque la contraseña correcta se escriba después.
- El contador se reinicia a 0 en cuanto el usuario ingresa correctamente (o al vencerse el bloqueo).
- El mensaje de error no revela si el usuario existe: si el usuario no existe, nunca se bloquea ni se avisa de bloqueo, solo «Usuario o contraseña incorrectos».
- Nuevos campos `Usuario.intentos_fallidos` y `Usuario.bloqueado_hasta` (migración `0008`). Hay que correr `migrate` contra Neon tras este cambio.
- **Limitación conocida:** como el bloqueo es por usuario (no por IP), alguien podría bloquear a otra persona a propósito fallando 5 veces con su usuario. Es la misma limitación que tiene cualquier bloqueo simple por cuenta; mitigarla del todo requeriría CAPTCHA o límite por IP, fuera del alcance de esta corrección.
