// Truncado de identificadores (v3 T-t5): ID/SHA en mono 12 truncado al medio (8…6), valor completo en tooltip, en el DOM para lectores y para copiar.
import { el } from "./dom";
import { adjuntarTooltip } from "./tooltip";

export const INI = 8;
export const FIN = 6;

/** «ABCDEFGH…uvwxyz»; si cabe completo (≤ ini + fin + 1 caracteres) se devuelve igual. Cuenta puntos de código, no unidades UTF-16. */
export function truncarMedio(texto: string, ini = INI, fin = FIN): string {
  const c = Array.from(texto);
  return c.length <= ini + fin + 1 ? texto : `${c.slice(0, ini).join("")}…${c.slice(c.length - fin).join("")}`;
}

/**
 * Nodo enfocable con el texto truncado al medio. El texto completo queda en un span solo-lectores (lo lee el lector de pantalla y se
 * puede seleccionar/copiar) y en el tooltip; el visible es aria-hidden para no leerlo dos veces.
 */
export function idTruncado(completo: string, atributos: Record<string, string | number | boolean | null | undefined> = {}): HTMLElement {
  const corto = truncarMedio(completo);
  const nodo = el(
    "span",
    { ...atributos, class: `trunc trunc-medio mono${atributos.class ? ` ${atributos.class}` : ""}`, tabindex: "0", "data-completo": completo },
    el("span", { "aria-hidden": "true" }, corto),
    el("span", { class: "solo-lectores" }, completo),
  );
  if (corto !== completo) adjuntarTooltip(nodo, completo);
  return nodo;
}
