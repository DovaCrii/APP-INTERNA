// Tooltip propio (v3 T-t5; T7 lo reutiliza para toda la cinta): un solo nodo role=tooltip, 500 ms con puntero, inmediato con foco,
// Esc lo cierra sin salir del modo (WCAG 1.4.13: descartable, persistente al pasar el puntero encima, visible mientras haya foco).
// Sin atributo title nativo. El texto entra por textContent.
import { el } from "./dom";

const ID = "tooltip";
export const RETARDO_PUNTERO_MS = 500;
const GRACIA_SALIDA_MS = 150;

let nodo: HTMLElement | null = null;
let ancla: HTMLElement | null = null;
let tEntrada: ReturnType<typeof setTimeout> | undefined;
let tSalida: ReturnType<typeof setTimeout> | undefined;
let escuchaEsc = false;

function tip(): HTMLElement {
  if (!nodo || !nodo.isConnected) {
    nodo = el("div", { id: ID, role: "tooltip", hidden: "" });
    nodo.addEventListener("pointerenter", () => clearTimeout(tSalida)); // el puntero puede pasar al tooltip sin que desaparezca
    nodo.addEventListener("pointerleave", () => ocultar());
    // dentro del landmark <main> (position: fixed no depende del contenedor): fuera de él axe marca «region»
    (document.getElementById("lienzo-contenedor") ?? document.body).append(nodo);
  }
  return nodo;
}

function posicionar(t: HTMLElement, a: HTMLElement): void {
  const r = a.getBoundingClientRect();
  t.style.left = "0px";
  t.style.top = "0px";
  const w = t.offsetWidth;
  const h = t.offsetHeight;
  const margen = 4;
  let x = r.left + r.width / 2 - w / 2;
  let y = r.bottom + margen;
  if (y + h > window.innerHeight - margen) y = Math.max(margen, r.top - h - margen); // sin espacio abajo: arriba
  x = Math.min(Math.max(margen, x), Math.max(margen, window.innerWidth - w - margen));
  t.style.left = `${Math.round(x)}px`;
  t.style.top = `${Math.round(y)}px`;
}

export function mostrar(a: HTMLElement, texto: string): void {
  clearTimeout(tEntrada);
  clearTimeout(tSalida);
  if (!texto) return;
  const t = tip();
  if (ancla && ancla !== a) ancla.removeAttribute("aria-describedby");
  ancla = a;
  t.textContent = texto;
  t.hidden = false;
  a.setAttribute("aria-describedby", ID);
  posicionar(t, a);
  if (!escuchaEsc) {
    escuchaEsc = true;
    document.addEventListener("keydown", alEsc, true);
  }
}

export function ocultar(): void {
  clearTimeout(tEntrada);
  clearTimeout(tSalida);
  if (nodo) nodo.hidden = true;
  ancla?.removeAttribute("aria-describedby");
  ancla = null;
}

/** Esc con un tooltip visible solo lo cierra: no llega al resto de la app (no cancela mediciones ni sale de modos). */
function alEsc(e: KeyboardEvent): void {
  if (e.key !== "Escape" || !nodo || nodo.hidden) return;
  ocultar();
  e.stopPropagation();
}

export function visible(): boolean {
  return !!nodo && !nodo.hidden;
}

/** Asocia un tooltip a un nodo. `texto` puede ser función (se evalúa al mostrar). `conFoco=false` solo para elementos que ya muestran su texto (ítems de menú). Devuelve la función que lo desasocia. */
export function adjuntarTooltip(a: HTMLElement, texto: string | (() => string), conFoco = true): () => void {
  const leer = () => (typeof texto === "function" ? texto() : texto);
  const alEntrar = () => {
    clearTimeout(tSalida);
    clearTimeout(tEntrada);
    tEntrada = setTimeout(() => mostrar(a, leer()), RETARDO_PUNTERO_MS);
  };
  const alSalir = () => {
    clearTimeout(tEntrada);
    tSalida = setTimeout(() => ancla === a && ocultar(), GRACIA_SALIDA_MS);
  };
  const alFoco = () => mostrar(a, leer());
  const alDesenfocar = () => ancla === a && ocultar();
  a.addEventListener("pointerenter", alEntrar);
  a.addEventListener("pointerleave", alSalir);
  if (conFoco) {
    a.addEventListener("focus", alFoco);
    a.addEventListener("blur", alDesenfocar);
  }
  return () => {
    a.removeEventListener("pointerenter", alEntrar);
    a.removeEventListener("pointerleave", alSalir);
    if (conFoco) {
      a.removeEventListener("focus", alFoco);
      a.removeEventListener("blur", alDesenfocar);
    }
    if (ancla === a) ocultar();
  };
}
