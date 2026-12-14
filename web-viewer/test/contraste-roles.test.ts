// Matriz de contraste por rol y tema (v3 T-t2). Fórmula WCAG 2.x SIN redondeo. Cada rol de texto declara las superficies donde se permite (≥4,5)
// y las que quedan PROHIBIDAS (el test comprueba que siguen por debajo de 4,5, para que la lista no mienta). Jerarquía: text > muted > subtle ≥ 4,5.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

const css = readFileSync(resolve(import.meta.dirname, "../src/ui/tokens.css"), "utf-8").replace(/\/\*[\s\S]*?\*\//g, "");
const cuerpo = (sel: string): string => {
  const i = css.indexOf(sel + " {");
  const ini = css.indexOf("{", i) + 1;
  return css.slice(ini, css.indexOf("}", ini));
};
const decl = (b: string): Record<string, string> => Object.fromEntries([...b.matchAll(/--([\w-]+)\s*:\s*([^;]+);/g)].map((m) => [m[1], m[2].trim()]));
const claro = decl(cuerpo(":root"));
const TEMAS: Record<string, Record<string, string>> = { claro, oscuro: { ...claro, ...decl(cuerpo(':root[data-tema="oscuro"]')) } };

function luminancia(hex: string): number {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255).map((c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}
export const contraste = (a: string, b: string): number => {
  const [x, y] = [luminancia(a), luminancia(b)];
  return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05);
};

const SUPERFICIES = ["bg", "surface", "surface-2", "surface-3", "hover-bg", "sel-bg", "zebra"] as const;

/** Rol de texto → superficies permitidas. Las demás (de SUPERFICIES) quedan PROHIBIDAS para ese rol. */
const PERMITIDAS: Record<string, readonly string[]> = {
  text: SUPERFICIES,
  "text-muted": SUPERFICIES,
  "text-subtle": SUPERFICIES,
  primary: ["bg", "surface", "surface-2", "hover-bg", "zebra"], // enlaces y pestañas con texto: no sobre cabeceras ni selección
  "accent-text": ["bg", "surface"], // 4,35 sobre surface-2 y 4,40 sobre hover-bg en claro: solo sobre bg y surface
  "error-fg": [], // los colores de estado van solo sobre su fondo --*-bg (ver el test de estados)
  "aviso-fg": [],
  "ok-fg": [],
  "info-fg": [],
};

/** Pares que la ficha nombra como PROHIBIDOS (tema claro), con su razón medida. */
const PROHIBIDOS_FICHA: Array<{ fg: string; bg: string; tema: string; ratio: number }> = [
  { fg: "accent-text", bg: "surface-2", tema: "claro", ratio: 4.35 },
  { fg: "accent", bg: "surface-2", tema: "claro", ratio: 2.98 },
];

for (const [tema, t] of Object.entries(TEMAS)) {
  describe(`matriz de contraste, tema ${tema}`, () => {
    for (const [rol, ok] of Object.entries(PERMITIDAS)) {
      for (const s of ok) it(`${rol} sobre ${s} ≥ 4,5 (permitido)`, () => expect(contraste(t[rol], t[s])).toBeGreaterThanOrEqual(4.5));
    }
    it("jerarquía de texto: text > text-muted > text-subtle ≥ 4,5 en cada superficie", () => {
      for (const s of SUPERFICIES) {
        const [a, b, c] = ["text", "text-muted", "text-subtle"].map((r) => contraste(t[r], t[s]));
        expect(a, `${s}: text > muted`).toBeGreaterThan(b);
        expect(b, `${s}: muted > subtle`).toBeGreaterThan(c);
        expect(c, `${s}: subtle ≥ 4,5`).toBeGreaterThanOrEqual(4.5);
      }
    });
    it("colores de estado sobre su fondo de estado ≥ 4,5 (error, aviso, ok, info)", () => {
      for (const e of ["error", "aviso", "ok", "info"]) expect(contraste(t[`${e}-fg`], t[`${e}-bg`]), e).toBeGreaterThanOrEqual(4.5);
    });
    it("on-header y on-header-muted sobre --header ≥ 4,5 y el segundo es el más tenue", () => {
      expect(contraste(t["on-header"], t.header)).toBeGreaterThanOrEqual(4.5);
      expect(contraste(t["on-header-muted"], t.header)).toBeGreaterThanOrEqual(4.5);
      expect(contraste(t["on-header"], t.header)).toBeGreaterThan(contraste(t["on-header-muted"], t.header));
    });
    it("los pares PROHIBIDOS de la ficha siguen bajo 4,5 con la razón documentada (±0,01)", () => {
      for (const p of PROHIBIDOS_FICHA.filter((x) => x.tema === tema)) {
        const r = contraste(t[p.fg], t[p.bg]);
        expect(r, `${p.fg} sobre ${p.bg}`).toBeLessThan(4.5);
        expect(Math.abs(r - p.ratio), `${p.fg} sobre ${p.bg}: ${r.toFixed(2)}`).toBeLessThan(0.01);
      }
    });
    it("--accent (relleno) nunca es texto: bajo 4,5 sobre las superficies de lectura en claro", () => {
      if (tema === "claro") for (const s of ["bg", "surface", "surface-2"]) expect(contraste(t.accent, t[s]), s).toBeLessThan(4.5);
    });
  });
}

describe("fórmula sin redondeo (negativos exigidos por la ficha)", () => {
  it("#777777 sobre #FFFFFF = 4,478: falla aunque se lea «4,48»", () => {
    const r = contraste("#777777", "#ffffff");
    expect(r).toBeCloseTo(4.478, 3);
    expect(r >= 4.5).toBe(false);
  });
  it("#767676 sobre #FFFFFF = 4,542: pasa", () => {
    const r = contraste("#767676", "#ffffff");
    expect(r).toBeCloseTo(4.542, 3);
    expect(r >= 4.5).toBe(true);
  });
  it("redondear a 1 decimal (4,5) haría pasar un par que no cumple: el test usa el valor exacto", () => {
    const r = contraste("#777777", "#ffffff");
    expect(Math.round(r * 10) / 10 >= 4.5).toBe(true); // el error que se evita
    expect(r >= 4.5).toBe(false);
  });
  it("negativo de la matriz: un rol con texto prohibido (#999 sobre blanco = 2,85) no cumpliría la permitida", () => {
    expect(contraste("#999999", "#ffffff") >= 4.5).toBe(false);
  });
});
