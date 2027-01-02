// Lista de Resultados (ADR 0052): medidas y corte, cada uno con mostrar u ocultar, enfocar y borrar. No se guardan.
import { el, reemplazar } from "../ui/dom";
import { icono } from "./iconos";

export interface FilaResultado {
  codigo: string;
  valor: string;
  /** Líneas bajo el valor (componentes de una medida). */
  detalle?: Node[];
  visible: boolean;
  /** Solo en medidas de un mismo archivo con notas disponibles (ADR 0057). */
  crearNota?(): void;
  alternar(): void;
  enfocar(): void;
  borrar(): void;
}

export function crearResultados(sec: HTMLElement, acciones: { medir: () => void; copiar: () => void; borrarMedidas: () => void }) {
  const principal = el("button", { type: "button", class: "principal", onclick: acciones.medir });
  const vacio = el("p", {}, "Sin resultados todavía. Use Medir o Cortar.");
  const lista = el("ol", { class: "mediciones" });
  const avisos = el("div", {});
  const copiar = el("button", { type: "button", onclick: acciones.copiar }, "Copiar");
  const borrar = el("button", { type: "button", onclick: acciones.borrarMedidas }, icono("limpiar"), "Borrar");
  const mensaje = el("p", { role: "status" });
  reemplazar(sec, el("div", { class: "fila" }, principal), vacio, lista, avisos, el("p", { class: "nota" }, "No se guardan al salir."), el("div", { class: "fila" }, copiar, borrar), mensaje);

  const boton = (nombre: string, ic: "ver" | "oculto" | "enfocar" | "borrar", accion: () => void) =>
    el("button", { type: "button", class: "ico", "aria-label": nombre, title: nombre.split(" ")[0], "data-k": nombre, onclick: accion }, icono(ic));

  return {
    pintar(filas: FilaResultado[], textos: string[], hayMedidas: boolean, midiendo: boolean, disponible: boolean): void {
      principal.textContent = midiendo ? "Terminar medición" : "Iniciar medición";
      principal.disabled = !disponible;
      const activo = document.activeElement instanceof HTMLElement && lista.contains(document.activeElement) ? document.activeElement.dataset.k : undefined;
      vacio.hidden = filas.length > 0;
      reemplazar(
        lista,
        ...filas.map((f) =>
          el(
            "li",
            { class: f.visible ? "" : "apagado", "data-codigo": f.codigo },
            el(
              "div",
              { class: "res" },
              el("strong", { class: "val" }, `${f.codigo} · ${f.valor}`),
              boton(`${f.visible ? "Ocultar" : "Mostrar"} ${f.codigo}`, f.visible ? "ver" : "oculto", f.alternar),
              boton(`Enfocar ${f.codigo}`, "enfocar", f.enfocar),
              boton(`Borrar ${f.codigo}`, "borrar", f.borrar),
            ),
            ...(f.detalle ?? []),
            ...(f.crearNota ? [el("button", { type: "button", class: "crear-nota", "data-k": `Nota ${f.codigo}`, onclick: () => f.crearNota!() }, "Crear nota")] : []),
          ),
        ),
      );
      // el botón se vuelve a crear: el foco no se pierde
      if (activo) lista.querySelector<HTMLElement>(`[data-k="${activo.replace(/^(Ocultar|Mostrar)/, "Ocultar")}"], [data-k="${activo.replace(/^(Ocultar|Mostrar)/, "Mostrar")}"]`)?.focus();
      reemplazar(avisos, ...textos.map((t) => el("p", { class: "aviso" }, t)));
      copiar.disabled = borrar.disabled = !hayMedidas;
      if (!hayMedidas) mensaje.textContent = "";
    },
    mensaje(t: string): void {
      mensaje.textContent = t;
    },
  };
}
