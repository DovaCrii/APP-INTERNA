// Íconos del visor v3 (T3): rejilla de 24 px, solo trazo, currentColor, sin colores literales, sin referencias externas ni scripts.
import { readdirSync, readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { ICONOS, NOMBRES_ICONO } from "../src/ui/iconos";

const CAD = ["caja-seccion", "rayos-x", "plano-a", "plano-h", "plano-v", "snap"] as const;

/** Reglas que debe cumplir todo SVG de ícono; devuelve las infracciones (vacío = válido). */
function infracciones(svg: string): string[] {
  const malas: string[] = [];
  if (!/viewBox="0 0 24 24"/.test(svg)) malas.push("viewBox distinto de 0 0 24 24");
  if (!/stroke="currentColor"/.test(svg)) malas.push("sin stroke=currentColor");
  if (!/fill="none"/.test(svg)) malas.push("sin fill=none en la raíz (solo trazo)");
  if (/#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(/.test(svg)) malas.push("color literal");
  if (/<script|\son[a-z]+=|href=|<image|<foreignObject|url\(/i.test(svg)) malas.push("contenido activo o referencia externa");
  const http = [...svg.matchAll(/https?:\/\/[^"'\s]+/g)].map((m) => m[0]).filter((u) => u !== "http://www.w3.org/2000/svg");
  if (http.length) malas.push(`URL externa: ${http[0]}`);
  return malas;
}

describe("íconos (T3)", () => {
  it("hay íconos de Tabler y los 6 propios, con nombre único", () => {
    expect(NOMBRES_ICONO.length).toBeGreaterThanOrEqual(60);
    expect(new Set(NOMBRES_ICONO).size).toBe(NOMBRES_ICONO.length);
    for (const c of CAD) expect(NOMBRES_ICONO, c).toContain(c);
  });
  it("cada ícono es un SVG válido de 24 px, solo trazo y currentColor", () => {
    for (const n of NOMBRES_ICONO) expect(infracciones(ICONOS[n]), n).toEqual([]);
  });
  it("los CAD propios coinciden con los archivos de src/ui/iconos/cad y no dibujan fuera de la rejilla", () => {
    const dir = resolve(import.meta.dirname, "../src/ui/iconos/cad");
    expect(readdirSync(dir).map((f) => f.replace(".svg", "")).sort()).toEqual([...CAD].sort());
    for (const c of CAD) {
      const svg = readFileSync(resolve(dir, `${c}.svg`), "utf-8");
      expect(svg, c).toBe(ICONOS[c]);
      for (const m of svg.matchAll(/ d="([^"]+)"/g)) {
        const nums = (m[1].match(/-?\d+(?:\.\d+)?/g) ?? []).map(Number);
        expect(nums.every((v) => Math.abs(v) <= 24), `${c}: coordenada fuera de 24`).toBe(true);
      }
    }
  });
  it("controles negativos: relleno, color literal, script y URL externa se detectan", () => {
    const base = ICONOS["snap"];
    expect(infracciones(base.replace('stroke="currentColor"', 'stroke="#ff0000"'))).not.toEqual([]);
    expect(infracciones(base.replace('fill="none"', 'fill="currentColor"'))).toContain("sin fill=none en la raíz (solo trazo)");
    expect(infracciones(base.replace("</svg>", "<script>1</script></svg>"))).toContain("contenido activo o referencia externa");
    expect(infracciones(base.replace("</svg>", '<path d="M0 0" fill="url(https://x.cdn/y)"/></svg>')).length).toBeGreaterThan(0);
    expect(infracciones(base.replace('viewBox="0 0 24 24"', 'viewBox="0 0 16 16"'))).toContain("viewBox distinto de 0 0 24 24");
  });
  it("sin paquete de fuente de íconos: solo SVG en línea", () => {
    const pkg = JSON.parse(readFileSync(resolve(import.meta.dirname, "../package.json"), "utf-8"));
    const dev = Object.keys(pkg.devDependencies);
    expect(dev).toContain("@tabler/icons");
    expect(dev.filter((d) => /webfont|icons-react|icons-vue|font-awesome/i.test(d))).toEqual([]);
  });
});
