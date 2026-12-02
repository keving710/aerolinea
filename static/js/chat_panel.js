/* Botón flotante: abre el asistente en un panel sin salir de la página. Sin JavaScript es un enlace normal. */
(function () {
  "use strict";
  var abrir = document.getElementById("chat-abrir");
  var panel = document.getElementById("chat-panel");
  var cerrar = document.getElementById("chat-cerrar");
  if (!abrir || !panel || window.location.pathname.indexOf("/asistente/") === 0) { return; }
  var marco = panel.querySelector("iframe");

  function mostrar(visible) {
    panel.hidden = !visible;
    abrir.setAttribute("aria-expanded", visible ? "true" : "false");
    if (visible) {
      if (!marco.getAttribute("src")) { marco.setAttribute("src", marco.getAttribute("data-src")); }
      marco.focus();
    } else {
      abrir.focus();
    }
  }
  abrir.addEventListener("click", function (e) { e.preventDefault(); mostrar(panel.hidden); });
  cerrar.addEventListener("click", function () { mostrar(false); });
  window.addEventListener("message", function (e) {
    if (e.origin === window.location.origin && e.data && e.data.chatPanel === "cerrar" && !panel.hidden) { mostrar(false); }
  });
  document.addEventListener("keydown", function (e) { if (e.key === "Escape" && !panel.hidden) { mostrar(false); } });
})();
