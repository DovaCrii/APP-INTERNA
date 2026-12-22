import { describe, expect, it } from "vitest";
import { aplicarVinculo, componer } from "../src/app/vinculo";
import oraculo from "./datos/vinculo_kernel.json";

const TOL = 1e-9; // m (criterio E24b T7); el mismo umbral para grados y factor de escala

describe("vínculo: paridad con el kernel", () => {
  it("aplica H igual que el kernel", () => {
    expect(oraculo.puntos.length).toBeGreaterThan(0);
    for (const q of oraculo.puntos) {
      const r = aplicarVinculo(oraculo.parametros, q.origen_m as [number, number, number]);
      r.forEach((v, i) => expect(Math.abs(v - q.destino_m[i])).toBeLessThanOrEqual(TOL));
    }
  });

  it("compone el marco igual que el kernel", () => {
    for (const c of oraculo.casos) {
      const r = componer(c.marco, oraculo.parametros);
      for (const k of Object.keys(c.compuesto) as (keyof typeof c.compuesto)[]) expect(Math.abs(r[k] - c.compuesto[k])).toBeLessThanOrEqual(TOL);
    }
  });

  it("control negativo: sin Δh la cota no coincide", () => {
    const c = oraculo.casos[0];
    const r = componer(c.marco, { ...oraculo.parametros, delta_h_m: 0 });
    expect(Math.abs(r.h0_m - c.compuesto.h0_m)).toBeGreaterThan(TOL);
  });
});
