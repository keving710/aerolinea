// Formularios de vuelo: calcula en vivo la duración y la llegada con las reglas del servidor
// (la duración de las rutas internacionales es siempre la estimada; no se escribe).
(function () {
  const form = document.querySelector("form[data-calculo-url]");
  if (!form) return;
  const tipo = form.dataset.tipo;
  const url = form.dataset.calculoUrl;
  const campo = (nombre) => document.getElementById("id_" + nombre);
  const sufijos = ["", "_r"].filter((s) => campo("fecha" + s));
  const temporizadores = {};

  function ruta(sufijo) {
    const origen = campo("origen") ? campo("origen").value : form.dataset.origen;
    const destino = campo("destino") ? campo("destino").value : form.dataset.destino;
    return sufijo === "_r" ? [destino, origen] : [origen, destino];
  }

  function mostrar(sufijo, duracion, llegada, error) {
    const caja = document.querySelector('[data-calculo="' + sufijo + '"]');
    if (!caja) return;
    caja.querySelector('[data-salida="duracion"]').textContent = duracion;
    caja.querySelector('[data-salida="llegada"]').textContent = llegada;
    caja.querySelector('[data-salida="error"]').textContent = error || "";
  }

  function calcular(sufijo) {
    clearTimeout(temporizadores[sufijo]);
    temporizadores[sufijo] = setTimeout(async function () {
      const fecha = campo("fecha" + sufijo), salida = campo("hora_salida" + sufijo);
      if (!fecha.value || !salida || !salida.value) return mostrar(sufijo, "—", "—", "");
      const p = new URLSearchParams({ tipo: tipo, fecha: fecha.value, hora_salida: salida.value });
      if (tipo === "nacional") {
        if (!campo("hora_llegada").value) return mostrar(sufijo, "—", "—", "");
        p.set("hora_llegada", campo("hora_llegada").value);
      } else {
        const [origen, destino] = ruta(sufijo);
        if (!origen || !destino) return mostrar(sufijo, "—", "—", "Elige el origen y el destino.");
        p.set("origen", origen);
        p.set("destino", destino);
      }
      try {
        const r = await fetch(url + "?" + p.toString(), { headers: { Accept: "application/json" } });
        const j = await r.json();
        if (r.ok) mostrar(sufijo, j.duracion, j.llegada, "");
        else mostrar(sufijo, "—", "—", j.error || "No se pudo calcular.");
      } catch (e) {
        mostrar(sufijo, "—", "—", "No se pudo calcular.");
      }
    }, 250);
  }

  sufijos.forEach(function (sufijo) {
    ["fecha", "hora_salida", "hora_llegada"].forEach(function (nombre) {
      const el = campo(nombre + sufijo);
      if (!el) return;
      el.addEventListener("input", function () { calcular(sufijo); });
    });
    calcular(sufijo);
  });

  ["origen", "destino"].forEach(function (nombre) {
    const el = campo(nombre);
    if (el) el.addEventListener("change", function () { sufijos.forEach(calcular); });
  });

  // La caja del regreso solo se muestra si se programa el regreso.
  const conRegreso = campo("con_regreso");
  if (conRegreso) {
    const alternar = function () {
      const caja = document.querySelector('[data-calculo="_r"]');
      if (caja) caja.classList.toggle("d-none", !conRegreso.checked);
    };
    conRegreso.addEventListener("change", alternar);
    alternar();
  }
})();
