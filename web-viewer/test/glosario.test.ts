// Visor v3 T-t8: toda etiqueta visible (cinta, pestañas, paneles, estados) figura en docs/ux/GLOSARIO_UI.md con su texto exacto,
// ninguna etiqueta usa un sinónimo prohibido y no hay dos comandos con la misma etiqueta.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { PALABRA } from "../src/ui/estado";
import { COMANDOS, PESTANAS_CINTA } from "../src/ui/shell/comandos";

const RAIZ = resolve(import.meta.dirname, "..");
const md = readFileSync(resolve(RAIZ, "../docs/ux/GLOSARIO_UI.md"), "utf-8");

function terminos(texto: string): string[] {
  return texto
    .split("\n")
    .filter((l) => /^\|/.test(l) && !/^\|[-\s|]+\|?$/.test(l) && !/^\| Término/.test(l))
    .map((l) => l.split("|")[1].trim())
    .filter(Boolean);
}

/** Sinónimos prohibidos: tercera columna de las tablas de pestañas, paneles y estados (separados por coma, sin paréntesis explicativos). */
function prohibidos(texto: string): string[] {
  const out: string[] = [];
  for (const l of texto.split("\n")) {
    if (!/^\|/.test(l)) continue;
    const c = l.split("|").slice(1, -1).map((x) => x.trim());
    if (c.length !== 3 || c[0] === "Término" || /^-+$/.test(c[0])) continue;
    if (/^Qué hace$/.test(c[1])) continue;
    for (const p of c[2].replace(/\([^)]*\)/g, "").split(",")) if (p.trim()) out.push(p.trim());
  }
  return out;
}

const TERMINOS = new Set(terminos(md));
const PROHIBIDOS = prohibidos(md);
// el registro de paneles vive en shell/paneles.ts (D-16); el panel Mensajes también declara su etiqueta en mensajes.ts
const appSrc = readFileSync(resolve(RAIZ, "src/ui/shell/paneles.ts"), "utf-8");
const PANELES = [...appSrc.matchAll(/etiqueta: "([^"]+)", panel:/g)].map((m) => m[1]);
const ETIQUETAS = [...COMANDOS.map((c) => c.etiqueta), ...PESTANAS_CINTA.map((p) => p.etiqueta), ...PANELES, ...Object.values(PALABRA), "sin dato"];

export const enGlosario = (e: string) => TERMINOS.has(e);
export const esProhibida = (e: string) => PROHIBIDOS.some((p) => p.toLowerCase() === e.toLowerCase());

describe("glosario de la interfaz (T-t8)", () => {
  it("encuentra los paneles del dock y el glosario no está vacío", () => {
    expect(PANELES.length).toBeGreaterThanOrEqual(9);
    expect(TERMINOS.size).toBeGreaterThan(50);
  });
  it("toda etiqueta de comando, pestaña, panel y estado figura en el glosario con el texto exacto", () => {
    expect(ETIQUETAS.filter((e) => !enGlosario(e))).toEqual([]);
  });
  it("ninguna etiqueta usa un sinónimo prohibido", () => {
    expect(ETIQUETAS.filter(esProhibida)).toEqual([]);
  });
  it("no hay dos comandos con la misma etiqueta", () => {
    const vistas = new Set<string>();
    const dup = COMANDOS.map((c) => c.etiqueta).filter((e) => (vistas.has(e) ? true : (vistas.add(e), false)));
    expect(dup).toEqual([]);
  });
  it("negativos: una etiqueta inventada no figura y un sinónimo prohibido se detecta", () => {
    expect(enGlosario("Cortar plano")).toBe(false);
    expect(esProhibida("Estructura")).toBe(true);
    expect(esProhibida("N/A")).toBe(true);
    expect(esProhibida("Árbol")).toBe(false);
  });
});
