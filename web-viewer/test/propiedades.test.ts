// D-2: vectores `*_m` en subfilas E/N/EL con 3 decimales fijos es-CL.
import { describe, expect, it } from "vitest";
import { expandirVectores, textoYUnidad, unidadDe } from "../src/ui/propiedades";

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

describe("C-2 (7c): unidad y decimales de las filas _m", () => {
  const sub = expandirVectores([{ nombre: "eje_desde_m", valor: [300010, 6000000, 99.9] }]);
  it("cada subfila E/N/EL muestra «m» y 3 decimales fijos es-CL", () => {
    expect(sub.map((f) => textoYUnidad(f))).toEqual([
      { texto: "300.010,000", unidad: "m" },
      { texto: "6.000.000,000", unidad: "m" },
      { texto: "99,900", unidad: "m" },
    ]);
  });
  it("un escalar _m también lleva 3 decimales fijos", () => {
    expect(textoYUnidad({ nombre: "largo_m", valor: 12 })).toEqual({ texto: "12,000", unidad: "m" });
  });
  it("control negativo: derivar la unidad del nombre expandido pierde la «m» (por eso se toma del original)", () => {
    for (const f of sub) expect(unidadDe(f.nombre)).toBe("");
    expect(sub.every((f) => f.unidad === "m")).toBe(true);
    expect(textoYUnidad({ nombre: "eje_desde_m · E", valor: 1 }).unidad).toBe(""); // sin `unidad` heredada
  });
  it("sin dato no muestra unidad", () => {
    expect(textoYUnidad({ nombre: "largo_m", valor: null })).toEqual({ texto: null, unidad: "" });
  });
});
