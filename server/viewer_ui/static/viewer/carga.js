/* «Cargar proyecto» (ADR 0055): sube por partes con huella, reanuda, cancela, reintenta y consulta el avance.
   Los textos de cada estado los escribe el servidor: para refrescar se vuelve a pedir la página y se toman sus
   zonas. */
(function () {
  "use strict";
  var CADA_MS = 5000; // FIXTURE de interfaz
  var ESPERAS_S = [2, 5, 10, 30, 60]; // FIXTURE de interfaz: reintentos de una subida cortada
  var PASAJEROS = [0, 502, 503, 504];
  var raiz = document.querySelector("[data-carga-raiz]"); // página de carga o el proyecto
  if (!raiz) return;
  var form = document.getElementById("form-carga");
  var aviso = raiz.querySelector("[data-error]");
  var anuncio = raiz.querySelector("[data-anuncio]");
  var elegir = document.getElementById("reanudar");
  var dialogo = document.getElementById("dialogo-cancelar");
  var api = (form && form.dataset.api) || raiz.dataset.api;
  var token = (raiz.querySelector("[name=csrfmiddlewaretoken]") || {}).value;
  var subiendo = null; // {id, cancelada, recibido, total} mientras esta pestaña sube
  var pendiente = null; // carga que espera que se elija el archivo para reanudar
  var reloj = null;

  var todos = function (sel, de) {
    return Array.prototype.slice.call((de || document).querySelectorAll(sel));
  };
  var el = function (id) {
    return document.getElementById(id);
  };

  function fallo(mensaje, estado, datos) {
    var e = new Error(mensaje);
    e.estado = estado;
    e.datos = datos || {};
    return e;
  }

  function mostrarError(mensaje) {
    if (!aviso) return;
    aviso.querySelector("[data-error-titulo]").textContent = mensaje;
    aviso.hidden = false;
    aviso.focus();
  }
  function quitarError() {
    if (aviso) aviso.hidden = true;
  }

  async function pedir(url, opciones) {
    var o = opciones || {};
    o.credentials = "same-origin";
    o.headers = Object.assign({ "X-CSRFToken": token }, o.headers || {});
    var r;
    try {
      r = await fetch(url, o);
    } catch {
      throw fallo("No hay conexión con el servidor.", 0);
    }
    var cuerpo = null;
    try {
      cuerpo = await r.json();
    } catch {
      /* respuesta sin JSON: se informa el código */
    }
    if (!r.ok || !cuerpo) {
      if (r.status === 401) throw fallo("Su sesión venció. Ingrese de nuevo.", 401);
      throw fallo((cuerpo && cuerpo.error) || "El servidor respondió con un error (" + r.status + ").", r.status, cuerpo);
    }
    return cuerpo;
  }

  async function huella(trozo) {
    var d = new Uint8Array(await window.crypto.subtle.digest("SHA-256", trozo));
    return Array.prototype.map.call(d, function (b) {
      return b.toString(16).padStart(2, "0");
    }).join("");
  }

  /* ---- refresco de la página ---- */

  function filaDe(id) {
    return raiz.querySelector('[data-carga="' + id + '"]');
  }

  function porcentaje(s) {
    return Math.floor((s.recibido * 100) / s.total);
  }

  /** La subida terminó o se detuvo: la fila deja de decir que está subiendo. */
  function detenida(s) {
    var fila = filaDe(s.id);
    if (!fila) return;
    var nota = fila.querySelector("[data-nota-subida]");
    if (nota) nota.remove();
    var texto = fila.querySelector("[data-estado]");
    if (texto && s.total) texto.textContent = "Subida incompleta: " + porcentaje(s) + " %";
    fila.closest("[data-zona]").dataset.firma = ""; // el refresco vuelve a traer lo que dice el servidor
  }

  /** El foco vuelve al botón o, si ya no existe, a la fila (o al historial cerrado que la guarda). */
  function volverA(id, accion) {
    var fila = filaDe(id);
    if (!fila) return;
    var historial = fila.closest("details");
    if (historial && !historial.open) return historial.querySelector("summary").focus();
    var boton = fila.querySelector('[data-accion="' + accion + '"]');
    (boton && !boton.disabled ? boton : fila).focus({ preventScroll: true });
  }

  function confirmar(nombre, descartar) {
    el("dialogo-titulo").textContent = "¿" + (descartar ? "Descartar" : "Cancelar") + " la carga de " + nombre + "?";
    dialogo.returnValue = "";
    dialogo.showModal();
    return new Promise(function (seguir) {
      dialogo.addEventListener(
        "close",
        function () {
          seguir(dialogo.returnValue === "cancelar");
        },
        { once: true },
      );
    });
  }

  function enfocarFila(id) {
    var fila = filaDe(id);
    if (!fila) return;
    fila.scrollIntoView({ block: "nearest" });
    fila.focus({ preventScroll: true });
  }

  function pintarAvance() {
    if (!subiendo || !subiendo.total) return;
    var fila = filaDe(subiendo.id);
    if (!fila) return;
    var barra = fila.querySelector("progress");
    var texto = fila.querySelector("[data-estado]");
    if (barra) barra.value = subiendo.recibido;
    if (texto)
      texto.textContent = subiendo.reintentando ? "Sin conexión, reintentando" : "Subiendo " + porcentaje(subiendo) + " %";
    if (!fila.querySelector("[data-nota-subida]")) {
      var nota = document.createElement("small");
      nota.setAttribute("data-nota-subida", "");
      nota.textContent = "No cierre esta pestaña ni suspenda el equipo";
      fila.querySelector(".f-txt").appendChild(nota);
    }
    todos("[data-accion=reanudar]", fila).forEach(function (b) {
      b.hidden = true;
    });
  }

  function anunciar(anteriores) {
    if (!anuncio) return;
    var cambios = [];
    todos("[data-carga]", raiz).forEach(function (li) {
      var antes = anteriores[li.dataset.carga];
      if (antes && antes !== li.dataset.firma) {
        var texto = li.querySelector(".estado-l").textContent.trim();
        cambios.push(li.dataset.nombre + ": " + texto);
      }
    });
    if (cambios.length) anuncio.textContent = cambios.join(". ");
  }

  async function refrescar() {
    var r = await fetch(window.location.href, { credentials: "same-origin", cache: "no-store" });
    var doc = new DOMParser().parseFromString(await r.text(), "text/html");
    var nueva = doc.querySelector("[data-carga-raiz]");
    if (!r.ok || !nueva) throw fallo("Su sesión venció. Ingrese de nuevo.", 401);
    var antes = {};
    todos("[data-carga]", raiz).forEach(function (li) {
      antes[li.dataset.carga] = li.dataset.firma;
    });
    var foco = document.activeElement;
    var accion = foco && foco.dataset.accion;
    var fila = foco && foco.closest("[data-carga]");
    var de = fila && raiz.contains(fila) && fila.dataset.carga;
    todos("[data-zona]", raiz).forEach(function (zona) {
      var otra = nueva.querySelector('[data-zona="' + zona.dataset.zona + '"]');
      if (!otra || otra.dataset.firma === zona.dataset.firma) return;
      var abierto = zona.querySelector("details[open]:not(.mas)");
      var nuevo = otra.querySelector("details:not(.mas)");
      if (abierto && nuevo) nuevo.open = true;
      zona.replaceWith(otra);
    });
    if (de && filaDe(de) && !document.contains(foco)) {
      var boton = accion && filaDe(de).querySelector('[data-accion="' + accion + '"]');
      (boton || filaDe(de)).focus({ preventScroll: true });
    }
    pintarAvance();
    anunciar(antes);
    programar();
  }

  function programar() {
    clearTimeout(reloj);
    if (!raiz.querySelector("[data-activo]")) return;
    reloj = setTimeout(function () {
      refrescar().catch(function (e) {
        if (e.estado === 401) mostrarError(e.message);
        else programar();
      });
    }, CADA_MS);
  }

  /* ---- subida ---- */

  function limpio(nombre) {
    // eslint-disable-next-line no-control-regex
    return nombre.replace(/[/\\\x00-\x1f\x7f]/g, "_").slice(0, 255) || "archivo";
  }

  /** Empareja lo elegido con lo declarado; en el octree, por nombre exacto. */
  function emparejar(carga, elegidos) {
    var porRuta = {};
    for (var i = 0; i < carga.archivos.length; i++) {
      var a = carga.archivos[i];
      var f = elegidos.find(function (x) {
        return limpio(x.name) === a.nombre;
      });
      if (!f || f.size !== a.tamano)
        throw fallo("Elija el mismo archivo: " + a.nombre + " (no coincide el nombre o el tamaño).");
      porRuta[a.ruta] = f;
    }
    if (elegidos.length !== carga.archivos.length) throw fallo("Elija solo los archivos de esta carga.");
    return porRuta;
  }

  /** Antes de reanudar: la última parte recibida debe ser igual a ese tramo del archivo elegido. */
  async function comprobar(carga, porRuta) {
    for (var i = 0; i < carga.archivos.length; i++) {
      var a = carga.archivos[i];
      if (!a.ultima) continue;
      var trozo = await porRuta[a.ruta].slice(a.ultima.desde, a.recibido).arrayBuffer();
      if ((await huella(trozo)) !== a.ultima.sha256) throw fallo("No es el mismo archivo que se estaba subiendo.");
    }
  }

  function esperar(segundos) {
    return new Promise(function (seguir) {
      var actual = subiendo;
      var t = setTimeout(seguir, segundos * 1000);
      actual.despertar = function () {
        clearTimeout(t);
        seguir();
      };
    });
  }

  function reintentando(si) {
    subiendo.reintentando = si;
    pintarAvance();
    var fila = filaDe(subiendo.id);
    if (si && anuncio && fila) anuncio.textContent = fila.dataset.nombre + ": Sin conexión, reintentando";
  }

  /** Repite la llamada ante un corte o un servidor que no responde; otro error sale de inmediato. */
  async function conReintentos(llamada) {
    var actual = subiendo;
    for (var n = 0; ; n++) {
      try {
        var respuesta = await llamada();
        if (actual.reintentando) reintentando(false);
        return respuesta;
      } catch (e) {
        if (PASAJEROS.indexOf(e.estado) < 0 || n === ESPERAS_S.length || actual.cancelada) {
          actual.reintentando = false;
          throw e;
        }
        reintentando(true);
        await esperar(ESPERAS_S[n]);
        if (actual.cancelada) throw e;
      }
    }
  }

  async function enviar(carga, porRuta, resincronizado) {
    var base = api + carga.id + "/";
    var estado = carga;
    var total = 0;
    carga.archivos.forEach(function (a) {
      total += a.tamano;
    });
    subiendo.total = total;
    subiendo.recibido = estado.archivos.reduce(function (s, a) {
      return s + a.recibido;
    }, 0);
    pintarAvance();
    for (var i = 0; i < carga.archivos.length; i++) {
      var a = carga.archivos[i];
      var pos = a.recibido;
      var anterior = a.ultima ? a.ultima.sha256 : "";
      while (pos < a.tamano) {
        if (subiendo.cancelada) return;
        var trozo = await porRuta[a.ruta].slice(pos, pos + carga.parte_bytes).arrayBuffer();
        var sha = await huella(trozo);
        var cabeceras = { "Content-Type": "application/octet-stream", "X-Archivo": a.ruta, "X-Posicion": String(pos), "X-SHA256": sha };
        if (anterior) cabeceras["X-SHA256-Anterior"] = anterior;
        try {
          estado = await conReintentos(
            pedir.bind(null, base + "parte/", { method: "POST", headers: cabeceras, body: trozo }),
          );
        } catch (e) {
          if (e.estado === 409 && e.datos.recibido !== undefined && !resincronizado) {
            var otra = await conReintentos(pedir.bind(null, base));
            await comprobar(otra, porRuta);
            return enviar(otra, porRuta, true);
          }
          throw e;
        }
        var recibido = estado.archivos.find(function (x) {
          return x.ruta === a.ruta;
        }).recibido;
        subiendo.recibido += recibido - pos;
        pos = recibido;
        anterior = sha;
        resincronizado = false; // tras una parte aceptada se puede volver a resincronizar
        pintarAvance();
      }
    }
    await conReintentos(pedir.bind(null, base + "terminar/", { method: "POST" }));
  }

  async function subir(carga, porRuta) {
    subiendo = { id: carga.id, cancelada: false, reintentando: false, total: 0, recibido: 0 };
    ocupar(true);
    try {
      await enviar(carga, porRuta, false);
    } catch (e) {
      if (!(subiendo && subiendo.cancelada)) {
        var reanudable = e.estado === 0 || e.estado >= 500;
        mostrarError(e.message + (reanudable ? " Pulse «Reanudar» y elija el mismo archivo." : ""));
      }
    } finally {
      detenida(subiendo);
      subiendo = null;
      ocupar(false);
      todos("[data-accion=reanudar]", raiz).forEach(function (b) {
        b.hidden = false; // si la zona no cambia al refrescar, el botón sigue ahí
      });
      await refrescar().catch(function (e) {
        mostrarError(e.message);
      });
    }
  }

  function ocupar(si) {
    if (form) form.querySelector("button[type=submit]").disabled = si;
  }

  /* ---- formulario ---- */

  function marcar(id, mensaje) {
    var campo = el(id);
    var texto = el(id + "-error");
    var caja = campo.closest(".campo");
    if (campo.dataset.ayuda === undefined) campo.dataset.ayuda = campo.getAttribute("aria-describedby") || "";
    campo.setAttribute("aria-invalid", "true");
    campo.setAttribute("aria-describedby", (campo.dataset.ayuda + " " + id + "-error").trim());
    if (caja) caja.classList.add("mal");
    texto.textContent = mensaje;
    texto.hidden = false;
  }
  function desmarcar(campo) {
    var texto = el(campo.id + "-error");
    if (!texto || texto.hidden) return;
    texto.hidden = true;
    campo.removeAttribute("aria-invalid");
    if (campo.dataset.ayuda) campo.setAttribute("aria-describedby", campo.dataset.ayuda);
    else campo.removeAttribute("aria-describedby");
    var caja = campo.closest(".campo");
    if (caja) caja.classList.remove("mal");
  }

  function modo() {
    return form.querySelector("input[name=modo]:checked").value;
  }

  function ajustar() {
    var tipo = el("tipo").value;
    var existente = el("existente");
    var clase = tipo === "IFC" ? "IFC" : "NUBE";
    var hay = false;
    todos("option[data-tipo]", existente).forEach(function (o) {
      var sirve = o.dataset.tipo === clase;
      o.hidden = o.disabled = !sirve;
      hay = hay || sirve;
    });
    var version = form.querySelector("input[value=version]");
    version.disabled = !hay;
    if (!hay) form.querySelector("input[value=nuevo]").checked = true;
    form.querySelector("[data-sin-version]").hidden = hay;
    if (existente.selectedOptions.length && existente.selectedOptions[0].disabled) existente.value = "";
    todos("[data-solo]", form).forEach(function (d) {
      d.hidden = d.dataset.solo !== modo();
    });
    todos("[data-solo-tipo]", form).forEach(function (d) {
      d.hidden = d.dataset.soloTipo !== tipo;
    });
    var destino = form.querySelector("[data-destino]");
    destino.querySelector("b").textContent = destino.dataset.fija || (tipo === "IFC" ? "Modelos" : "Nubes");
    var archivo = el("archivo");
    archivo.multiple = tipo === "OCTREE";
    var nota = el("archivo-nota");
    form.querySelector("[data-etiqueta-archivo]").textContent = tipo === "OCTREE" ? "Archivos" : "Archivo";
    nota.textContent =
      tipo === "OCTREE" ? "Elija los cuatro: paquete.json, metadata.json, hierarchy.bin y octree.bin." : nota.dataset.maximo;
    archivo.accept = { NUBE: ".las,.laz,.e57", IFC: ".ifc", OCTREE: ".json,.bin" }[tipo];
  }

  var propuesto = ""; // nombre que puso la página: se reemplaza al elegir otro archivo, lo escrito no

  function proponerNombre() {
    var archivos = el("archivo").files;
    var campo = el("nombre-archivo");
    if (el("tipo").value === "OCTREE" || !archivos.length) return;
    if (campo.value && campo.value !== propuesto) return;
    propuesto = archivos[0].name.replace(/\.[^.]*$/, "").slice(0, campo.maxLength).trim();
    campo.value = propuesto;
    desmarcar(campo);
  }

  /** Arma el pedido; si falta algo marca los campos, enfoca el primero y devuelve null. */
  function leer() {
    var malos = [];
    var mal = function (id, mensaje) {
      marcar(id, mensaje);
      malos.push(id);
    };
    var tipo = el("tipo").value;
    var archivos = Array.prototype.slice.call(el("archivo").files);
    if (!archivos.length) mal("archivo", "Elija el archivo.");
    else if (tipo === "OCTREE" && archivos.length !== 4) mal("archivo", "Elija los cuatro archivos del octree.");
    else if (archivos.some(function (f) {
      return !f.size;
    })) mal("archivo", "El archivo está vacío.");
    var pedido = { tipo: tipo };
    if (modo() === "version") {
      var o = el("existente").selectedOptions[0];
      if (!o || !o.value || o.disabled) mal("existente", "Elija el archivo.");
      else {
        pedido.carpeta = o.dataset.carpeta;
        pedido.nombre = o.dataset.nombre;
        pedido.nueva_version = true;
      }
    } else {
      var fija = form.querySelector("[data-destino]").dataset.fija; // sin ella decide el servidor
      if (fija) pedido.carpeta = fija;
      pedido.nombre = el("nombre-archivo").value.trim();
      if (!pedido.nombre) mal("nombre-archivo", "Escriba el nombre.");
    }
    var sistema = form.querySelector("[data-sistema]");
    if (sistema) {
      var respuesta = sistema.querySelector("[name=en_sistema]:checked");
      if (respuesta) pedido.en_sistema = respuesta.value === "si";
      else mal("en-sistema", "Responda la pregunta.");
    }
    if (form.dataset.fixture === "1") {
      pedido.datos_prueba = el("prueba").checked;
      if (!pedido.datos_prueba) mal("prueba", "Confirme que son datos de prueba.");
    }
    if (malos.length) {
      el(malos[0]).focus();
      return null;
    }
    pedido.archivos = archivos.map(function (f) {
      return { nombre: f.name, tamano: f.size };
    });
    return { pedido: pedido, archivos: archivos };
  }

  if (form) {
    if (window.crypto && window.crypto.subtle) {
      form.hidden = false;
    } else {
      mostrarError("Este navegador no permite calcular la huella de los archivos: abra la página con https.");
    }
    form.addEventListener("input", function (e) {
      desmarcar(e.target);
    });
    form.addEventListener("change", function (e) {
      desmarcar(e.target);
      ajustar();
      if (e.target.id === "archivo" || e.target.id === "tipo") proponerNombre();
    });
    ajustar();
    form.addEventListener("submit", async function (e) {
      e.preventDefault();
      if (subiendo) return;
      quitarError();
      var leido = leer();
      if (!leido) return;
      var carga;
      var porRuta = {};
      ocupar(true);
      try {
        carga = await pedir(api, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(leido.pedido) });
        porRuta = emparejar(carga, leido.archivos);
      } catch (e2) {
        ocupar(false);
        mostrarError(e2.message);
        return;
      }
      form.reset();
      propuesto = "";
      ajustar();
      await refrescar().catch(function () {});
      enfocarFila(carga.id);
      await subir(carga, porRuta);
    });
  }

  if (api) {
    raiz.addEventListener("click", async function (e) {
      var boton = e.target.closest("button[data-accion]");
      if (!boton) return;
      var id = boton.closest("[data-carga]").dataset.carga;
      var accion = boton.dataset.accion;
      quitarError();
      if (accion === "reanudar") {
        if (subiendo) return mostrarError("Hay una subida en curso en esta pestaña.");
        try {
          pendiente = await pedir(api + id + "/");
        } catch (e2) {
          return mostrarError(e2.message);
        }
        elegir.value = "";
        elegir.multiple = pendiente.tipo === "OCTREE";
        elegir.click();
        return;
      }
      if (accion === "cancelar") {
        var fila = boton.closest("[data-carga]");
        var recibido = Number(fila.dataset.recibido);
        if (subiendo && subiendo.id === id) recibido = Math.max(recibido, subiendo.recibido);
        // sin nada recibido no hay qué perder; la subida sigue mientras se decide
        if (
          (fila.dataset.estadoCarga !== "SUBIENDO" || recibido > 0) &&
          !(await confirmar(fila.dataset.nombre, boton.hasAttribute("data-descartar")))
        )
          return volverA(id, accion);
        boton = (filaDe(id) && filaDe(id).querySelector('[data-accion="cancelar"]')) || boton;
        if (subiendo && subiendo.id === id) {
          subiendo.cancelada = true;
          if (subiendo.despertar) subiendo.despertar();
        }
      }
      boton.disabled = true;
      try {
        await pedir(api + id + "/" + accion + "/", { method: "POST" });
      } catch (e2) {
        mostrarError(e2.message);
      }
      await refrescar().catch(function (e2) {
        mostrarError(e2.message);
      });
      if (accion === "cancelar") volverA(id, accion);
    });

    elegir.addEventListener("change", async function () {
      var carga = pendiente;
      pendiente = null;
      if (!carga || subiendo || !elegir.files.length) return;
      var porRuta;
      try {
        porRuta = emparejar(carga, Array.prototype.slice.call(elegir.files));
        await comprobar(carga, porRuta);
      } catch (e) {
        return mostrarError(e.message);
      }
      enfocarFila(carga.id);
      await subir(carga, porRuta);
    });

    window.addEventListener("beforeunload", function (e) {
      if (subiendo) e.preventDefault();
    });
  }

  programar();
})();
