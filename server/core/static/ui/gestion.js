/*
  Mejoras opcionales de las pantallas de gestión (ADR 0035). Sin JavaScript todo se lee y se filtra igual:
  esto solo agrega tema, densidad, «Copiar» y el plegado y panel de la barra lateral. Mismas claves de localStorage que el visor (web-viewer/src/ui/tema.ts y densidad.ts).
*/
(function () {
  "use strict";
  var CLAVE_TEMA = "jej.tema";
  var CLAVE_DENSIDAD = "jej.densidad";
  var CLAVE_MENU = "jej.menu/1"; // barra lateral: "plegado" o "desplegado"
  var ANGOSTO = "(max-width: 59.99rem)"; // la barra pasa a un panel modal
  var INTERMEDIO = "(min-width: 60rem) and (max-width: 79.99rem)"; // parte plegada si no hay preferencia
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
  var menuGuardado = leer(CLAVE_MENU);
  raiz.dataset.menu =
    menuGuardado === "plegado" || menuGuardado === "desplegado" ? menuGuardado : window.matchMedia(INTERMEDIO).matches ? "plegado" : "desplegado";
  if (window.HTMLDialogElement) raiz.dataset.js = ""; // el CSS oculta la barra apilada antes de moverla al panel

  function iniciarBarra() {
    var barra = document.getElementById("barra-lateral");
    if (!barra) return;
    var bPlegar = barra.querySelector(".barra-lateral__plegar");
    if (bPlegar) {
      var pintar = function () {
        var plegado = raiz.dataset.menu === "plegado";
        var accion = plegado ? "Desplegar" : "Plegar";
        bPlegar.setAttribute("aria-expanded", String(!plegado));
        bPlegar.setAttribute("aria-label", accion + " menú");
        bPlegar.querySelector(".barra-lateral__accion").textContent = accion;
      };
      bPlegar.hidden = false;
      bPlegar.addEventListener("click", function () {
        raiz.dataset.menu = raiz.dataset.menu === "plegado" ? "desplegado" : "plegado";
        guardar(CLAVE_MENU, raiz.dataset.menu);
        pintar();
      });
      pintar();
    }

    var dialogo = document.getElementById("menu-dialogo");
    var bMenu = document.getElementById("boton-menu");
    if (!dialogo || !bMenu || !window.HTMLDialogElement) return;
    var sitio = barra.parentNode;
    var angosto = window.matchMedia(ANGOSTO);
    var colocar = function () {
      if (angosto.matches) {
        dialogo.appendChild(barra);
      } else {
        if (dialogo.open) dialogo.close();
        sitio.insertBefore(barra, sitio.firstChild);
      }
      bMenu.hidden = !angosto.matches;
    };
    bMenu.addEventListener("click", function () {
      dialogo.showModal();
      bMenu.setAttribute("aria-expanded", "true");
    });
    dialogo.addEventListener("close", function () {
      bMenu.setAttribute("aria-expanded", "false");
      if (!bMenu.hidden) bMenu.focus();
    });
    dialogo.addEventListener("click", function (e) {
      if (e.target === dialogo) dialogo.close(); // clic en el fondo
    });
    barra.querySelector(".barra-lateral__cerrar").addEventListener("click", function () {
      dialogo.close();
    });
    angosto.addEventListener("change", colocar);
    colocar();
  }

  function etiquetaTema(t) {
    return "Tema: " + (t === "auto" ? "automático" : t);
  }
  function etiquetaDensidad(d) {
    return "Densidad: " + (d === "comoda" ? "cómoda" : "compacta");
  }

  // ingreso: «Mostrar», aviso de Bloq Mayús e «Ingresando…». Sin JavaScript el formulario funciona igual.
  function iniciarIngreso() {
    var formulario = document.querySelector("form[data-ingreso]");
    if (!formulario) return;
    var enviar = formulario.querySelector('button[type="submit"]');
    var mostrar = formulario.querySelector("button[data-clave]");
    var clave = mostrar && document.getElementById(mostrar.getAttribute("data-clave"));
    if (clave) {
      mostrar.hidden = false;
      mostrar.addEventListener("click", function () {
        var oculta = clave.type === "password";
        clave.type = oculta ? "text" : "password";
        mostrar.textContent = oculta ? "Ocultar" : "Mostrar";
        mostrar.setAttribute("aria-label", mostrar.textContent + " contraseña");
      });
      var aviso = formulario.querySelector("[data-mayusculas]");
      var revisar = function (e) {
        if (aviso && e.getModifierState) aviso.textContent = e.getModifierState("CapsLock") ? "Bloq Mayús está activado." : "";
      };
      clave.addEventListener("keydown", revisar);
      clave.addEventListener("keyup", revisar);
    }
    formulario.addEventListener("submit", function (e) {
      if (formulario.getAttribute("data-enviando")) {
        e.preventDefault();
        return;
      }
      formulario.setAttribute("data-enviando", "si");
      enviar.textContent = "Ingresando…";
    });
    window.addEventListener("pageshow", function () {
      formulario.removeAttribute("data-enviando");
      enviar.textContent = "Ingresar";
    });
  }

  // formularios que crean un registro: el segundo envío se descarta. Sin JavaScript funcionan igual.
  function iniciarUnaVez() {
    var formularios = document.querySelectorAll("form[data-una-vez]");
    Array.prototype.forEach.call(formularios, function (f) {
      f.addEventListener("submit", function (e) {
        if (f.getAttribute("data-enviando")) e.preventDefault();
        else f.setAttribute("data-enviando", "si");
      });
      window.addEventListener("pageshow", function () {
        f.removeAttribute("data-enviando");
      });
    });
  }

  // cambio de contraseña: «Mostrar» descubre los tres campos a la vez. Sin JavaScript el formulario funciona igual.
  function iniciarMostrar() {
    var boton = document.querySelector("button[data-mostrar]");
    if (!boton) return;
    var campos = boton.getAttribute("data-mostrar").split(" ").map(function (id) {
      return document.getElementById(id);
    });
    boton.hidden = false;
    boton.addEventListener("click", function () {
      var mostrar = campos[0].type === "password";
      campos.forEach(function (c) {
        c.type = mostrar ? "text" : "password";
      });
      boton.textContent = mostrar ? "Ocultar" : "Mostrar";
      boton.setAttribute("aria-label", boton.textContent + " contraseñas");
    });
  }

  // deja el texto marcado para copiarlo a mano
  function seleccionar(el) {
    if (!el) return;
    if (el.select) {
      el.focus();
      el.select();
      return;
    }
    var rango = document.createRange();
    rango.selectNodeContents(el);
    var seleccion = window.getSelection();
    seleccion.removeAllRanges();
    seleccion.addRange(rango);
  }

  function iniciar() {
    iniciarBarra();
    iniciarIngreso();
    iniciarMostrar();
    iniciarUnaVez();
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
          // aviso visible junto al botón, si la pantalla lo declara (cuentas e invitaciones)
          var visible = b.parentNode.querySelector("[data-copia-aviso]");
          var avisar = function (m) {
            if (estado) estado.textContent = m;
            if (!visible) return;
            var bien = m.indexOf("Copiado") === 0;
            visible.textContent = bien ? "Copiado" : "No se pudo copiar. Selecciónelo y cópielo.";
            if (!bien) seleccionar(document.getElementById(b.getAttribute("data-copia-de") || ""));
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
