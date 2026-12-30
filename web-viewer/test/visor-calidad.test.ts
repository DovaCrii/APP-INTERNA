// Ficha R1: decisiones de rendimiento, sin navegador.
import { describe, expect, it } from "vitest";
import { resumen } from "../src/visor-datos/diagnostico";
import { Calidad, Medidor, siguientePaso, type Ajuste } from "../src/visor-datos/calidad";

describe("tope de puntos (T1)", () => {
  it("sobre el tope sube un paso, hasta 64×", () => {
    expect(siguientePaso(0, 101, 100, false)).toBe(1);
    expect(siguientePaso(12, 101, 100, false)).toBe(12);
    expect(Math.SQRT2 ** 12).toBeCloseTo(64);
  });
  it("con la cámara quieta nunca baja, aunque sobre espacio", () => {
    expect(siguientePaso(3, 1, 100, false)).toBe(3);
  });
  it("al moverse baja un paso solo con menos del 40 % del tope", () => {
    expect(siguientePaso(3, 39, 100, true)).toBe(2);
    expect(siguientePaso(3, 40, 100, true)).toBe(3);
    expect(siguientePaso(0, 1, 100, true)).toBe(0);
  });
});

/** Reloj simulado: `n` cuadros seguidos de `ms` cada uno; devuelve cuántas veces pidió bajar. */
function correr(m: Medidor, n: number, ms: number, reloj = { t: 0, cuadro: 0 }, movio = true): number {
  let bajas = 0;
  for (let i = 0; i < n; i++) {
    reloj.t += ms;
    reloj.cuadro += 1;
    if (m.registrar(reloj.t, reloj.cuadro, movio)) bajas++;
  }
  return bajas;
}

describe("calidad adaptable (T2)", () => {
  it("a 60 ms baja una sola vez por ventana; a 40 ms no baja", () => {
    expect(correr(new Medidor(), 21, 60)).toBe(1); // el primero tras el reposo se descarta
    expect(correr(new Medidor(), 20, 60)).toBe(0);
    expect(correr(new Medidor(), 200, 40)).toBe(0);
  });
  it("tras bajar vacía la ventana y espera 1 s", () => {
    const m = new Medidor();
    const reloj = { t: 0, cuadro: 0 };
    expect(correr(m, 21, 60, reloj)).toBe(1);
    expect(correr(m, 16, 60, reloj)).toBe(0); // 960 ms de espera
    expect(correr(m, 21, 60, reloj)).toBe(1);
  });
  it("con 2 s de movimiento bastan 5 cuadros", () => {
    expect(correr(new Medidor(), 6, 500)).toBe(1);
    expect(correr(new Medidor(), 5, 500)).toBe(0);
  });
  it("no bajan un cuadro aislado de 500 ms, la carga con cámara quieta ni los cuadros con reposo entre medio", () => {
    const m = new Medidor();
    const reloj = { t: 0, cuadro: 0 };
    expect(correr(m, 10, 16, reloj) + correr(m, 1, 500, reloj) + correr(m, 30, 16, reloj)).toBe(0);
    expect(correr(new Medidor(), 100, 200, { t: 0, cuadro: 0 }, false)).toBe(0);
    const suelto = new Medidor();
    let bajas = 0;
    for (let i = 1; i <= 100; i++) if (suelto.registrar(i * 200, i * 3, true)) bajas++;
    expect(bajas).toBe(0);
  });

  const armar = (tipo: "NUBE" | "IFC", densidad: number, relieve = false) => {
    const hechos: Array<[Ajuste, boolean]> = [];
    return { c: new Calidad(tipo, densidad, (a, r) => hechos.push([a, r]), () => relieve), hechos };
  };
  const lento = (c: Calidad, desde: number) => {
    for (let i = 0; i <= 20; i++) c.cuadro(desde + i * 60, desde + i, true);
  };
  it("nube: medio y bajo; no vuelve a subir sola", () => {
    const { c, hechos } = armar("NUBE", 1.5);
    lento(c, 0);
    expect([c.nivel, hechos.at(-1)]).toEqual(["medio", [{ tope: 500_000, densidad: 1, soloQuieto: true }, true]]);
    lento(c, 10_000);
    expect([c.nivel, hechos.at(-1)![0]]).toEqual(["bajo", { tope: 250_000, densidad: 1, soloQuieto: true }]);
    lento(c, 20_000);
    expect(hechos).toHaveLength(2);
    for (let i = 0; i <= 100; i++) c.cuadro(30_000 + i * 8, 30_000 + i, true);
    expect(c.nivel).toBe("bajo");
  });
  it("«Usar calidad completa» restaura y se respeta; una segunda pérdida de GPU igual baja", () => {
    const { c, hechos } = armar("NUBE", 1.5);
    lento(c, 0);
    c.completa();
    expect([c.nivel, hechos.at(-1)]).toEqual(["completo", [{ tope: 1_000_000, densidad: 1.5, soloQuieto: false }, false]]);
    lento(c, 10_000);
    expect(c.nivel).toBe("completo");
    expect(c.bajar()).toBe(true);
    expect(c.nivel).toBe("medio");
  });
  it("modelo: con densidad 1 no se baja ni se avisa; con 1,5 solo existe el medio", () => {
    const uno = armar("IFC", 1);
    lento(uno.c, 0);
    expect([uno.c.nivel, uno.hechos]).toEqual(["completo", []]);
    const otro = armar("IFC", 1.5);
    lento(otro.c, 0);
    lento(otro.c, 10_000);
    expect([otro.c.nivel, otro.hechos.length]).toEqual(["medio", 1]);
  });
  it("con relieve, la primera baja no reduce tope ni densidad: el relieve queda solo al detenerse", () => {
    const { c, hechos } = armar("NUBE", 1.5, true);
    lento(c, 0);
    expect([c.nivel, hechos.at(-1)]).toEqual(["reposo", [{ tope: 1_000_000, densidad: 1.5, soloQuieto: true }, true]]);
    lento(c, 10_000);
    expect([c.nivel, hechos.at(-1)![0]]).toEqual(["medio", { tope: 500_000, densidad: 1, soloQuieto: true }]);
  });
  it("con el nivel fijo (prueba de rendimiento) no baja", () => {
    const { c } = armar("NUBE", 1.5);
    c.fija = true;
    lento(c, 0);
    expect(c.nivel).toBe("completo");
  });
});

describe("diagnóstico (T4)", () => {
  it("mediana y p95 por rango más cercano; sin muestras no inventa un 0", () => {
    expect(resumen([...Array(100)].map((_, i) => 100 - i))).toEqual({ mediana: 50.5, p95: 95 });
    expect(resumen([7])).toEqual({ mediana: 7, p95: 7 });
    expect(resumen([])).toBeNull();
  });
});
