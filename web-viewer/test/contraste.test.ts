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
  it("valores D2 aprobados (ADR 0046): header, primary, border-strong, text", () => {
    expect([bloqueClaro.header, bloqueClaro.primary, bloqueClaro["border-strong"], bloqueClaro.text]).toEqual(["#14293d", "#155a8f", "#566475", "#0e1721"]);
    expect([bloqueOscuroManual.header, bloqueOscuroManual.primary, bloqueOscuroManual["border-strong"], bloqueOscuroManual.text]).toEqual(["#16324a", "#7fc4f2", "#8e9dad", "#f2f5f8"]);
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

// Encargo 28 (D2): umbrales propios de la paleta aprobada.
const LECTURA = ["bg", "surface", "surface-2", "surface-3", "sel-bg"];
const TINTAS = ["text", "text-muted", "text-subtle", "error-fg", "aviso-fg", "ok-fg", "info-fg", "accent-text"];
function problemasD2(t: Tokens): string[] {
  const malos: string[] = [];
  const exigir = (a: string, b: string, minimo: number) => {
    const c = contraste(valor(t, a), valor(t, b));
    if (c < minimo) malos.push(`--${a} sobre --${b}: ${c.toFixed(2)} < ${minimo}`);
  };
  for (const s of LECTURA) for (const f of TINTAS) exigir(f, s, 4.5);
  for (const s of ["surface", "surface-3"]) exigir("text-muted", s, 7);
  for (const s of LECTURA) exigir("border-strong", s, 3);
  exigir("border-panel", "surface", 3);
  exigir("surface", "bg", 1.15);
  exigir("surface", "surface-3", 1.3);
  return malos;
}

describe("encargo 28: paleta D2", () => {
  for (const [tema, t] of Object.entries(TEMAS)) it(`cumple texto, bordes y separación de paneles (${tema})`, () => expect(problemasD2(t)).toEqual([]));
  it("negativos: #808080 como texto, --accent-text #1a7568 y --border-strong #a0aab5 en claro fallan", () => {
    expect(problemasD2({ ...TEMAS.claro, text: "#808080" }).join()).toMatch(/--text sobre/);
    expect(problemasD2({ ...TEMAS.claro, "accent-text": "#1a7568" }).join()).toMatch(/--accent-text sobre/);
    expect(problemasD2({ ...TEMAS.claro, "border-strong": "#a0aab5" }).join()).toMatch(/--border-strong sobre/);
  });
  it("negativo: alterar un solo bloque oscuro se detecta", () => {
    expect({ ...bloqueOscuroMedia, surface: "#1a222c" }).not.toEqual(bloqueOscuroManual);
  });
});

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
  // v3: sin excepciones (el ViewCube y las luces de la escena leen sus colores de tokens.css).
  const raiz = resolve(import.meta.dirname, "../src");
  const archivos = (d: string): string[] =>
    readdirSync(d, { withFileTypes: true }).flatMap((e) => (e.isDirectory() ? archivos(resolve(d, e.name)) : e.name.endsWith(".ts") ? [resolve(d, e.name)] : []));
  it("ningún .ts de src tiene literales hex, rgb() o 0xRRGGBB", () => {
    const malos: string[] = [];
    for (const f of archivos(raiz)) {
      const rel = f.slice(raiz.length + 1).replace(/\\/g, "/");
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

// Encargo 28, variante A «chasis tinta» (ADR 0046, enmienda 2026-12-23): superficies propias de gestión; el visor sigue en D2.
// Los mínimos son propuestas de diseño de Opus, no exigencias de WCAG.
const DE_GESTION = ["bg", "surface", "surface-2", "zebra", "surface-3", "hover-bg", "divisor", "border-panel", "text-muted"];
const gestion = (t: Tokens): Tokens => ({ ...t, ...Object.fromEntries(DE_GESTION.map((k) => [k, valor(t, `gestion-${k}`)])) });

/** L* de CIELAB a partir de la luminancia relativa. */
const claridad = (hex: string) => {
  const y = luminancia(hex);
  return y > 216 / 24389 ? 116 * Math.cbrt(y) - 16 : (24389 / 27) * y;
};

type Roles = Record<"fondo" | "panel" | "barra" | "franja" | "tabla" | "alterna" | "divisor", string>;
const rolesA = (t: Tokens): Roles => {
  const g = gestion(t);
  return { fondo: g.bg, panel: g.surface, barra: g["gestion-chasis"], franja: g["surface-3"], tabla: g["gestion-thead"], alterna: g.zebra, divisor: g.divisor };
};
/** Los mismos roles como los pintaba D2. */
const rolesD2 = (t: Tokens): Roles => ({ fondo: t.bg, panel: t.surface, barra: t["surface-3"], franja: t["surface-2"], tabla: t["surface-3"], alterna: t.zebra, divisor: t.divisor });

function problemasSuperficies(r: Roles, barraFondo: number): string[] {
  const malos: string[] = [];
  const exigir = (nombre: string, medida: number, minimo: number) => {
    if (medida < minimo) malos.push(`${nombre}: ${medida.toFixed(2)} < ${minimo}`);
  };
  exigir("panel/fondo", contraste(r.panel, r.fondo), 1.3);
  exigir("panel/fondo ΔL*", Math.abs(claridad(r.panel) - claridad(r.fondo)), 10);
  exigir("barra/fondo", contraste(r.barra, r.fondo), barraFondo);
  exigir("franja/panel", contraste(r.franja, r.panel), 1.3);
  exigir("franja/fondo", contraste(r.franja, r.fondo), 1.2);
  exigir("tabla/panel", contraste(r.tabla, r.panel), 2);
  exigir("tabla/franja", contraste(r.tabla, r.franja), 1.5);
  exigir("fila alterna ΔL*", Math.abs(claridad(r.alterna) - claridad(r.panel)), 4);
  exigir("divisor/panel", contraste(r.divisor, r.panel), 1.9);
  if (new Set([r.barra, r.franja, r.tabla]).size !== 3) malos.push("barra, franja y cabecera de tabla comparten color");
  return malos;
}

function problemasTextoGestion(t: Tokens): string[] {
  const g = gestion(t);
  const malos: string[] = [];
  const exigir = (a: string, b: string, minimo: number) => {
    const c = contraste(valor(g, a), valor(g, b));
    if (c < minimo) malos.push(`--${a} sobre --${b}: ${c.toFixed(2)} < ${minimo}`);
  };
  const superficies = ["bg", "surface", "surface-2", "surface-3", "zebra", "hover-bg"];
  for (const s of superficies) for (const f of ["text", "text-muted"]) exigir(f, s, 4.5);
  for (const s of ["bg", "surface", "surface-2"]) exigir("primary", s, 4.5);
  for (const f of ["error-fg", "aviso-fg", "ok-fg", "info-fg"]) exigir(f, "surface", 4.5);
  for (const s of ["bg", "surface", "surface-2", "surface-3"]) exigir("border-strong", s, 3);
  exigir("border-panel", "surface", 3);
  // chasis (barra, menú móvil y línea de marco), también con el fondo de hover
  for (const s of ["gestion-chasis", "gestion-chasis-divisor"])
    for (const f of ["gestion-chasis-text", "gestion-chasis-text-muted", "gestion-chasis-primary", "gestion-chasis-aviso", "gestion-chasis-ok"]) exigir(f, s, 4.5);
  exigir("gestion-chasis-border", "gestion-chasis", 3);
  exigir("gestion-chasis-focus", "gestion-chasis", 3);
  exigir("gestion-acento", "gestion-chasis", 3);
  exigir("gestion-thead-text", "gestion-thead", 4.5);
  for (const f of ["gestion-activo-text", "gestion-activo-text-muted", "gestion-activo-primary"]) exigir(f, "gestion-activo-surface", 4.5);
  // anillo del elemento activo: se ve por dentro (también con hover) y por fuera, contra el chasis
  for (const s of ["gestion-chasis", "gestion-activo-surface", "gestion-activo-divisor"]) exigir("gestion-activo-focus", s, 3);
  return malos;
}

describe("encargo 28: variante A de gestión", () => {
  it("negativo: en claro, el azul de enlace del activo como anillo no llega a 3 contra el chasis", () => {
    expect(contraste(TEMAS.claro["gestion-activo-primary"], TEMAS.claro["gestion-chasis"])).toBeLessThan(3);
  });
  for (const [tema, t] of Object.entries(TEMAS)) {
    it(`separación entre superficies y roles distintos (${tema})`, () => expect(problemasSuperficies(rolesA(t), tema === "claro" ? 5 : 1.5)).toEqual([]));
    it(`texto y bordes de control sobre las superficies de gestión (${tema})`, () => expect(problemasTextoGestion(t)).toEqual([]));
    // E41 T7: el botón principal conserva --primary y --on-primary también pulsado (antes caía en --pulsado-bg)
    it(`texto del botón principal en reposo y pulsado (${tema})`, () => {
      expect(contraste(valor(gestion(t), "on-primary"), valor(gestion(t), "primary"))).toBeGreaterThanOrEqual(4.5);
    });
    it(`control negativo: --on-primary sobre --pulsado-bg no se lee (${tema})`, () => {
      expect(contraste(valor(gestion(t), "on-primary"), valor(gestion(t), "pulsado-bg"))).toBeLessThan(4.5);
    });
    it(`control negativo: la paleta D2 falla en panel/fondo y franja (${tema})`, () => {
      const malos = problemasSuperficies(rolesD2(t), tema === "claro" ? 5 : 1.5).join("; ");
      expect(malos).toContain("panel/fondo:");
      expect(malos).toContain("franja/panel:");
      expect(malos).toContain("comparten color");
      expect(malos).toContain("divisor/panel");
      expect(malos).toContain("tabla/panel");
    });
  }
});

describe("visor v4: cabecera (encargo 46)", () => {
  for (const [tema, t] of Object.entries(TEMAS)) {
    it(`texto y rótulos sobre los dos niveles de la cabecera (${tema})`, () => {
      for (const fondo of ["header", "header-2"])
        for (const texto of ["on-header", "on-header-muted"])
          expect(contraste(valor(t, texto), valor(t, fondo)), `--${texto} sobre --${fondo}`).toBeGreaterThanOrEqual(4.5);
      for (const linea of ["visor-nube", "visor-modelo"]) expect(contraste(valor(t, linea), valor(t, "header-2")), linea).toBeGreaterThanOrEqual(3);
    });
    it(`control negativo: --header-linea no sirve como color de texto (${tema})`, () => {
      expect(contraste(valor(t, "header-linea"), valor(t, "header-2"))).toBeLessThan(4.5);
    });
  }
});

// SOFOS Viewer (ADR 0050): el bloque de la página del visor de datos, sobre el claro que hereda.
describe("contraste SOFOS Viewer", () => {
  const t: Tokens = { ...bloqueClaro, ...declaraciones(cuerpo(tokensCss, ':root[data-producto="sofos-viewer"]')) };
  const c = (a: string, b: string) => contraste(valor(t, a), valor(t, b));
  it("texto de 4,5:1 o más", () => {
    const pares: Array<[string, string]> = [
      ...["bg", "surface", "surface-3"].flatMap((s): Array<[string, string]> => [["text", s], ["text-muted", s]]),
      ["on-header", "header"], ["on-header-muted", "header"], ["text", "sel-bg"], ["text", "hover-bg"],
      ["aviso-fg", "surface"], ["aviso-fg", "bg"], ["primary", "surface"], ["primary", "bg"],
    ];
    for (const [a, b] of pares) expect(c(a, b), `${a} sobre ${b}`).toBeGreaterThanOrEqual(4.5);
  });
  it("botón principal: texto de 4,5:1 o más en reposo y con el puntero encima", () => {
    expect(c("accion-fg", "accion-bg")).toBeGreaterThanOrEqual(4.5);
    expect(c("accion-fg", "accion-hover")).toBeGreaterThanOrEqual(4.5);
  });
  it("controles, línea activa, foco, escena y rampa de 3:1 o más", () => {
    const pares: Array<[string, string]> = [
      ["border-strong", "surface"], ["border-strong", "surface-3"], ["sel-borde", "surface"], ["focus", "surface"], ["focus", "surface-3"], ["focus", "lienzo"],
      ...["escena-resalte", "escena-medicion", "escena-corte", "rampa-1", "rampa-2", "rampa-3", "rampa-4", "rampa-5"].map((k): [string, string] => [k, "lienzo-escena"]),
    ];
    for (const [a, b] of pares) expect(c(a, b), `${a} sobre ${b}`).toBeGreaterThanOrEqual(3);
  });
  it("control negativo: el rojo de marca no sirve como texto, ni el enlace sobre la superficie elevada", () => {
    expect(contraste("#d44959", valor(t, "surface"))).toBeLessThan(4.5);
    expect(c("primary", "surface-3")).toBeLessThan(4.5);
  });
  it("control negativo: sin data-producto rige la paleta D2", () => {
    expect(bloqueClaro["lienzo-escena"]).toBe("#d5dbe1");
    expect(bloqueOscuroManual["surface"]).toBe("#1a222b");
  });
});
