// Contraste WCAG 2.2 sobre tokens.css (ESPEC UX/UI v01 §2 y §9): texto >= 4,5 y no texto >= 3, en tema claro y oscuro.
import { readdirSync, readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

const DIR = resolve(import.meta.dirname, "../src/ui");
const quitarComentarios = (s: string) => s.replace(/\/\*[\s\S]*?\*\//g, "");
const tokensCss = quitarComentarios(readFileSync(resolve(DIR, "tokens.css"), "utf-8"));
const estilosCss = quitarComentarios(readFileSync(resolve(DIR, "estilos.css"), "utf-8"));

type Tokens = Record<string, string>;

/** Cuerpo del bloque `{ … }` que sigue a un selector exacto (sin llaves anidadas). */
function cuerpo(css: string, selector: string): string {
  const i = css.indexOf(selector + " {");
  if (i < 0) throw new Error(`no existe el bloque ${selector}`);
  const ini = css.indexOf("{", i) + 1;
  return css.slice(ini, css.indexOf("}", ini));
}

function declaraciones(body: string): Tokens {
  const out: Tokens = {};
  for (const m of body.matchAll(/--([\w-]+)\s*:\s*([^;]+);/g)) out[m[1]] = m[2].trim();
  return out;
}

const bloqueClaro = declaraciones(cuerpo(tokensCss, ":root"));
const bloqueOscuroMedia = declaraciones(cuerpo(tokensCss, ':root:not([data-tema="claro"])'));
const bloqueOscuroManual = declaraciones(cuerpo(tokensCss, ':root[data-tema="oscuro"]'));
const TEMAS: Record<string, Tokens> = {
  claro: bloqueClaro,
  oscuro: { ...bloqueClaro, ...bloqueOscuroManual },
};

/** Valor de un token; si es un alias ar(--otro) lo resuelve (los alias solo se usan dentro del mismo tema). */
function valor(t: Tokens, k: string): string {
  let v = t[k];
  for (let i = 0; i < 5 && v !== undefined && v.startsWith("var(--"); i++) v = t[v.slice(6, -1)];
  return v;
}

function rgb(hex: string): [number, number, number] {
  let h = hex.trim().replace("#", "");
  if (!/^[0-9a-fA-F]{3}$|^[0-9a-fA-F]{6}$/.test(h)) throw new Error(`no es un color hex: ${hex}`);
  if (h.length === 3) h = [...h].map((c) => c + c).join("");
  return [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16)) as [number, number, number];
}

function luminancia(hex: string): number {
  const [r, g, b] = rgb(hex).map((v) => {
    const c = v / 255;
    return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

export function contraste(a: string, b: string): number {
  const [la, lb] = [luminancia(a), luminancia(b)];
  return (Math.max(la, lb) + 0.05) / (Math.min(la, lb) + 0.05);
}

const SUPERFICIES = ["bg", "surface", "surface-2"];
// Encargo 10 (visor v3): superficies nuevas donde se escribe texto (cabeceras de dock/tabla, hover, selección, filas alternas).
const SUPERFICIES_V3 = ["surface-3", "hover-bg", "sel-bg", "zebra"];
const TEXTO: Array<[string, string]> = [
  ...SUPERFICIES.flatMap((s): Array<[string, string]> => [["text", s], ["text-muted", s], ["text-subtle", s]]),
  ...SUPERFICIES_V3.flatMap((s): Array<[string, string]> => [["text", s], ["text-muted", s]]),
  ["on-header", "header"],
  ["on-header-muted", "header"],
  ["tooltip-fg", "tooltip-bg"],
  ["on-primary", "primary"],
  ["primary", "surface"],
  ["primary", "surface-2"],
  ["accent-text", "surface"],
  ...["error", "aviso", "ok", "info"].map((e): [string, string] => [`${e}-fg`, `${e}-bg`]),
];
// Encargo 9: colores de datos (coloreo, comparación C1) y de la caja de sección: no texto >= 3:1 contra el lienzo 3D
// (--lienzo-escena fijo y --lienzo de cada tema) y contra las superficies donde aparecen como muestra de la leyenda.
const DATOS = [...Array.from({ length: 8 }, (_, i) => `cat-${i + 1}`), "cat-sin-dato", "cmp-agregado", "cmp-quitado", "cmp-desplazado", "cmp-modificado", "cmp-sin-cambio", "escena-corte"];
const NO_TEXTO: Array<[string, string]> = [
  ...SUPERFICIES.flatMap((s): Array<[string, string]> => [["border-strong", s], ["focus", s]]),
  ["carga-barra", "header"],
  ...["surface", "surface-2", "surface-3", "sel-bg"].flatMap((s): Array<[string, string]> => [["sel-borde", s], ["tab-activa", s], ["divisor-activo", s]]),
  ["border-strong", "surface-3"],
  ["deshabilitado-fg", "surface"],
  ...DATOS.flatMap((d): Array<[string, string]> => [[d, "lienzo-escena"], [d, "lienzo"], ...SUPERFICIES.map((s): [string, string] => [d, s])]),
];

describe("fórmula WCAG 2.2: controles negativos", () => {
  it("negro sobre blanco = 21 ± 0,01", () => expect(Math.abs(contraste("#000000", "#ffffff") - 21)).toBeLessThan(0.01));
  it("color contra sí mismo = 1", () => expect(contraste("#1f6fa8", "#1f6fa8")).toBeCloseTo(1, 10));
  it("#58B7E6 sobre #FFF no llega a 4,5 (ESPEC: 2,25)", () => expect(contraste("#58b7e6", "#ffffff")).toBeLessThan(4.5));
  it("#2A9D8F sobre #FFF no llega a 4,5 (ESPEC: 3,32)", () => expect(contraste("#2a9d8f", "#ffffff")).toBeLessThan(4.5));
  it("encargo 10, negativo: un par a 2,85:1 (#999 sobre #FFF) falla el umbral de texto y el de no texto", () => {
    const c = contraste("#999999", "#ffffff");
    expect(c).toBeGreaterThan(2.8);
    expect(c).toBeLessThan(2.9);
    expect(c >= 3).toBe(false);
    expect(c >= 4.5).toBe(false);
  });
  it("#FFF sobre #58B7E6 no llega a 4,5 (defecto del botón activo en oscuro)", () => expect(contraste("#ffffff", "#58b7e6")).toBeLessThan(4.5));
  it("valores de la ESPEC: #FFF sobre header claro = 11,01 y texto claro = 14,44", () => {
    expect(contraste("#ffffff", "#0b3d6e")).toBeCloseTo(11.01, 1);
    expect(contraste("#1a2b3c", "#ffffff")).toBeCloseTo(14.44, 1);
  });
});

describe("tokens.css: estructura", () => {
  it("los dos bloques oscuros son idénticos y no están vacíos", () => {
    expect(Object.keys(bloqueOscuroMedia).length).toBeGreaterThan(10);
    expect(bloqueOscuroMedia).toEqual(bloqueOscuroManual);
  });
  it("todo token usado en los pares existe en ambos temas", () => {
    for (const [nombre, t] of Object.entries(TEMAS)) {
      for (const k of [...TEXTO, ...NO_TEXTO].flat()) expect(valor(t, k), `${nombre}: --${k}`).toBeDefined();
    }
  });
  it("estilos.css no contiene literales de color (solo var(--…))", () => {
    expect(estilosCss.match(/#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(/g)).toBeNull();
  });
  it("valores de la ESPEC no se tocan: header, primary, border-strong, text", () => {
    expect([bloqueClaro.header, bloqueClaro.primary, bloqueClaro["border-strong"], bloqueClaro.text]).toEqual(["#0b3d6e", "#1f6fa8", "#6b7c8f", "#1a2b3c"]);
    expect([bloqueOscuroManual.header, bloqueOscuroManual.primary, bloqueOscuroManual["border-strong"], bloqueOscuroManual.text]).toEqual(["#0b2f57", "#58b7e6", "#6f89a3", "#e6edf3"]);
  });
});

for (const [tema, t] of Object.entries(TEMAS)) {
  describe(`contraste, tema ${tema}`, () => {
    for (const [fg, bg] of TEXTO) {
      it(`texto --${fg} sobre --${bg} >= 4,5`, () => expect(contraste(valor(t, fg), valor(t, bg))).toBeGreaterThanOrEqual(4.5));
    }
    for (const [fg, bg] of NO_TEXTO) {
      it(`no texto --${fg} sobre --${bg} >= 3`, () => expect(contraste(valor(t, fg), valor(t, bg))).toBeGreaterThanOrEqual(3));
    }
  });
}

describe("encargo 9: tokens de datos", () => {
  it("las 8 categorías son distintas entre sí y de «sin dato»", () => {
    const v = [...Array.from({ length: 8 }, (_, i) => bloqueClaro[`cat-${i + 1}`]), bloqueClaro["cat-sin-dato"]];
    expect(new Set(v).size).toBe(9);
  });
  it("los colores de datos son iguales en ambos temas (el lienzo 3D no cambia con el tema)", () => {
    for (const d of DATOS) expect(TEMAS.oscuro[d], d).toBe(TEMAS.claro[d]);
  });
  it("control negativo: un gris medio cualquiera (#808080) no pasa 3:1 contra el lienzo oscuro y el claro a la vez", () => {
    const pasa = contraste("#808080", bloqueClaro["lienzo-escena"]) >= 3 && contraste("#808080", bloqueOscuroManual.lienzo) >= 3;
    expect(pasa).toBe(false);
  });
  it("tokens de overlay de la escena existen (antes eran literales 0x… en app.ts)", () => {
    for (const k of ["escena-resalte", "escena-medicion", "escena-boceto-activo", "escena-corte", "lienzo-escena"]) expect(bloqueClaro[k], k).toMatch(/^#[0-9a-f]{6}$/);
  });
});

describe("encargo 9: tokens.css es el único archivo con literales de color", () => {
  // Excepciones heredadas de antes del encargo 9 (no se tocan aquí): ViewCube dibujado en canvas 2D y luces de la escena.
  const HEREDADOS = new Set(["nav/viewcube.ts", "scene/escena.ts"]);
  const raiz = resolve(import.meta.dirname, "../src");
  const archivos = (d: string): string[] =>
    readdirSync(d, { withFileTypes: true }).flatMap((e) => (e.isDirectory() ? archivos(resolve(d, e.name)) : e.name.endsWith(".ts") ? [resolve(d, e.name)] : []));
  it("ningún .ts de src (salvo los heredados) tiene literales hex, rgb() o 0xRRGGBB", () => {
    const malos: string[] = [];
    for (const f of archivos(raiz)) {
      const rel = f.slice(raiz.length + 1).replace(/\\/g, "/");
      if (HEREDADOS.has(rel)) continue;
      const t = readFileSync(f, "utf-8").replace(/\/\*[\s\S]*?\*\//g, "").replace(/\/\/.*$/gm, "");
      if (/0x[0-9a-fA-F]{6}\b|["'`]#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bhsla?\(/.test(t)) malos.push(rel);
    }
    expect(malos).toEqual([]);
  });
  it("control negativo: el detector sí ve un literal", () => {
    expect(/0x[0-9a-fA-F]{6}\b|["'`]#[0-9a-fA-F]{3,8}\b/.test('new THREE.Color(0xff8a00)')).toBe(true);
    expect(/0x[0-9a-fA-F]{6}\b|["'`]#[0-9a-fA-F]{3,8}\b/.test('color: "#888888"')).toBe(true);
  });
});
