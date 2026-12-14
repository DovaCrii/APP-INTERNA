import { describe, expect, it } from "vitest";
import { nivelCabecera } from "../src/ui/preferencias";

describe("preferencias: nivel de la cabecera por ancho en rem (D-11)", () => {
  it("≥56 rem botones sueltos; 40–56 menú con texto; <40 menú solo ícono", () => {
    expect([80, 56].map(nivelCabecera)).toEqual([0, 0]);
    expect([55.99, 40].map(nivelCabecera)).toEqual([1, 1]);
    expect([39.99, 10].map(nivelCabecera)).toEqual([2, 2]);
  });
});
