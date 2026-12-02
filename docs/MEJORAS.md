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

## Pendiente (no es código)
- Revisión manual en celular y con lector de pantalla del mapa de sillas y del panel del chat.
- Confirmar con el profesor el cierre del check-in (60 minutos) y los textos de preguntas frecuentes.
