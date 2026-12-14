// Tokens tipográficos (v3 T-t1, anexo de la ficha): rem, mínimo 0,75 rem, html sin font-size, pesos 400/600 (700 solo la marca),
// sin versalitas ni cursiva, font-synthesis: none. El validador se prueba con CSS malo (controles negativos).
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

const DIR = resolve(import.meta.dirname, "../src/ui");
const sinComentarios = (s: string) => s.replace(/\/\*[\s\S]*?\*\//g, "");
const tokens = sinComentarios(readFileSync(resolve(DIR, "tokens.css"), "utf-8"));
const estilos = sinComentarios(readFileSync(resolve(DIR, "estilos.css"), "utf-8"));

interface Regla {
  selector: string;
  cuerpo: string;
}

/** Reglas planas `selector { cuerpo }` (los @media se aplanan: sirve porque ninguna regla de tipografía vive dentro de ellos con llaves anidadas propias). */
function reglas(css: string): Regla[] {
  const out: Regla[] = [];
  const re = /([^{}]+)\{([^{}]*)\}/g;
  for (const m of css.matchAll(re)) out.push({ selector: m[1].trim().replace(/^@media[^{]*\{\s*/, ""), cuerpo: m[2] });
  return out;
}

/** Devuelve las infracciones de tipografía de un par (tokens.css, estilos.css). Vacío = cumple. */
export function validarTipografia(tokensCss: string, estilosCss: string): string[] {
  const malas: string[] = [];
  for (const m of tokensCss.matchAll(/--fs-(\d+)\s*:\s*([^;]+);/g)) {
    const v = m[2].trim();
    const rem = /^([\d.]+)rem$/.exec(v);
    if (!rem) malas.push(`--fs-${m[1]}: «${v}» no está en rem`);
    else if (parseFloat(rem[1]) < 0.75) malas.push(`--fs-${m[1]}: ${v} < 0,75 rem`);
  }
  const rs = reglas(estilosCss);
  for (const r of rs.filter((x) => /^html\b/.test(x.selector))) if (/font-size|font\s*:/.test(r.cuerpo)) malas.push(`html declara tamaño de fuente (${r.selector})`);
  for (const r of rs) {
    for (const m of r.cuerpo.matchAll(/font-weight\s*:\s*([^;]+);?/g)) {
      const p = m[1].trim();
      if (p === "400" || p === "600" || p === "normal" || p === "inherit") continue;
      if (p === "700" && /\.marca\b/.test(r.selector)) continue;
      malas.push(`${r.selector}: font-weight ${p} (solo 400/600; 700 solo .marca)`);
    }
    for (const m of r.cuerpo.matchAll(/font-size\s*:\s*([^;]+);?/g)) {
      const v = m[1].trim();
      if (!/^var\(--fs-\d+\)$|^inherit$/.test(v) && !/^[\d.]+rem$/.test(v)) malas.push(`${r.selector}: font-size ${v} (usar var(--fs-*) o rem)`);
      const rem = /^([\d.]+)rem$/.exec(v);
      if (rem && parseFloat(rem[1]) < 0.75) malas.push(`${r.selector}: font-size ${v} < 0,75 rem`);
    }
    if (/font-style\s*:\s*(italic|oblique)/.test(r.cuerpo)) malas.push(`${r.selector}: cursiva`);
    if (/small-caps|font-variant-caps|font-variant\s*:[^;]*caps/.test(r.cuerpo)) malas.push(`${r.selector}: versalitas`);
  }
  const cuerpo = rs.find((x) => /^body$/.test(x.selector));
  if (!cuerpo || !/font-synthesis\s*:\s*none/.test(cuerpo.cuerpo)) malas.push("body sin font-synthesis: none");
  return malas;
}

describe("tipografía v3 (T-t1)", () => {
  it("los tokens y estilos reales cumplen todas las reglas", () => expect(validarTipografia(tokens, estilos)).toEqual([]));
  it("escala en rem: 12/13/14/16/20/24/32 px equivalen a 0,75 … 2 rem y la raíz queda libre", () => {
    const fs = Object.fromEntries([...tokens.matchAll(/--fs-(\d+)\s*:\s*([\d.]+)rem;/g)].map((m) => [m[1], parseFloat(m[2]) * 16]));
    expect(fs).toEqual({ "12": 12, "13": 13, "14": 14, "16": 16, "20": 20, "24": 24, "32": 32 });
    expect(reglas(estilos).filter((r) => /^html\b/.test(r.selector)).every((r) => !/font/.test(r.cuerpo))).toBe(true);
  });
  it("las alturas de región están en rem y no en px", () => {
    for (const k of ["h-titulo", "h-tabs-cinta", "h-banda", "h-estado", "h-fila", "control-h"]) expect(tokens, k).toMatch(new RegExp(`--${k}\\s*:\\s*[\\d.]+rem;`));
  });

  describe("controles negativos del validador", () => {
    const base = 'body { font-synthesis: none; font: var(--fs-13)/1.4 x; }';
    const tok = "--fs-12: 0.75rem;";
    it("un --fs en px se rechaza", () => expect(validarTipografia("--fs-12: 12px;", base).join()).toMatch(/no está en rem/));
    it("un --fs < 0,75 rem se rechaza (11 px = 0,6875 rem)", () => expect(validarTipografia("--fs-11: 0.6875rem;", base).join()).toMatch(/< 0,75 rem/));
    it("html con font-size o font se rechaza", () => {
      expect(validarTipografia(tok, `html { font-size: 13px; } ${base}`).join()).toMatch(/html declara/);
      expect(validarTipografia(tok, `html, body { font: 13px/1 x; } ${base}`).join()).toMatch(/html declara/);
    });
    it("peso 500 o 700 fuera de la marca se rechaza; 700 en .marca pasa", () => {
      expect(validarTipografia(tok, `${base} .a { font-weight: 500; }`).join()).toMatch(/font-weight 500/);
      expect(validarTipografia(tok, `${base} .b { font-weight: 700; }`).join()).toMatch(/font-weight 700/);
      expect(validarTipografia(tok, `${base} .marca { font-weight: 700; }`)).toEqual([]);
    });
    it("cursiva y versalitas se rechazan", () => {
      expect(validarTipografia(tok, `${base} .a { font-style: italic; }`).join()).toMatch(/cursiva/);
      expect(validarTipografia(tok, `${base} .a { font-variant: small-caps; }`).join()).toMatch(/versalitas/);
      expect(validarTipografia(tok, `${base} .a { font-variant-caps: all-small-caps; }`).join()).toMatch(/versalitas/);
    });
    it("font-size en px o bajo 0,75 rem dentro de una regla se rechaza", () => {
      expect(validarTipografia(tok, `${base} .a { font-size: 11px; }`).join()).toMatch(/font-size 11px/);
      expect(validarTipografia(tok, `${base} .a { font-size: 0.6rem; }`).join()).toMatch(/< 0,75 rem/);
    });
    it("sin font-synthesis: none en body se rechaza", () => expect(validarTipografia(tok, "body { font: 13px x; }").join()).toMatch(/font-synthesis/));
  });
});
