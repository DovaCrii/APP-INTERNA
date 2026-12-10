// Panel «Vistas» (pestaña izquierda): vistas del modelo, vistas del usuario con miniatura y línea de versiones.
import { el, reemplazar } from "./dom";
import { mensajeEstado } from "./estado";
import type { ItemVersion } from "./versiones";
import { MINIATURA_ALTO, MINIATURA_ANCHO, type VistaUsuario } from "./vistas-usuario";

export interface VMVistas {
  modelo: Array<{ k: string; label: string }>;
  usuario: VistaUsuario[];
  /** Aviso persistente (contenido dañado). */
  aviso: string;
  /** Mensaje de la última acción (cuota excedida, nombre vacío…). */
  mensaje: string;
  versiones: ItemVersion[];
  versionActual: number;
}

export interface CallbacksVistas {
  alVistaModelo: (k: string) => void;
  alGuardar: (nombre: string) => void;
  alAplicar: (id: number) => void;
  alBorrar: (id: number) => void;
  alVersion: (n: number) => void;
}

export class PanelVistas {
  constructor(
    private cont: HTMLElement,
    private cb: CallbacksVistas,
  ) {}

  render(v: VMVistas): void {
    const previo = document.activeElement instanceof HTMLElement && this.cont.contains(document.activeElement) ? document.activeElement.id : "";
    const nombre = el("input", { type: "text", id: "vista-nombre", "aria-label": "Nombre de la vista nueva", placeholder: "Nombre de la vista", maxlength: "60", autocomplete: "off" });
    const guardar = el("button", { type: "button", id: "vista-guardar" }, "Guardar vista actual");
    guardar.addEventListener("click", () => this.cb.alGuardar(nombre.value));
    nombre.addEventListener("keydown", (e) => {
      if (e.key === "Enter") this.cb.alGuardar(nombre.value);
    });

    const modelo = el("div", { class: "bloque" }, el("h2", { class: "solo-lectores" }, "Vistas"), el("h3", { class: "sec-titulo" }, "Vistas guardadas"), ...v.modelo.map((x) => {
      const b = el("button", { type: "button", "data-vista": x.k }, x.label);
      b.addEventListener("click", () => this.cb.alVistaModelo(x.k));
      return el("div", { class: "fila" }, b);
    }));

    const usuario = el("div", { class: "bloque" }, el("h3", { class: "sec-titulo" }, "Vistas del usuario"), el("div", { class: "fila" }, nombre, guardar));
    if (v.aviso) usuario.appendChild(mensajeEstado("aviso", v.aviso, { id: "vistas-aviso", role: "status" }));
    if (v.mensaje) usuario.appendChild(mensajeEstado("error", v.mensaje, { id: "vistas-mensaje", role: "status" }));
    if (!v.usuario.length) usuario.appendChild(el("p", { id: "vistas-vacio", class: "nota" }, "Sin vistas del usuario."));
    const lista = el("ul", { id: "vistas-usuario", class: "lista-vistas" });
    for (const u of v.usuario) {
      const abrir = el("button", { type: "button", "data-vista-usuario": u.id, class: "vista-tarjeta", "aria-label": `Aplicar la vista ${u.nombre}` });
      if (u.miniatura) abrir.appendChild(el("img", { src: u.miniatura, alt: `Miniatura de la vista ${u.nombre}`, width: MINIATURA_ANCHO, height: MINIATURA_ALTO }));
      abrir.appendChild(el("span", { class: "vista-nombre" }, u.nombre));
      abrir.addEventListener("click", () => this.cb.alAplicar(u.id));
      const borrar = el("button", { type: "button", "data-borrar-vista": u.id, "aria-label": `Borrar la vista ${u.nombre}` }, "✕");
      borrar.addEventListener("click", () => this.cb.alBorrar(u.id));
      lista.appendChild(el("li", {}, abrir, borrar));
    }
    usuario.appendChild(lista);

    const versiones = el("div", { class: "bloque" }, el("h3", { class: "sec-titulo" }, "Línea de versiones"));
    const ol = el("ol", { id: "linea-versiones", class: "lista-versiones" });
    for (const it of v.versiones) {
      const actual = it.version === v.versionActual;
      const b = el("button", { type: "button", "data-version": it.version, "aria-current": actual ? "true" : null }, it.texto);
      b.addEventListener("click", () => this.cb.alVersion(it.version));
      ol.appendChild(el("li", {}, b));
    }
    versiones.appendChild(ol);

    reemplazar(this.cont, modelo, usuario, versiones);
    if (previo) document.getElementById(previo)?.focus();
  }
}
