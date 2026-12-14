// Visor v3 T-t7: la paleta categórica se mantiene distinguible bajo protanopía y deuteranopía simuladas (Machado, Oliveira y Fernandes 2009,
// severidad 1,0), con ΔE76 (CIELAB, D65) mínimo FIXTURE entre todos los pares, incluido «sin dato». No afirma aptitud para daltónicos:
// mide una distancia de color simulada y el patrón/etiqueta/conteo de la leyenda sostienen el significado.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

/** FIXTURE: umbral mínimo de ΔE76 entre pares de categorías (decisión de la ficha v3, pendiente de validación del usuario). */
const DELTA_E_MIN = 10;

const css = readFileSync(resolve(import.meta.dirname, "../src/ui/tokens.css"), "utf-8").replace(/\/\*[\s\S]*?\*\//g, "");
const raiz = css.slice(css.indexOf(":root {"), css.indexOf("}", css.indexOf(":root {")));
const tok = (k: string): string => raiz.match(new RegExp(`--${k}:\\s*(#[0-9a-fA-F]{6})`))![1].toLowerCase();

const lin = (v: number) => ((v /= 255) <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4);
const rgbLin = (h: string): [number, number, number] => [1, 3, 5].map((i) => lin(parseInt(h.slice(i, i + 2), 16))) as [number, number, number];

// Matrices de Machado 2009 (severidad 1,0), sobre RGB lineal.
const MACHADO = {
  protan: [[0.152286, 1.052583, -0.204868], [0.114503, 0.786281, 0.099216], [-0.003882, -0.048116, 1.051998]],
  deutan: [[0.367322, 0.860646, -0.227968], [0.280085, 0.672501, 0.047413], [-0.01182, 0.04294, 0.968881]],
} as const;
type Vision = "normal" | keyof typeof MACHADO;

function simular(h: string, v: Vision): [number, number, number] {
  const c = rgbLin(h);
  if (v === "normal") return c;
  return MACHADO[v].map((f) => Math.min(1, Math.max(0, f[0] * c[0] + f[1] * c[1] + f[2] * c[2]))) as [number, number, number];
}

function lab([r, g, b]: [number, number, number]): [number, number, number] {
  const X = (0.4124 * r + 0.3576 * g + 0.1805 * b) / 0.95047;
  const Y = 0.2126 * r + 0.7152 * g + 0.0722 * b;
  const Z = (0.0193 * r + 0.1192 * g + 0.9505 * b) / 1.08883;
  const f = (t: number) => (t > 216 / 24389 ? Math.cbrt(t) : ((24389 / 27) * t + 16) / 116);
  const [fx, fy, fz] = [f(X), f(Y), f(Z)];
  return [116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz)];
}

export function deltaE76(a: string, b: string, v: Vision): number {
  const [p, q] = [lab(simular(a, v)), lab(simular(b, v))];
  return Math.hypot(p[0] - q[0], p[1] - q[1], p[2] - q[2]);
}

function minimo(paleta: string[], v: Vision): { d: number; par: [string, string] } {
  let m = { d: Infinity, par: ["", ""] as [string, string] };
  for (let i = 0; i < paleta.length; i++) for (let j = i + 1; j < paleta.length; j++) {
    const d = deltaE76(paleta[i], paleta[j], v);
    if (d < m.d) m = { d, par: [paleta[i], paleta[j]] };
  }
  return m;
}

const lum = (h: string) => { const [r, g, b] = rgbLin(h); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
const contraste = (a: string, b: string) => (Math.max(lum(a), lum(b)) + 0.05) / (Math.min(lum(a), lum(b)) + 0.05);

const CATEGORIAS = Array.from({ length: 8 }, (_, i) => tok(`cat-${i + 1}`));
const PALETA = [...CATEGORIAS, tok("cat-sin-dato")];

/** Okabe y Ito (2008): naranja, celeste, verde, amarillo, azul, bermellón, púrpura rojizo. Referencia de matiz. */
const OKABE_ITO = ["#e69f00", "#56b4e9", "#009e73", "#f0e442", "#0072b2", "#d55e00", "#cc79a7"];

function matiz(h: string): number {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16) / 255);
  const [mx, mn] = [Math.max(r, g, b), Math.min(r, g, b)];
  const d = mx - mn;
  const t = mx === r ? ((g - b) / d) % 6 : mx === g ? (b - r) / d + 2 : (r - g) / d + 4;
  return (t * 60 + 360) % 360;
}

describe("encargo 10 T-t7: paleta categórica y daltonismo simulado", () => {
  for (const v of ["normal", "protan", "deutan"] as const) {
    it(`ΔE76 mínimo entre los 8 colores y «sin dato» >= ${DELTA_E_MIN} (${v})`, () => {
      const m = minimo(PALETA, v);
      expect(m.d, `${m.par.join(" / ")}`).toBeGreaterThanOrEqual(DELTA_E_MIN);
    });
  }
  it("cada color conserva el matiz (±20°) de su referencia Okabe-Ito; el 8.º es la pizarra neutra que sustituye al negro", () => {
    OKABE_ITO.forEach((ref, i) => {
      const d = Math.abs(matiz(CATEGORIAS[i]) - matiz(ref));
      expect(Math.min(d, 360 - d), `cat-${i + 1} ${CATEGORIAS[i]} vs ${ref}`).toBeLessThanOrEqual(20);
    });
  });
  it("sigue cumpliendo 3:1 contra el lienzo de escena y las superficies claras (ventana de luminancia)", () => {
    for (const c of CATEGORIAS) for (const f of ["lienzo-escena", "surface-2", "surface"]) expect(contraste(c, tok(f)), `${c} sobre ${f}`).toBeGreaterThanOrEqual(3);
  });

  // Controles negativos: el mismo validador debe rechazar paletas malas.
  it("negativo: la paleta anterior al encargo 10 NO cumple el umbral (el validador detecta el defecto)", () => {
    const anterior = ["#2f76da", "#b66116", "#288a41", "#c84197", "#8a790f", "#1c827f", "#905ec9", "#d1473d", "#72787e"];
    const peor = Math.min(minimo(anterior, "protan").d, minimo(anterior, "deutan").d);
    expect(peor).toBeLessThan(DELTA_E_MIN);
  });
  it("negativo: rojo y verde de igual luminancia (#a04000 / #3b7f00) se confunden bajo protan/deutan", () => {
    expect(Math.min(deltaE76("#a04000", "#3b7f00", "protan"), deltaE76("#a04000", "#3b7f00", "deutan"))).toBeLessThan(DELTA_E_MIN);
  });
  it("negativo: dos colores idénticos dan ΔE 0 y el mínimo de una paleta con un duplicado es 0", () => {
    expect(deltaE76("#007dc2", "#007dc2", "normal")).toBe(0);
    expect(minimo([...CATEGORIAS, CATEGORIAS[0]], "normal").d).toBe(0);
  });
  it("control de la fórmula: blanco contra negro en CIELAB ≈ 100", () => {
    expect(deltaE76("#ffffff", "#000000", "normal")).toBeCloseTo(100, 0);
  });
});
