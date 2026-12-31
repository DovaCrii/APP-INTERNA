/* Mejoras de las pantallas de SOFOS Viewer. Sin JavaScript todo se envía igual: esto solo filtra, cuenta y cierra. */
(function () {
  "use strict";
  var todos = function (sel, raiz) {
    return Array.prototype.slice.call((raiz || document).querySelectorAll(sel));
  };

  var menu = document.querySelector("details.cuenta");
  if (menu) {
    document.addEventListener("click", function (e) {
      if (!menu.contains(e.target)) menu.open = false;
    });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && menu.open) {
        menu.open = false;
        menu.querySelector("summary").focus();
      }
    });
  }

  // «Más» de cada archivo: Escape o un clic fuera lo cierran (delegado: las zonas se reemplazan al refrescar)
  document.addEventListener("click", function (e) {
    todos("details.mas[open]").forEach(function (m) {
      if (!m.contains(e.target)) m.open = false;
    });
  });
  document.addEventListener("keydown", function (e) {
    if (e.key !== "Escape") return;
    todos("details.mas[open]").forEach(function (m) {
      m.open = false;
      m.querySelector("summary").focus();
    });
  });

  // «Ver juntos (n)»: cuenta lo marcado y no deja pasar el máximo (el servidor lo vuelve a comprobar). Delegado y
  // con observador: la lista se reemplaza al refrescar las cargas
  var telefono = window.matchMedia("(max-width: 40rem)");
  function contarJuntos() {
    var f = document.getElementById("juntos");
    if (!f) return;
    var casillas = todos('input[form="juntos"]');
    var marcadas = casillas.filter(function (c) {
      return c.checked;
    });
    var modelos = marcadas.filter(function (c) {
      return c.hasAttribute("data-modelo");
    }).length;
    var maximo = Number(telefono.matches ? f.dataset.maximoTelefono : f.dataset.maximo);
    var lleno = marcadas.length >= maximo;
    casillas.forEach(function (c) {
      c.disabled = !c.checked && (lleno || (c.hasAttribute("data-modelo") && modelos >= Number(f.dataset.modelos)));
    });
    var boton = f.querySelector("[data-juntos]");
    var texto = "Ver juntos (" + marcadas.length + ")";
    if (boton.textContent !== texto) boton.textContent = texto;
    // al girar el equipo puede quedar más marcado de lo que cabe
    boton.disabled = marcadas.length < 2 || marcadas.length > maximo;
    var nota = lleno
      ? "Máximo " + maximo + " archivos" + (telefono.matches ? " en teléfono." : ".")
      : casillas.some(function (c) {
            return c.disabled;
          })
        ? "Máximo " + f.dataset.modelos + " modelos."
        : marcadas.length < 2
          ? "Marque dos o más archivos."
          : "";
    var donde = f.querySelector("[data-juntos-nota]");
    if (donde.textContent !== nota) donde.textContent = nota;
  }
  document.addEventListener("change", function (e) {
    if (e.target.getAttribute && e.target.getAttribute("form") === "juntos") contarJuntos();
  });
  telefono.addEventListener("change", contarJuntos);
  var listaProyecto = document.querySelector(".proy-lista");
  if (listaProyecto) {
    contarJuntos();
    window.addEventListener("pageshow", contarJuntos); // al volver atrás el navegador repone las marcas
    new MutationObserver(contarJuntos).observe(listaProyecto, { childList: true, subtree: true });
  }

  todos("select[data-navega]").forEach(function (s) {
    todos("[data-sin-js]", s.form).forEach(function (b) {
      b.hidden = true;
    });
    s.addEventListener("change", function () {
      s.form.submit();
    });
  });

  var buscar = document.querySelector("[data-buscar]");
  if (buscar) {
    buscar.hidden = false;
    buscar.querySelector("input").addEventListener("input", function (e) {
      var texto = e.target.value.trim().toLowerCase();
      var visibles = 0;
      todos("li[data-persona]").forEach(function (li) {
        li.hidden = li.getAttribute("data-persona").toLowerCase().indexOf(texto) < 0;
        if (!li.hidden) visibles += 1;
      });
      todos("[data-sin-coincidencias]").forEach(function (li) {
        li.hidden = visibles > 0;
      });
    });
  }

  var seleccion = document.querySelector("form[data-seleccion]");
  if (seleccion) {
    seleccion.addEventListener("change", function (e) {
      if (e.target.type !== "checkbox") return;
      e.target.closest("li").classList.toggle("elegida", e.target.checked);
      var n = todos("input[type=checkbox]:checked", seleccion).length;
      var personas = n === 1 ? "1 persona" : n + " personas";
      var verbo = seleccion.getAttribute("data-verbo");
      seleccion.querySelector("[data-emitir]").textContent = n ? verbo + " " + personas : verbo.split(" ")[0];
      var panel = document.getElementById("al-emitir");
      if (panel) {
        var version = panel.getAttribute("data-version");
        panel.querySelector("[data-veran]").textContent = n
          ? personas + (n === 1 ? " verá" : " verán") + " la versión " + version + "."
          : "Aún no elige quién la verá.";
      }
    });
  }

  todos("[data-cuenta]").forEach(function (s) {
    var campo = document.getElementById(s.getAttribute("data-cuenta"));
    campo.addEventListener("input", function () {
      s.textContent = campo.value.length;
    });
  });

  // al corregir la respuesta se retira el aviso del envío anterior; el servidor vuelve a validar al enviar
  var limpiar = function (campo, error, descripcion) {
    var aviso = document.getElementById(error);
    if (!aviso || aviso.hidden) return;
    aviso.hidden = true;
    todos(campo).forEach(function (c) {
      c.removeAttribute("aria-invalid");
      if (descripcion) c.setAttribute("aria-describedby", descripcion);
      else c.removeAttribute("aria-describedby");
      if (c.closest(".campo")) c.closest(".campo").classList.remove("mal");
    });
  };
  todos("input[name=resultado]").forEach(function (r) {
    r.addEventListener("change", function () {
      limpiar("input[name=resultado]", "resp-error", "");
    });
  });
  todos("textarea#texto[name=texto]").forEach(function (t) {
    t.addEventListener("input", function () {
      limpiar("textarea#texto", "texto-error", "texto-nota");
    });
  });

  var accesos = document.querySelector("form[data-accesos]");
  if (accesos) {
    var contar = function () {
      var n = 0;
      todos("li[data-actual]", accesos).forEach(function (li) {
        var elegido = li.querySelector("input:checked");
        var cambiado = !!elegido && elegido.value !== li.getAttribute("data-actual");
        li.querySelector("[data-cambiado]").hidden = !cambiado;
        var pierde = cambiado && (elegido.value === "SIN" || li.getAttribute("data-actual") === "REVISOR");
        li.querySelector("[data-pierde]").hidden = !pierde;
        if (cambiado) n += 1;
      });
      accesos.querySelector("[data-pendientes]").textContent = n
        ? n + (n === 1 ? " cambio" : " cambios") + " sin guardar"
        : "Sin cambios";
      accesos.querySelector("[data-guardar]").disabled = !n;
      accesos.querySelector("[data-descartar]").setAttribute("aria-disabled", String(!n));
    };
    accesos.addEventListener("change", contar);
    contar();
  }
})();
