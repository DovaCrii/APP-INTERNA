// D-15: el borde de los controles (--border-strong) contra --surface y --bg cumple ≥ 3:1 (WCAG 1.4.11) en claro, oscuro y oscuro automático.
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
function luminancia(hex: string): number {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255).map((c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}
const contraste = (a: string, b: string): number => {
  const [x, y] = [luminancia(a), luminancia(b)];
  return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05);
};
const claro = decl(cuerpo(":root"));
const oscuro = { ...claro, ...decl(cuerpo(':root[data-tema="oscuro"]')) };

describe("D-15: contraste del borde de controles y de la casilla marcada", () => {
  for (const [tema, t] of Object.entries({ claro, oscuro })) {
    it(`${tema}: --border-strong sobre --surface y --bg ≥ 3:1`, () => {
      expect(contraste(t["border-strong"], t["surface"])).toBeGreaterThanOrEqual(3);
      expect(contraste(t["border-strong"], t["bg"])).toBeGreaterThanOrEqual(3);
    });
    it(`${tema}: el visto (--on-primary) sobre la casilla marcada (--primary) ≥ 3:1`, () => {
      expect(contraste(t["on-primary"], t["primary"])).toBeGreaterThanOrEqual(3);
    });
  }
  it("control negativo: un borde suave (--border) NO llega a 3:1 sobre --surface en claro (la prueba discrimina)", () => {
    expect(contraste(claro["border"], claro["surface"])).toBeLessThan(3);
  });
});
