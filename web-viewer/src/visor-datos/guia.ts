// Guía de la herramienta, sobre la barra (ADR 0052): herramienta, paso, instrucción, lectura en vivo, acciones y Esc.
import { el, reemplazar } from "../ui/dom";

export interface PasoGuia {
  /** Sin herramienta es un aviso de navegación. */
  herramienta?: "Elegir" | "Medir" | "Cortar";
  paso?: string;
  texto: Array<Node | string>;
  acciones?: HTMLElement[];
  /** Muestra la tecla Esc, que cancela. */
  escape?: boolean;
}

export function crearGuia(nodo: HTMLElement, alEscapar: () => void) {
  const herr = el("span", { class: "herr" });
  const paso = el("span", { class: "paso" });
  const texto = el("span", { class: "txt", role: "status" });
  const vivo = el("span", { class: "vivo" });
  const acciones = el("span", { class: "acc" });
  const esc = el("button", { type: "button", class: "esc", "aria-label": "Esc: cancelar", title: "Cancelar (Esc)", onclick: alEscapar }, el("kbd", {}, "Esc"));
  // las piezas se crean una vez: la región de estado solo anuncia lo que cambia
  reemplazar(nodo, herr, paso, texto, vivo, acciones, esc);
  // el popover de «Valores» queda sobre la guía, ocupe una fila o dos
  new ResizeObserver(() => nodo.parentElement?.style.setProperty("--alto-guia", `${nodo.offsetHeight}px`)).observe(nodo);

  return {
    pintar(p: PasoGuia | null): void {
      nodo.hidden = p === null;
      if (!p) return;
      nodo.dataset.herramienta = p.herramienta ?? "";
      herr.hidden = !p.herramienta;
      reemplazar(herr, el("i", { "aria-hidden": "true" }), p.herramienta ?? "");
      paso.hidden = !p.paso;
      paso.textContent = p.paso ?? "";
      reemplazar(texto, ...p.texto);
      acciones.hidden = !p.acciones?.length;
      reemplazar(acciones, ...(p.acciones ?? []));
      esc.hidden = !p.escape;
    },
    /** Lectura que cambia con el puntero; no se anuncia en cada movimiento. */
    leer(valor: string): void {
      vivo.textContent = valor;
    },
  };
}
