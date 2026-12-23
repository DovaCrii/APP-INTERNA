// Medidas del E2E de gestión: contraste de no texto, desborde horizontal y recorrido con Tab. Solo lectura del DOM (nada se escribe en el servidor).
import type { Page } from "@playwright/test";

export type RGB = [number, number, number];

export function parseColor(s: string): RGB {
  const n = (s.match(/-?[\d.]+/g) ?? []).map(Number);
  return [n[0], n[1], n[2]];
}
export function luminancia([r, g, b]: RGB): number {
  const f = (v: number) => {
    const x = v / 255;
    return x <= 0.04045 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4;
  };
  return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b);
}
export function razon(a: string, b: string): number {
  const [la, lb] = [luminancia(parseColor(a)), luminancia(parseColor(b))];
  return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05);
}

export interface ParNoTexto {
  que: string;
  fg: string;
  bg: string;
}

/** Pares (color del objeto, fondo efectivo) de objetos no textuales: franja achurada, bordes de control, bordes de región y cajetín. */
export function paresNoTexto(page: Page): Promise<ParNoTexto[]> {
  return page.evaluate(() => {
    const num = (s: string) => (s.match(/-?[\d.]+/g) ?? []).map(Number);
    const sobre = (f: number[], b: number[]) => {
      const a = f[3] ?? 1;
      return [f[0] * a + b[0] * (1 - a), f[1] * a + b[1] * (1 - a), f[2] * a + b[2] * (1 - a), 1];
    };
    const fondo = (e: Element | null): number[] => {
      if (!e) return [255, 255, 255, 1];
      const c = num(getComputedStyle(e).backgroundColor);
      return (c[3] ?? 1) >= 1 ? c : sobre(c, fondo(e.parentElement));
    };
    const css = (c: number[]) => `rgb(${Math.round(c[0])}, ${Math.round(c[1])}, ${Math.round(c[2])})`;
    const visible = (e: Element) => e.getClientRects().length > 0 && getComputedStyle(e).visibility !== "hidden";
    const nombre = (e: Element) => `${e.tagName.toLowerCase()}${e.id ? "#" + e.id : ""}${typeof e.className === "string" && e.className ? "." + e.className.split(" ")[0] : ""}`;
    const pares: { que: string; fg: string; bg: string }[] = [];
    // franja: el trazo del achurado es --aviso-fg
    const prueba = document.createElement("span");
    prueba.style.color = "var(--aviso-fg)";
    document.body.append(prueba);
    const aviso = css(num(getComputedStyle(prueba).color));
    prueba.remove();
    for (const e of document.querySelectorAll(".no-verificado")) {
      if (!visible(e) || getComputedStyle(e).backgroundImage === "none") continue;
      pares.push({ que: `franja ${nombre(e)}`, fg: aviso, bg: css(fondo(e.parentElement)) });
      // con fondos por estado (encargo 27) la franja también se lee contra el fondo del propio elemento
      pares.push({ que: `franja-propia ${nombre(e)}`, fg: aviso, bg: css(fondo(e)) });
    }
    for (const e of document.querySelectorAll("button:not([aria-disabled='true']):not(:disabled), select, input[type='text'], input[type='search']")) {
      if (!visible(e)) continue;
      pares.push({ que: `borde ${nombre(e)}`, fg: css(num(getComputedStyle(e).borderTopColor)), bg: css(fondo(e.parentElement)) });
    }
    for (const e of document.querySelectorAll(".tabla-region, .cajetin")) {
      if (!visible(e)) continue;
      pares.push({ que: `borde ${nombre(e)}`, fg: css(num(getComputedStyle(e).borderTopColor)), bg: css(fondo(e.parentElement)) });
    }
    return pares;
  });
}

export async function desborde(page: Page): Promise<{ scrollWidth: number; innerWidth: number }> {
  return page.evaluate(() => ({ scrollWidth: document.documentElement.scrollWidth, innerWidth: window.innerWidth }));
}

export interface Parada {
  etiqueta: string;
  outlinePx: number;
  outlineEstilo: string;
  outlineColor: string;
  fondo: string;
  visible: boolean;
  tapado: boolean;
}

/** Foco actual: etiqueta, anillo (ancho, estilo, color), fondo efectivo y si el centro del elemento está en pantalla y sin tapar. */
export function paradaActual(page: Page): Promise<Parada> {
  return page.evaluate(() => {
    const e = document.activeElement as HTMLElement;
    const num = (s: string) => (s.match(/-?[\d.]+/g) ?? []).map(Number);
    const fondo = (x: Element | null): number[] => {
      if (!x) return [255, 255, 255, 1];
      const c = num(getComputedStyle(x).backgroundColor);
      return (c[3] ?? 1) >= 1 ? c : fondo(x.parentElement);
    };
    const s = getComputedStyle(e);
    const r = e.getBoundingClientRect();
    const cx = Math.min(Math.max(r.left + r.width / 2, 0), window.innerWidth - 1);
    const cy = Math.min(Math.max(r.top + r.height / 2, 0), window.innerHeight - 1);
    const arriba = document.elementFromPoint(cx, cy);
    const bg = fondo(e.parentElement);
    return {
      etiqueta: e === document.body ? "BODY" : (e.getAttribute("aria-label") || e.textContent || e.tagName).replace(/\s+/g, " ").trim().slice(0, 40),
      outlinePx: parseFloat(s.outlineWidth),
      outlineEstilo: s.outlineStyle,
      outlineColor: s.outlineColor,
      fondo: `rgb(${Math.round(bg[0])}, ${Math.round(bg[1])}, ${Math.round(bg[2])})`,
      visible: r.bottom > 0 && r.right > 0 && r.top < window.innerHeight && r.left < window.innerWidth,
      tapado: !(arriba && (e.contains(arriba) || arriba.contains(e))),
    };
  });
}
