/* Asistente virtual: envía los mensajes sin recargar la página.
   Sin JavaScript el formulario sigue funcionando con recarga normal. */
(function () {
  "use strict";
  var historial = document.getElementById("chat-historial");
  var formulario = document.getElementById("chat-form");
  if (!historial || !formulario || !window.fetch) { return; }
  var campo = document.getElementById("texto");
  var boton = formulario.querySelector("button[type=submit]");
  var token = formulario.querySelector("input[name=csrfmiddlewaretoken]").value;
  var url = formulario.getAttribute("action") || window.location.pathname + window.location.search;

  function burbuja(texto, propia) {
    var fila = document.createElement("div");
    fila.className = "chat-fila" + (propia ? " chat-yo" : "");
    var cuerpo = document.createElement("div");
    cuerpo.className = "chat-burbuja";
    var lectura = document.createElement("span");
    lectura.className = "visually-hidden";
    lectura.textContent = propia ? "Tú: " : "Asistente: ";
    var parrafo = document.createElement("div");
    parrafo.style.whiteSpace = "pre-line";
    parrafo.textContent = texto;          // textContent: nunca interpreta HTML
    cuerpo.appendChild(lectura);
    cuerpo.appendChild(parrafo);
    fila.appendChild(cuerpo);
    historial.appendChild(fila);
    return cuerpo;
  }

  function quitarSugerencias() {
    historial.querySelectorAll(".chat-sugerencias").forEach(function (n) { n.remove(); });
  }

  function agregarRespuesta(datos) {
    var cuerpo = burbuja(datos.texto, false);
    if (datos.enlaces && datos.enlaces.length) {
      var enlaces = document.createElement("div");
      enlaces.className = "mt-2 d-flex flex-wrap gap-2";
      datos.enlaces.forEach(function (e) {
        var a = document.createElement("a");
        a.className = "btn btn-sm btn-outline-primary";
        a.href = e.url;
        a.textContent = e.texto;
        if (window.self !== window.top) { a.target = "_top"; }   // dentro del panel, abrir en la página completa
        enlaces.appendChild(a);
      });
      cuerpo.appendChild(enlaces);
    }
    if (datos.sugerencias && datos.sugerencias.length) {
      var caja = document.createElement("div");
      caja.className = "chat-sugerencias mt-2 d-flex flex-wrap gap-2";
      caja.setAttribute("role", "group");
      caja.setAttribute("aria-label", "Respuestas sugeridas");
      datos.sugerencias.forEach(function (s) {
        var b = document.createElement("button");
        b.type = "button";
        b.className = "btn btn-sm btn-outline-secondary rounded-pill";
        b.textContent = s;
        b.addEventListener("click", function () { enviar(s); });
        caja.appendChild(b);
      });
      cuerpo.appendChild(caja);
    }
  }

  function enviar(texto) {
    texto = (texto || "").trim();
    if (!texto) { return; }
    quitarSugerencias();
    burbuja(texto, true);
    var escribiendo = burbuja("Escribiendo…", false);
    escribiendo.classList.add("text-muted");
    historial.scrollTop = historial.scrollHeight;
    boton.disabled = true;
    var cuerpo = new URLSearchParams({ texto: texto });
    fetch(url, {
      method: "POST", credentials: "same-origin",
      headers: { "X-CSRFToken": token, "X-Requested-With": "XMLHttpRequest" }, body: cuerpo
    }).then(function (r) {
      if (!r.ok) { throw new Error("http " + r.status); }
      return r.json();
    }).then(function (datos) {
      escribiendo.parentNode.remove();
      agregarRespuesta(datos);
    }).catch(function () {
      escribiendo.parentNode.remove();
      burbuja("No pude enviar tu mensaje. Revisa tu conexión e inténtalo de nuevo.", false);
    }).finally(function () {
      boton.disabled = false;
      campo.focus();
      historial.scrollTop = historial.scrollHeight;
    });
  }

  formulario.addEventListener("submit", function (e) {
    e.preventDefault();
    enviar(campo.value);
    campo.value = "";
  });
  // Los botones sugeridos que vienen del servidor (carga normal de la página) también funcionan sin recargar.
  historial.querySelectorAll("form[aria-label='Respuestas sugeridas'] button").forEach(function (b) {
    b.addEventListener("click", function (e) { e.preventDefault(); enviar(b.value); });
  });
  historial.scrollTop = historial.scrollHeight;
  // Dentro del panel el teclado no llega a la página: se le avisa para que cierre con Escape.
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && window.self !== window.top) {
      window.parent.postMessage({ chatPanel: "cerrar" }, window.location.origin);
    }
  });
})();
