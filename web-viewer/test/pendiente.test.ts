import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { rPend } from "../src/qa-rapida/pendiente";

const LFX = resolve(__dirname, "../../contracts/fixtures/linea_fx");
const leer = (n: string) => JSON.parse(readFileSync(resolve(LFX, n), "utf-8"));

const ruta = leer("linea_fx_v1.route.json");
const params = leer("parametros_fx.json").parametros;
const esperado = leer("qa_esperado_v1.json");
const negativos = leer("negativos.json");

function aplicar(r: any, mods: any[]) {
  const c = JSON.parse(JSON.stringify(r));
  for (const m of mods) {
    if (m.op === "set") {
      const e = c[m.coleccion].find((x: any) => x.id === m.id);
      e[m.campo] = m.valor;
    } else if (m.op === "remove") {
      c[m.coleccion] = c[m.coleccion].filter((x: any) => x.id !== m.id);
    }
  }
  return c;
}

describe("QA rapida R-PEND (idéntica a Python)", () => {
  it("caso positivo v1", () => {
    const res = rPend(ruta, params);
    expect(res).toHaveLength(11);
    for (const r of res) {
      const [ver, val] = esperado["R-PEND"][r.elemento_id];
      expect(r.veredicto).toBe(ver);
      expect(Math.abs((r.valor as number) - val)).toBeLessThan(1e-6);
    }
  });

  it("control negativo PEND-NEG", () => {
    const caso = negativos["PEND-NEG"];
    const res = rPend(aplicar(ruta, caso.mods), params);
    const por = new Map(res.map((r) => [r.elemento_id, r]));
    for (const [id, [ver, val, lim]] of Object.entries(caso.esperado["R-PEND"]) as any) {
      const r = por.get(id)!;
      expect(r.veredicto).toBe(ver);
      expect(Math.abs((r.valor as number) - val)).toBeLessThan(1e-6);
      expect(Math.abs((r.limite as number) - lim)).toBeLessThan(1e-9);
    }
    for (const r of res) {
      if (!(r.elemento_id in caso.esperado["R-PEND"])) expect(r.veredicto).toBe("OK");
    }
  });

  it("tramo vertical y referencia inexistente", () => {
    const vert = { nodos: [{ id: "A", e_m: 0, n_m: 0, el_m: 0 }, { id: "B", e_m: 0, n_m: 0, el_m: 1 }], tramos: [{ id: "T", desde: "A", hasta: "B" }] };
    expect(rPend(vert, params)[0].codigo).toBe("TRAMO_VERTICAL");
    const rota = { nodos: [{ id: "A", e_m: 0, n_m: 0, el_m: 0 }], tramos: [{ id: "T", desde: "A", hasta: "Z" }] };
    expect(rPend(rota, params)[0].codigo).toBe("REFERENCIA_INEXISTENTE");
  });
});
