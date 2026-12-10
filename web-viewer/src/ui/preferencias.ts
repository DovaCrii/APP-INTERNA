// Visor v3 D-11: con la cabecera estrecha, Densidad y Tema pasan a un menú «Preferencias». <56 rem: ícono + texto; <40 rem: solo ícono (con nombre accesible y tooltip).
// Los botones #densidad y #tema se conservan (ocultos por CSS) y el menú los acciona, así que la lógica y las claves de almacenamiento no cambian.
import { el } from "./dom";
import { icono } from "./iconos";
import { abrirMenu } from "./shell/menu";
import { adjuntarTooltip } from "./tooltip";

export const UMBRAL_PREF_REM = 56;
export const UMBRAL_ICONO_REM = 40;

/** Nivel según el ancho de la cabecera en rem: 0 = botones sueltos, 1 = menú con texto, 2 = menú solo ícono. */
export function nivelCabecera(anchoRem: number): 0 | 1 | 2 {
  return anchoRem < UMBRAL_ICONO_REM ? 2 : anchoRem < UMBRAL_PREF_REM ? 1 : 0;
}

export function iniciarPreferencias(cabecera: HTMLElement, densidad: HTMLButtonElement, tema: HTMLButtonElement): HTMLButtonElement {
  const boton = el("button", { type: "button", id: "preferencias", "aria-haspopup": "menu", "aria-expanded": "false", hidden: true }, icono("tema"), el("span", { class: "pref-texto" }, "Preferencias"));
  tema.after(boton);
  adjuntarTooltip(boton, () => "Preferencias: densidad y tema");
  boton.addEventListener("click", () => {
    abrirMenu(boton, "Preferencias", [
      { etiqueta: densidad.textContent ?? "Densidad", accion: () => densidad.click() },
      { etiqueta: tema.textContent ?? "Tema", accion: () => tema.click() },
    ], "menu-preferencias");
  });
  const medir = () => {
    const rem = parseFloat(getComputedStyle(document.documentElement).fontSize) || 16;
    const n = nivelCabecera(cabecera.getBoundingClientRect().width / rem);
    cabecera.dataset.pref = String(n);
    boton.hidden = n === 0;
    if (n === 2) boton.setAttribute("aria-label", "Preferencias");
    else boton.removeAttribute("aria-label");
  };
  if (typeof ResizeObserver !== "undefined") new ResizeObserver(medir).observe(cabecera);
  medir();
  return boton;
}
