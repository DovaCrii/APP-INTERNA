// Encargo 9 T3: clasificación para el coloreo por atributo (lógica pura) con oráculos calculados a mano.
import { describe, expect, it } from "vitest";
import { atributosDisponibles, clasificar, cortesCuantiles, unidadDe, valorAtributo, type ElementoColoreable } from "../src/color/coloreo";

const tubo = (n: number, desde: number, hasta: number, y = 0): ElementoColoreable => ({
  jej_id: `FX-L1-S${String(n).padStart(2, "0")}`,
  capa: "hdpe",
  tipo: "TUBO",
  props: { eje_desde_m: [300000 + 10 * (n - 1), y, desde], eje_hasta_m: [300000 + 10 * n, y, hasta], od_mm: 100, sdr: 10, material: "FX-MAT-A", grupo: null },
});

/** Elementos con cota de eje conocida: 11 tubos (hdpe) y 2 soportes con punto_m; más 5 sin cota (2 codos, terreno, válvula ×2). */
function fx(): ElementoColoreable[] {
  const z: Array<[number, number]> = [[100, 99.9], [99.9, 99.8], [99.8, 99.7], [99.7, 99.65], [99.65, 99.6], [99.6, 99.5], [99.5, 99.4], [99.4, 99.3], [99.3, 99.2], [99.2, 99.1], [99.1, 99.0]];
  const els = z.map(([a, b], i) => tubo(i + 1, a, b));
  els.push({ jej_id: "FX-L1-SP1", capa: "soporte", tipo: "SOPORTE", props: { punto_m: [300030, 0, 99.7], catalog_item: "FX-SOP-A", grupo: null } });
  els.push({ jej_id: "FX-L1-SP2", capa: "soporte", tipo: "SOPORTE", props: { punto_m: [300050, 0, 99.4], catalog_item: "FX-SOP-A", grupo: null } });
  els.push({ jej_id: "FX-L1-N04.CODO", capa: "hdpe", tipo: "CODO", props: { angulo_deg: 89.99713539005927, od_mm: 100, radio_curva_mm: 150, grupo: null } });
  els.push({ jej_id: "FX-L1-N06.CODO", capa: "hdpe", tipo: "CODO", props: { angulo_deg: 89.99713539005927, od_mm: 100, radio_curva_mm: 150, grupo: null } });
  els.push({ jej_id: "FX-L1-TERRENO", capa: "terreno", tipo: "TERRENO", props: { grupo: null } });
  els.push({ jej_id: "FX-L1-V1.ACTUADOR", capa: "actuador", tipo: "VALVULA_ACTUADOR", props: { grupo: "FX-L1-V1", tag: "FX-V1" } });
  els.push({ jej_id: "FX-L1-V1.CUERPO", capa: "valvula", tipo: "VALVULA_CUERPO", props: { grupo: "FX-L1-V1", tag: "FX-V1" } });
  return els;
}

describe("cortesCuantiles", () => {
  it("1..10 en quintiles: cortes 2, 4, 6, 8", () => expect(cortesCuantiles([10, 9, 8, 7, 6, 5, 4, 3, 2, 1], 5)).toEqual([2, 4, 6, 8]));
  it("valores constantes: sin cortes (una sola clase)", () => expect(cortesCuantiles([100, 100, 100, 100], 5)).toEqual([]));
  it("empates y máximo repetido: no deja clases vacías", () => {
    const c = cortesCuantiles([1, 1, 1, 1, 1, 1, 2, 3], 5);
    expect(c).toEqual([1, 2]);
  });
  it("sin datos: sin cortes", () => expect(cortesCuantiles([], 5)).toEqual([]));
});

describe("valorAtributo y unidades", () => {
  const e = tubo(4, 99.7, 99.65);
  it("cota del eje = punto medio; pendiente = 100·ΔZ/Lh (−0,5 % en S04)", () => {
    expect(valorAtributo(e, "cota_eje_m")).toBeCloseTo(99.675, 12);
    expect(valorAtributo(e, "pendiente_eje_pct")).toBeCloseTo(-0.5, 9);
  });
  it("sin eje ni punto: null; atributo inexistente: null", () => {
    expect(valorAtributo({ jej_id: "A", capa: "c", tipo: "t", props: {} }, "cota_eje_m")).toBeNull();
    expect(valorAtributo(e, "no_existe")).toBeNull();
  });
  it("unidad por sufijo", () => {
    expect([unidadDe("od_mm"), unidadDe("cota_eje_m"), unidadDe("pendiente_eje_pct"), unidadDe("angulo_deg"), unidadDe("material")]).toEqual(["mm", "m", "%", "°", null]);
  });
  it("atributos disponibles: núcleo, propiedades escalares y derivados; sin grupo ni vectores", () => {
    const claves = atributosDisponibles(fx()).map((a) => a.clave);
    for (const k of ["capa", "tipo", "od_mm", "sdr", "material", "tag", "cota_eje_m", "pendiente_eje_pct"]) expect(claves).toContain(k);
    for (const k of ["grupo", "eje_desde_m", "punto_m"]) expect(claves).not.toContain(k);
  });
});

describe("clasificar numérico (cota del eje, 13 datos y 5 sin dato)", () => {
  const k = clasificar(fx(), "cota_eje_m");
  it("quintiles calculados de los datos: 3/3/2/3/2 y 5 sin dato", () => {
    expect(k.tipo).toBe("numerica");
    expect(k.clases.map((c) => c.n)).toEqual([3, 3, 2, 3, 2]);
    expect(k.sinDato).toBe(5);
    expect(k.total).toBe(18);
    expect(k.clases.reduce((s, c) => s + c.n, 0) + k.sinDato).toBe(18);
  });
  it("rangos con unidad y orden ascendente", () => {
    expect(k.clases[0].etiqueta).toBe("99.05 a 99.25 m");
    expect(k.clases[4].etiqueta).toBe("99.85 a 99.95 m");
    expect(k.clases.map((c) => c.min)).toEqual([...k.clases.map((c) => c.min)].sort((a, b) => a! - b!));
  });
  it("asignación: S01 en la clase más alta, S11 en la más baja, codos y terreno sin dato (−1)", () => {
    expect(k.asignacion.get("FX-L1-S01")).toBe(4);
    expect(k.asignacion.get("FX-L1-S11")).toBe(0);
    expect(k.asignacion.get("FX-L1-SP1")).toBe(3); // 99.7 ∈ (99.625, 99.75]
    for (const id of ["FX-L1-N04.CODO", "FX-L1-TERRENO", "FX-L1-V1.CUERPO"]) expect(k.asignacion.get(id)).toBe(-1);
  });
  it("los cortes salen de los datos visibles: ocultar la capa soporte los recalcula", () => {
    const todos = fx();
    const sinSoporte = clasificar(todos, "cota_eje_m", (e) => e.capa !== "soporte");
    expect(sinSoporte.clases.reduce((s, c) => s + c.n, 0)).toBe(11);
    expect(sinSoporte.sinDato).toBe(5);
    expect(sinSoporte.clases.map((c) => c.n)).not.toEqual(k.clases.map((c) => c.n));
    expect(sinSoporte.asignacion.get("FX-L1-SP1")).toBeGreaterThanOrEqual(0); // los ocultos igual reciben clase
  });
  it("atributo numérico constante (od_mm = 100) da una sola clase con el valor y unidad", () => {
    const c = clasificar(fx(), "od_mm");
    expect(c.clases).toHaveLength(1);
    expect(c.clases[0].etiqueta).toBe("100 mm");
    expect(c.clases[0].n).toBe(13);
    expect(c.sinDato).toBe(5);
  });
});

describe("clasificar categórico", () => {
  it("tipo: un color por valor, por frecuencia y luego alfabético", () => {
    const k = clasificar(fx(), "tipo");
    expect(k.tipo).toBe("categorica");
    expect(k.clases.map((c) => c.etiqueta)).toEqual(["TUBO", "CODO", "SOPORTE", "TERRENO", "VALVULA_ACTUADOR", "VALVULA_CUERPO"]);
    expect(k.clases.map((c) => c.n)).toEqual([11, 2, 2, 1, 1, 1]);
    expect(k.sinDato).toBe(0);
  });
  it("más de 8 valores: los 7 más frecuentes y «otros (m valores)» en el 8.º color", () => {
    const els: ElementoColoreable[] = Array.from({ length: 12 }, (_, i) => ({ jej_id: `E-${i}`, capa: "c", tipo: `T${String(i).padStart(2, "0")}`, props: {} }));
    const k = clasificar(els, "tipo");
    expect(k.clases).toHaveLength(8);
    expect(k.clases[7].etiqueta).toBe("otros (5 valores)");
    expect(k.clases[7].n).toBe(5);
    expect(k.asignacion.get("E-11")).toBe(7);
  });
  it("material: 11 con valor y 7 sin dato", () => {
    const k = clasificar(fx(), "material");
    expect(k.clases.map((c) => [c.etiqueta, c.n])).toEqual([["FX-MAT-A", 11]]);
    expect(k.sinDato).toBe(7);
  });
});

describe("controles negativos", () => {
  it("un atributo inexistente deja todo «sin dato», sin clases", () => {
    const k = clasificar(fx(), "no_existe");
    expect(k.tipo).toBe("inexistente");
    expect(k.clases).toEqual([]);
    expect(k.sinDato).toBe(18);
    expect([...k.asignacion.values()].every((v) => v === -1)).toBe(true);
  });
  it("una lista vacía no falla", () => {
    const k = clasificar([], "tipo");
    expect(k.total).toBe(0);
    expect(k.clases).toEqual([]);
  });
});
