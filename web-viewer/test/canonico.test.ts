import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { formatearNumero, sha256Route, textoCanonico } from "../src/geo-core/canonico";

const LFX = resolve(__dirname, "../../contracts/fixtures/linea_fx");
const route = JSON.parse(readFileSync(resolve(LFX, "linea_fx_v1.route.json"), "utf-8"));
const shaPy = readFileSync(resolve(LFX, "sha_v1.txt"), "utf-8").trim();

describe("forma canónica TS == Python", () => {
  it("SHA de v1 igual al calculado por Python", () => {
    expect(sha256Route(route)).toBe(shaPy);
  });

  it("SHA de v2 (mods JSON aplicados en TS) igual al calculado por Python", () => {
    const mods = JSON.parse(readFileSync(resolve(LFX, "linea_fx_v2.mods.json"), "utf-8")).mods;
    const shaV2Py = readFileSync(resolve(LFX, "sha_v2.txt"), "utf-8").trim();
    const v2 = JSON.parse(JSON.stringify(route));
    for (const m of mods) {
      if (m.op === "set") v2[m.coleccion].find((e: any) => e.id === m.id)[m.campo] = m.valor;
      else if (m.op === "remove") v2[m.coleccion] = v2[m.coleccion].filter((e: any) => e.id !== m.id);
      else if (m.op === "add") v2[m.coleccion].push(m.elemento);
    }
    expect(sha256Route(v2)).toBe(shaV2Py);
    expect(shaV2Py).not.toBe(shaPy);
  });

  it("ignora relojes y orden de colecciones", () => {
    const r2 = JSON.parse(JSON.stringify(route));
    r2.relojes.diseno.valor = "2030-01-01T00:00:00Z";
    r2.nodos.reverse();
    expect(sha256Route(r2)).toBe(shaPy);
  });

  it("cambio de 1 mm cambia el SHA", () => {
    const r2 = JSON.parse(JSON.stringify(route));
    r2.nodos.find((n: any) => n.id === "FX-L1-N05").el_m = 99.651;
    expect(sha256Route(r2)).not.toBe(shaPy);
  });

  it("casos de referencia compartidos con Python (empates, exponentes, enteros)", () => {
    const casos = JSON.parse(
      readFileSync(resolve(__dirname, "../../contracts/fixtures/geo/canonico_casos.json"), "utf-8"),
    ).casos;
    for (const c of casos) {
      expect(formatearNumero(c.valor, c.clave), `${c.clave}=${c.valor}`).toBe(c.esperado);
    }
  });

  it("rechaza NaN e infinitos", () => {
    expect(() => formatearNumero(NaN, "x_m")).toThrow();
    expect(() => formatearNumero(Infinity, "x_m")).toThrow();
  });

  it("emite enteros sin .0 y -0 como 0", () => {
    const t = textoCanonico({ nodos: [{ id: "a", x_m: -0.0, y_m: 5.0, z_mm: 1.00049 }] });
    expect(t).toBe('{"nodos":[{"id":"a","x_m":0,"y_m":5,"z_mm":1}]}');
  });
});
