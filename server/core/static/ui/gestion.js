/*
  Mejoras opcionales de las pantallas de gestión (ADR 0035). Sin JavaScript todo se lee y se filtra igual:
  esto solo agrega tema, densidad y «Copiar». Mismas claves de localStorage que el visor (web-viewer/src/ui/tema.ts y densidad.ts).
*/
(function () {
  "use strict";
  var CLAVE_TEMA = "jej.tema";
  var CLAVE_DENSIDAD = "jej.densidad";
  var TEMAS = ["auto", "claro", "oscuro"];
  var raiz = document.documentElement;

  function leer(clave) {
    try {
      return window.localStorage.getItem(clave);
    } catch (e) {
      return null;
    }
  }
  function guardar(clave, valor) {
    try {
      window.localStorage.setItem(clave, valor);
    } catch (e) {
      /* sin almacenamiento: vale solo para esta sesión */
    }
  }
  function tema(v) {
    return TEMAS.indexOf(v) >= 0 ? v : "auto";
  }
  function aplicarTema(t) {
    if (t === "auto") delete raiz.dataset.tema;
    else raiz.dataset.tema = t;
  }
  function aplicarDensidad(d) {
    if (d === "comoda") raiz.dataset.densidad = "comoda";
    else delete raiz.dataset.densidad;
  }

  // se aplica antes de pintar para evitar el parpadeo
  var temaActual = tema(leer(CLAVE_TEMA));
  var densidadActual = leer(CLAVE_DENSIDAD) === "comoda" ? "comoda" : "compacta";
  aplicarTema(temaActual);
  aplicarDensidad(densidadActual);

  function etiquetaTema(t) {
    return "Tema: " + (t === "auto" ? "automático" : t);
  }
  function etiquetaDensidad(d) {
    return "Densidad: " + (d === "comoda" ? "cómoda" : "compacta");
  }

  function iniciar() {
    var bTema = document.getElementById("boton-tema");
    if (bTema) {
      bTema.hidden = false;
      bTema.textContent = etiquetaTema(temaActual);
      bTema.addEventListener("click", function () {
        temaActual = TEMAS[(TEMAS.indexOf(temaActual) + 1) % TEMAS.length];
        guardar(CLAVE_TEMA, temaActual);
        aplicarTema(temaActual);
        bTema.textContent = etiquetaTema(temaActual);
      });
    }
    var bDens = document.getElementById("boton-densidad");
    if (bDens) {
      bDens.hidden = false;
      bDens.textContent = etiquetaDensidad(densidadActual);
      bDens.addEventListener("click", function () {
        densidadActual = densidadActual === "comoda" ? "compacta" : "comoda";
        guardar(CLAVE_DENSIDAD, densidadActual);
        aplicarDensidad(densidadActual);
        bDens.textContent = etiquetaDensidad(densidadActual);
      });
    }

    // «Copiar»: el texto exacto está en data-copia (formato técnico: punto decimal, sin miles)
    var estado = document.getElementById("estado-copia");
    var botones = document.querySelectorAll("button[data-copia]");
    for (var i = 0; i < botones.length; i++) {
      (function (b) {
        b.hidden = false;
        b.addEventListener("click", function () {
          var texto = b.getAttribute("data-copia") || "";
          var avisar = function (m) {
            if (estado) estado.textContent = m;
          };
          if (navigator.clipboard && navigator.clipboard.writeText) {
            navigator.clipboard.writeText(texto).then(
              function () {
                avisar("Copiado: " + (b.getAttribute("data-copia-nombre") || "valor"));
              },
              function () {
                avisar("Error: no se pudo copiar.");
              },
            );
          } else {
            avisar("Error: el navegador no permite copiar.");
          }
        });
      })(botones[i]);
    }
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", iniciar);
  else iniciar();
})();
