// D-2: vectores `*_m` en subfilas E/N/EL con 3 decimales fijos es-CL.
import { describe, expect, it } from "vitest";
import { expandirVectores } from "../src/ui/propiedades";

describe("expandirVectores", () => {
  it("expande un vector *_m de 3 números en E/N/EL con valor numérico", () => {
    const f = expandirVectores([{ nombre: "eje_desde_m", valor: [300010, 6000000, 99.9] }]);
    expect(f.map((x) => x.nombre)).toEqual(["eje_desde_m · E", "eje_desde_m · N", "eje_desde_m · EL"]);
    expect(f.map((x) => x.valor)).toEqual([300010, 6000000, 99.9]);
    expect(f.every((x) => x.fijo3)).toBe(true);
  });
  it("control negativo: no expande vectores sin sufijo _m, de otro largo ni con no numéricos", () => {
    for (const valor of [[1, 2, 3], ["a", "b", "c"], [1, 2]]) {
      const nombre = valor.length === 3 && typeof valor[0] === "number" ? "vec" : "x_m";
      expect(expandirVectores([{ nombre, valor }])).toHaveLength(1);
    }
    expect(expandirVectores([{ nombre: "od_mm", valor: 100 }])).toHaveLength(1);
  });
});
