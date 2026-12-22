import { describe, expect, it } from "vitest";
import { ESTADOS, PERMISOS } from "../src/app/permisos";
import oraculo from "./datos/permisos_kernel.json";

describe("permisos: paridad con el kernel", () => {
  it("los 6 estados dan lo mismo que georref_estado.permisos", () => {
    expect([...ESTADOS]).toEqual(Object.keys(oraculo));
    expect(ESTADOS).toHaveLength(6);
    expect(PERMISOS).toEqual(oraculo);
  });
});
