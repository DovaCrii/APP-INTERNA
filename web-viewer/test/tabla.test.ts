// Orden y filtro de la tabla de elementos (v3 T10), con controles negativos. Datos sintéticos.
import { describe, expect, it } from "vitest";
import { filtrar, normalizar, ordenar, siguienteSentido, type FilaTabla } from "../src/tabla/orden";

const F = (jej_id: string, tipo = "TUBO", capa = "hdpe", desc = ""): FilaTabla => ({ jej_id, tipo, capa, desc });
const filas = [F("E10", "TUBO", "hdpe", "Tubería ñandú"), F("E2", "VALVULA", "valv", "Válvula"), F("E1", "TUBO", "hdpe", "otro"), F("e3", "SOPORTE", "sop", "soporte")];

describe("filtrar", () => {
  it("vacío devuelve todas, y es una copia", () => {
    expect(filtrar(filas, "")).toHaveLength(4);
    expect(filtrar(filas, "  ")).not.toBe(filas);
  });
  it("sin distinguir mayúsculas ni tildes", () => {
    expect(filtrar(filas, "VALVULA").map((f) => f.jej_id)).toEqual(["E2"]);
    expect(filtrar(filas, "tuberia").map((f) => f.jej_id)).toEqual(["E10"]);
    expect(filtrar(filas, "nandu").map((f) => f.jej_id)).toEqual(["E10"]);
  });
  it("todas las palabras deben aparecer (en cualquier columna)", () => {
    expect(filtrar(filas, "tubo otro").map((f) => f.jej_id)).toEqual(["E1"]);
    expect(filtrar(filas, "hdpe valv")).toEqual([]);
  });
  it("negativo: sin coincidencias devuelve vacío (0 de N)", () => expect(filtrar(filas, "zzz")).toEqual([]));
  it("normalizar quita marcas combinantes", () => expect(normalizar("ÁÉÍÓÚ ñ")).toBe("aeiou n"));
});

describe("ordenar", () => {
  it("natural: E1 < E2 < e3 < E10 (no alfabético)", () => expect(ordenar(filas, "jej_id", "ascending").map((f) => f.jej_id)).toEqual(["E1", "E2", "e3", "E10"]));
  it("descendente invierte", () => expect(ordenar(filas, "jej_id", "descending").map((f) => f.jej_id)).toEqual(["E10", "e3", "E2", "E1"]));
  it("«none» conserva el orden de entrada y no muta", () => {
    const antes = filas.map((f) => f.jej_id);
    expect(ordenar(filas, "tipo", "none").map((f) => f.jej_id)).toEqual(antes);
    ordenar(filas, "tipo", "ascending");
    expect(filas.map((f) => f.jej_id)).toEqual(antes);
  });
  it("estable: empates conservan el orden previo", () => expect(ordenar(filas, "capa", "ascending").filter((f) => f.capa === "hdpe").map((f) => f.jej_id)).toEqual(["E10", "E1"]));
  it("ciclo del sentido: none → ascending → descending → none", () => {
    expect(siguienteSentido("none")).toBe("ascending");
    expect(siguienteSentido("ascending")).toBe("descending");
    expect(siguienteSentido("descending")).toBe("none");
  });
});
