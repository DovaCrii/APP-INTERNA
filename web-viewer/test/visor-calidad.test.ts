// Ficha R1: decisiones de rendimiento, sin navegador.
import { describe, expect, it } from "vitest";
import { resumen } from "../src/visor-datos/diagnostico";
import { Calidad, Medidor, siguientePaso, type Ajuste, type Detalle, type Medida } from "../src/visor-datos/calidad";

describe("tope de puntos (T1, E66 T-D3)", () => {
  const m = (puntos: number, extra: Partial<Medida> = {}): Medida => ({ puntos, tope: 100, cambio: false, cargando: false, rechazadas: 0, ...extra });
  /** Evalúa hasta que el paso no cambie, con `puntos(paso)` simulado; devuelve la historia de pasos. */
  const reposar = (d: Detalle, puntos: (p: number) => number, primero: Partial<Medida> = {}) => {
    const pasos = [d.paso];
    for (let i = 0; i < 100; i++) {
      d = siguientePaso(d, m(puntos(d.paso), i ? {} : primero));
      if (d.paso === pasos.at(-1) && i) break;
      pasos.push(d.paso);
    }
    return { d, pasos };
  };
  it("con la cámara quieta baja varios pasos seguidos hasta tener suficientes puntos", () => {
    const { d, pasos } = reposar({ paso: 6, piso: 6 }, (p) => 200 / 2 ** p, { cambio: true });
    expect(pasos).toEqual([6, 6, 5, 4, 3, 2]);
    expect(d).toEqual({ paso: 2, piso: 0 });
  });
  it("con un salto de más de 2,5 veces entre pasos no oscila: el piso impide repetir la bajada", () => {
    const puntos = (p: number) => (p < 3 ? 110 : 30);
    const { d, pasos } = reposar({ paso: 5, piso: 0 }, puntos);
    expect(pasos).toEqual([5, 4, 3, 2, 3]);
    expect(d).toEqual({ paso: 3, piso: 3 });
    expect(siguientePaso(d, m(30))).toEqual(d);
    // otro cambio de cámara libera el piso
    expect(siguientePaso(d, m(30, { cambio: true })).piso).toBe(0);
  });
  it("no baja mientras carga, con rechazos de la caché ni en la evaluación en que se movió", () => {
    const d = { paso: 3, piso: 0 };
    for (const extra of [{ cargando: true }, { rechazadas: 1 }, { cambio: true }]) expect(siguientePaso(d, m(1, extra)).paso).toBe(3);
    expect(siguientePaso(d, m(40)).paso).toBe(3); // sin holgura
    expect(siguientePaso(d, m(39)).paso).toBe(2);
  });
  it("sobre el tope sube aunque esté cargando y se detiene en 12 (64×)", () => {
    expect(siguientePaso({ paso: 0, piso: 0 }, m(101, { cargando: true }))).toEqual({ paso: 1, piso: 1 });
    expect(siguientePaso({ paso: 12, piso: 12 }, m(101))).toEqual({ paso: 12, piso: 12 });
    expect(Math.SQRT2 ** 12).toBeCloseTo(64);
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
