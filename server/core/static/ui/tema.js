/*
  Tema elegido en el portal, aplicado antes de dibujar la página (la usa el visor). Script clásico en <head>:
  sin código en línea, compatible con la CSP. Misma clave que gestion.js y web-viewer/src/ui/tema.ts.
*/
(function () {
  "use strict";
  try {
    var t = window.localStorage.getItem("jej.tema");
    if (t === "claro" || t === "oscuro") document.documentElement.dataset.tema = t;
  } catch (e) {
    /* sin almacenamiento: manda la preferencia del sistema */
  }
})();
