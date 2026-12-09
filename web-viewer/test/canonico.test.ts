import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { sha256Route, textoCanonico } from "../src/geo-core/canonico";

const LFX = resolve(__dirname, "../../contracts/fixtures/linea_fx");
const route = JSON.parse(readFileSync(resolve(LFX, "linea_fx_v1.route.json"), "utf-8"));
const shaPy = readFileSync(resolve(LFX, "sha_v1.txt"), "utf-8").trim();

describe("forma canónica TS == Python", () => {
  it("SHA de v1 igual al calculado por Python", () => {
    expect(sha256Route(route)).toBe(shaPy);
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

  it("emite enteros sin .0 y -0 como 0", () => {
    const t = textoCanonico({ nodos: [{ id: "a", x_m: -0.0, y_m: 5.0, z_mm: 1.00049 }] });
    expect(t).toBe('{"nodos":[{"id":"a","x_m":0,"y_m":5,"z_mm":1}]}');
  });
});
