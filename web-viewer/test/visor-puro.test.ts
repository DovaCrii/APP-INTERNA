import { describe, expect, it } from "vitest";
import * as THREE from "three";
import { glbAEscena, type Vec3 } from "../src/geo-core/geo";
import { medir } from "../src/medir/medicion";
import { aplicarEntrada, parsearEntrada, parsearNumero } from "../src/sketch/entrada-numerica";
import { aplicarRestriccion, intersectarPlano } from "../src/sketch/restricciones";
import { bboxDe, centroBBox, dirDesdeCubo, dirPreset, distanciaEncuadre, radioBBox } from "../src/nav/vistas";
import { buscarRango, fusionar, type Pieza } from "../src/models/fusion";

describe("entrada numérica (README §2.7)", () => {
  const validas: Array<[string, any]> = [
    ["3.5", { tipo: "largo", valor_m: 3.5 }],
    ["3,5", { tipo: "largo", valor_m: 3.5 }],
    ["  12 ", { tipo: "largo", valor_m: 12 }],
    ["-2", { tipo: "largo", valor_m: -2 }],
    ["+4.25", { tipo: "largo", valor_m: 4.25 }],
    ["-1%", { tipo: "pendiente", pct: -1 }],
    ["0,5 %", { tipo: "pendiente", pct: 0.5 }],
    ["-0.35%", { tipo: "pendiente", pct: -0.35 }],
    ["EL 2242.1", { tipo: "cota", el_m: 2242.1 }],
    ["el 99,65", { tipo: "cota", el_m: 99.65 }],
    ["EL   -3", { tipo: "cota", el_m: -3 }],
    ["1 2 3", { tipo: "incremento", d: [1, 2, 3] }],
    ["0.5 -0.25 -1", { tipo: "incremento", d: [0.5, -0.25, -1] }],
    ["1,5 2,5 -0,5", { tipo: "incremento", d: [1.5, 2.5, -0.5] }],
    ["1;2;3", { tipo: "incremento", d: [1, 2, 3] }],
    ["489573 7456835 2230", { tipo: "absoluto", p: [489573, 7456835, 2230] }],
    ["300010.5 6000000 99.9", { tipo: "absoluto", p: [300010.5, 6000000, 99.9] }],
    ["@5 6 7", { tipo: "absoluto", p: [5, 6, 7] }],
    ["@ 5 6 7", { tipo: "absoluto", p: [5, 6, 7] }],
    ["−1 %", { tipo: "pendiente", pct: -1 }],
    ["3,5", { tipo: "largo", valor_m: 3.5 }],
    ["EL 99,9", { tipo: "cota", el_m: 99.9 }],
    ["−0,5 1 2", { tipo: "incremento", d: [-0.5, 1, 2] }],
  ];
  for (const [txt, esperado] of validas) {
    it(`válida: «${txt}»`, () => expect(parsearEntrada(txt)).toEqual(esperado));
  }
  const invalidas = ["", "abc", "1 2", "1 2 3 4", "EL", "12 %%", "EL 1 2", "1.234,5", "1,234.5", "1.234.567", "1.234,5 2 3", "EL 2.242,1"];
  for (const txt of invalidas) {
    it(`inválida: «${txt}»`, () => expect(parsearEntrada(txt).tipo).toBe("invalida"));
  }

  // U6 acotada (7e): un solo punto + exactamente 3 dígitos y sin coma es ambiguo solo si la parte entera puede ser un grupo de miles (1 a 3 dígitos, sin cero inicial).
  for (const txt of ["300.010", "1.234", "-1.234", "−1.234", "1.234 2 3", "1 2 3.000", "@5 6 1.500"]) {
    it(`ambigua (U6): «${txt}»`, () => {
      const r = parsearEntrada(txt);
      expect(r.tipo).toBe("invalida");
      expect((r as any).motivo).toMatch(/ambiguo/i);
    });
  }
  for (const [txt, esperado] of [
    ["299990.5", { tipo: "largo", valor_m: 299990.5 }],
    ["3.5", { tipo: "largo", valor_m: 3.5 }],
    ["−1,5", { tipo: "largo", valor_m: -1.5 }],
    ["300,010", { tipo: "largo", valor_m: 300.01 }],
    ["1.2345", { tipo: "largo", valor_m: 1.2345 }],
    ["1.23", { tipo: "largo", valor_m: 1.23 }],
    ["0.125", { tipo: "largo", valor_m: 0.125 }],
    ["EL 2242.123", { tipo: "cota", el_m: 2242.123 }],
    ["299990.500", { tipo: "largo", valor_m: 299990.5 }],
    ["1234.567", { tipo: "largo", valor_m: 1234.567 }],
  ] as Array<[string, any]>) {
    it(`no ambigua (U6): «${txt}»`, () => expect(parsearEntrada(txt)).toEqual(esperado));
  }

  // R-6: el panel Corte usa la misma gramática (un solo número)
  for (const [txt, v] of [["299990.5", 299990.5], ["299990.123", 299990.123], ["299990,500", 299990.5], ["−1,5", -1.5], ["0", 0]] as Array<[string, number]>) {
    it(`parsearNumero válido: «${txt}»`, () => expect(parsearNumero(txt)).toEqual({ ok: true, valor: v }));
  }
  for (const txt of ["299.990,5", "300.010", "1,234.5", "abc", "", "1 2", "5 %", "EL 3"]) {
    it(`parsearNumero rechaza: «${txt}»`, () => expect(parsearNumero(txt).ok).toBe(false));
  }

  const ctx = { prev: [0, 0, 0] as Vec3, cursor: [3, 4, 0] as Vec3 };
  it("aplica largo en la dirección prev→cursor", () => {
    const p = aplicarEntrada({ tipo: "largo", valor_m: 10 }, ctx)!;
    expect(p[0]).toBeCloseTo(6, 12);
    expect(p[1]).toBeCloseTo(8, 12);
    expect(p[2]).toBeCloseTo(0, 12);
  });
  it("aplica pendiente: dZ = Lh·p/100 con el largo horizontal del cursor", () => {
    const p = aplicarEntrada({ tipo: "pendiente", pct: -1 }, ctx)!;
    expect(p).toEqual([3, 4, -0.05]);
  });
  it("aplica cota, incremento y absoluto", () => {
    expect(aplicarEntrada({ tipo: "cota", el_m: 2242.1 }, ctx)).toEqual([3, 4, 2242.1]);
    expect(aplicarEntrada({ tipo: "incremento", d: [1, 2, 3] }, { ...ctx, prev: [10, 10, 10] })).toEqual([11, 12, 13]);
    expect(aplicarEntrada({ tipo: "absoluto", p: [1, 2, 3] }, ctx)).toEqual([1, 2, 3]);
  });
  it("largo/pendiente con cursor sobre el punto previo no se puede aplicar", () => {
    const c0 = { prev: [1, 1, 1] as Vec3, cursor: [1, 1, 1] as Vec3 };
    expect(aplicarEntrada({ tipo: "largo", valor_m: 3 }, c0)).toBeNull();
    expect(aplicarEntrada({ tipo: "pendiente", pct: 1 }, c0)).toBeNull();
    expect(aplicarEntrada({ tipo: "invalida", motivo: "x" }, ctx)).toBeNull();
  });
});

describe("restricciones y plano de trabajo", () => {
  const prev: Vec3 = [10, 20, 30];
  const p: Vec3 = [13, 24, 31];
  it("E, N, Z fijan el eje", () => {
    expect(aplicarRestriccion("E", prev, p)).toEqual([13, 20, 30]);
    expect(aplicarRestriccion("N", prev, p)).toEqual([10, 24, 30]);
    expect(aplicarRestriccion("Z", prev, p)).toEqual([10, 20, 31]);
    expect(aplicarRestriccion("ninguna", prev, p)).toEqual(p);
  });
  it("orto elige el eje dominante", () => {
    expect(aplicarRestriccion("orto", prev, p)).toEqual([10, 24, 30]);
    expect(aplicarRestriccion("orto", prev, [20, 21, 30.1])).toEqual([20, 20, 30]);
  });
  it("perpendicular en planta al tramo anterior", () => {
    const r = aplicarRestriccion("perp", [0, 0, 0], [3, 4, 2], [1, 0]);
    expect(r[0]).toBeCloseTo(0, 12);
    expect(r[1]).toBeCloseTo(4, 12);
    expect(r[2]).toBe(2);
    expect(aplicarRestriccion("perp", [0, 0, 0], [3, 4, 2])).toEqual([3, 4, 2]);
  });
  it("plano H: intersección a la cota del último punto", () => {
    const q = intersectarPlano({ origen: [0, 0, 10], dir: [0, 0, -1] }, "H", [5, 5, 4])!;
    expect(q).toEqual([0, 0, 4]);
    expect(intersectarPlano({ origen: [0, 0, 10], dir: [1, 0, 0] }, "H", [5, 5, 4])).toBeNull();
    expect(intersectarPlano({ origen: [0, 0, 0], dir: [0, 0, 1] }, "H", [5, 5, -4])).toBeNull();
  });
  it("plano V: contiene el último tramo", () => {
    // tramo previo hacia +E: el plano V es y = prev.y
    const q = intersectarPlano({ origen: [0, -10, 0], dir: [0, 1, 0.1] }, "V", [5, 0, 0], [1, 0])!;
    expect(q[1]).toBeCloseTo(0, 12);
    expect(q[2]).toBeCloseTo(1, 12);
  });
});

describe("medición", () => {
  it("L3d, Lh, ΔE, ΔN, ΔZ y pendiente", () => {
    const m = medir([300000, 6000000, 100], [300010, 6000000, 99.9]);
    expect(m.dE_m).toBe(10);
    expect(m.dN_m).toBe(0);
    expect(m.dZ_m).toBeCloseTo(-0.1, 12);
    expect(m.Lh_m).toBe(10);
    expect(m.L3d_m).toBeCloseTo(10.000499987500625, 9);
    expect(m.pend_pct).toBeCloseTo(-1, 9);
  });
  it("tramo vertical: pendiente nula (null)", () => {
    expect(medir([1, 1, 1], [1, 1, 5]).pend_pct).toBeNull();
  });
});

describe("vistas de cámara", () => {
  it("presets 1, 2, 3 y 0", () => {
    expect(dirPreset("1")).toEqual({ dir: [0, 0, 1], up: [0, 1, 0] });
    expect(dirPreset("2").dir).toEqual([0, -1, 0]);
    expect(dirPreset("3").dir).toEqual([1, 0, 0]);
    const iso = dirPreset("0").dir;
    expect(Math.hypot(...iso)).toBeCloseTo(1, 12);
    expect(iso[0]).toBeLessThan(0);
    expect(iso[1]).toBeLessThan(0);
    expect(iso[2]).toBeGreaterThan(0);
  });
  it("ViewCube: 26 zonas (6 caras, 12 aristas, 8 esquinas)", () => {
    const set = new Set<string>();
    for (const x of [-1, -0.9, 0, 0.9, 1]) for (const y of [-1, -0.9, 0, 0.9, 1]) for (const z of [-1, -0.9, 0, 0.9, 1]) {
      const d = dirDesdeCubo([x, y, z]);
      if (d) set.add(d.map((v) => v.toFixed(6)).join(","));
    }
    expect(set.size).toBe(26);
    expect(dirDesdeCubo([0.1, 0.1, 0.2])).toBeNull();
  });
  it("encuadre: la esfera del bbox cabe", () => {
    const b = bboxDe([[0, 0, 0], [10, 10, 10]]);
    expect(centroBBox(b)).toEqual([5, 5, 5]);
    const d = distanciaEncuadre(b, (50 * Math.PI) / 180, 1.5);
    expect(d * Math.sin((50 * Math.PI) / 360)).toBeGreaterThan(radioBBox(b));
  });
});

describe("fusión por capa y búsqueda de rango", () => {
  const tri = (jej_id: string, capa: string, n: number): Pieza => ({
    jej_id,
    capa,
    posiciones: new Float32Array(Array.from({ length: n * 3 * 3 }, (_, i) => i)),
    indices: new Uint32Array(Array.from({ length: n * 3 }, (_, i) => i)),
  });
  const capas = fusionar([tri("B", "hdpe", 2), tri("A", "hdpe", 3), tri("C", "valvula", 1)]);
  it("agrupa por capa y ordena por jej_id", () => {
    expect(capas.map((c) => c.capa)).toEqual(["hdpe", "valvula"]);
    expect(capas[0].rangos).toEqual([
      { jej_id: "A", ini: 0, n: 3 },
      { jej_id: "B", ini: 3, n: 2 },
    ]);
  });
  it("desplaza los índices de cada pieza", () => {
    const h = capas[0];
    expect(h.indices[9]).toBe(9); // primera cara de B: índice local 0 + 9 vértices de A
    expect(h.indices.length).toBe(15);
  });
  it("buscarRango por búsqueda binaria", () => {
    const r = capas[0].rangos;
    expect(buscarRango(r, 0)!.jej_id).toBe("A");
    expect(buscarRango(r, 2)!.jej_id).toBe("A");
    expect(buscarRango(r, 3)!.jej_id).toBe("B");
    expect(buscarRango(r, 4)!.jej_id).toBe("B");
    expect(buscarRango(r, 5)).toBeNull();
    expect(buscarRango(r, -1)).toBeNull();
  });
});

describe("ejes: rotar la raíz +π/2 en X equivale a glbAEscena (README §3.2)", () => {
  it("coincide para puntos arbitrarios", () => {
    const m = new THREE.Matrix4().makeRotationX(Math.PI / 2);
    for (const g of [[1, 2, 3], [0, 0, 1000], [-523456.789, 10, 987654.321]] as Vec3[]) {
      const v = new THREE.Vector3(...g).applyMatrix4(m);
      const s = glbAEscena(g);
      expect(v.x).toBeCloseTo(s[0], 6);
      expect(v.y).toBeCloseTo(s[1], 6);
      expect(v.z).toBeCloseTo(s[2], 6);
    }
  });
});
