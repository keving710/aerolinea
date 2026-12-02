# Enviar correos de verdad

Sin configuración, los correos se imprimen en la consola. Para que lleguen a una bandeja real:

1. **Cuenta de envío.** Crea (o usa) una cuenta de Gmail para el proyecto, activa la verificación en dos pasos y genera una
   *contraseña de aplicación* (Cuenta de Google → Seguridad → Contraseñas de aplicaciones). La contraseña normal no sirve.
2. **Archivo `.env`** en la raíz del proyecto (junto a `manage.py`). Ya está en `.gitignore`: no se sube a GitHub.

   ```
   DEBUG=1
   EMAIL_HOST=smtp.gmail.com
   EMAIL_PORT=587
   EMAIL_USE_TLS=1
   EMAIL_HOST_USER=tucuenta@gmail.com
   EMAIL_HOST_PASSWORD=contraseña-de-aplicación-sin-espacios
   DEFAULT_FROM_EMAIL=Tiquetes aéreos <tucuenta@gmail.com>
   ```
3. **Prueba:** `python manage.py probar_correo tucorreo@ejemplo.com`. Si falla, muestra el error exacto del servidor.
4. Usa correos reales en los viajeros y usuarios que quieras probar (los de `cargar_clientes_demo` son inventados).

## En Vercel
El archivo `.env` **no se despliega** (está en `.gitignore`): en Vercel las variables se definen en *Project → Settings →
Environment Variables* (`EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_TLS`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`,
`DEFAULT_FROM_EMAIL`) y luego se hace un nuevo despliegue (*Redeploy*), porque las variables solo se leen al arrancar.
Márcalas como *Sensitive* para que no se vean después. Para probar, usa un viajero con tu correo en el sitio ya desplegado.

- El plan gratuito permite funciones de hasta 5 minutos, de sobra para enviar un correo con PDF; `EMAIL_TIMEOUT` (10 s)
  evita que un servidor de correo caído deje la página esperando.
- Si Gmail rechaza el inicio de sesión desde los servidores de Vercel (puede pasar con IP desconocidas), usa **Brevo**
  (gratis, 300 correos/día): crea cuenta, verifica una dirección remitente y copia sus datos SMTP
  (`EMAIL_HOST=smtp-relay.brevo.com`, usuario y clave SMTP que te da el panel). No necesita dominio propio.
- Otros proveedores (SendGrid, Mailgun) funcionan igual: solo cambian el servidor, el usuario y la clave.

Correos que envía el sistema: confirmación de compra o reserva, cambios y cancelaciones, pasabordo en PDF al completar el
check-in y respuesta de un administrador a un mensaje. Si el envío falla, se registra el error y la operación continúa.
