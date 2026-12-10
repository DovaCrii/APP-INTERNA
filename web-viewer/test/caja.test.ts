// Encargo 9 T4: caja de sección E/N/EL (m) → 6 planos world. Oráculo independiente: la pertenencia se decide en coordenadas proyectadas.
import { describe, expect, it } from "vitest";
import * as THREE from "three";
import { MarcoEscena } from "../src/geo-core/marco-escena";
import type { Marco } from "../src/geo-core/geo";
import { aristasCaja, cajaDeBBox, dentroDeCaja, planosDeCaja, recortarSegmento, validarCaja, type Caja } from "../src/corte/caja";

const MARCOS: Array<[string, Marco]> = [
  ["sin rotación", { e0_m: 300000, n0_m: 6000000, h0_m: 100, rotacion_deg: 0, factor_escala: 1 }],
  ["rotado 30° y k = 1,0002", { e0_m: 489573, n0_m: 7456835, h0_m: 2230, rotacion_deg: 30, factor_escala: 1.0002 }],
];
const CENTRO: [number, number, number] = [1234.5, -987.25, 4321.125];
const CAJA = (m: Marco): Caja => ({
  e_min_m: m.e0_m + 10, e_max_m: m.e0_m + 20,
  n_min_m: m.n0_m - 5, n_max_m: m.n0_m + 15,
  el_min_m: m.h0_m - 1, el_max_m: m.h0_m + 2,
}); // fmt: skip

const dentroProyectado = (u: readonly number[], c: Caja) =>
  u[0] >= c.e_min_m && u[0] <= c.e_max_m && u[1] >= c.n_min_m && u[1] <= c.n_max_m && u[2] >= c.el_min_m && u[2] <= c.el_max_m;

describe("validarCaja", () => {
  const ok: Caja = { e_min_m: 0, e_max_m: 1, n_min_m: 0, n_max_m: 1, el_min_m: 0, el_max_m: 1 };
  it("acepta una caja válida", () => expect(validarCaja(ok)).toBeNull());
  it("rechaza mínimo > máximo en cada eje", () => {
    expect(validarCaja({ ...ok, e_min_m: 2 })).toContain("E:");
    expect(validarCaja({ ...ok, n_min_m: 2 })).toContain("N:");
    expect(validarCaja({ ...ok, el_min_m: 2 })).toContain("EL:");
  });
  it("rechaza mínimo = máximo (caja sin espesor)", () => expect(validarCaja({ ...ok, el_max_m: 0 })).toContain("EL:"));
  it("rechaza NaN, infinitos, textos y faltantes", () => {
    expect(validarCaja({ ...ok, e_max_m: NaN })).toContain("e_max_m");
    expect(validarCaja({ ...ok, n_max_m: Infinity })).toContain("n_max_m");
    expect(validarCaja({ ...ok, el_min_m: "0" as unknown as number })).toContain("el_min_m");
    const { e_min_m: _omitida, ...incompleta } = ok;
    void _omitida;
    expect(validarCaja(incompleta)).toContain("e_min_m");
  });
});

for (const [nombre, marco] of MARCOS) {
  describe(`planosDeCaja (${nombre})`, () => {
    const me = new MarcoEscena(marco, CENTRO);
    const caja = CAJA(marco);
    const planos = planosDeCaja(caja, me);
    const w = (u: number[]) => new THREE.Vector3(...me.proyectadoAWorld(u as [number, number, number]));

    it("son 6 planos con normales unitarias", () => {
      expect(planos).toHaveLength(6);
      for (const p of planos) expect(p.normal.length()).toBeCloseTo(1, 12);
    });

    it("pertenencia: coincide con el oráculo en coordenadas proyectadas (malla 11×11×7 de puntos, incl. fuera por 1 mm)", () => {
      let dentro = 0;
      let fuera = 0;
      for (let i = -2; i <= 22; i += 2.4) for (let j = -8; j <= 18; j += 2.6) for (let k = -2; k <= 3; k += 0.7) {
        const u = [marco.e0_m + i, marco.n0_m + j, marco.h0_m + k];
        const esperado = dentroProyectado(u, caja);
        if (esperado) dentro++;
        else fuera++;
        expect(dentroDeCaja(planos, w(u)), u.join(",")).toBe(esperado);
      }
      expect(dentro).toBeGreaterThan(20);
      expect(fuera).toBeGreaterThan(20);
    });

    it("1 mm dentro de cada cara = dentro; 1 mm fuera = fuera", () => {
      const c = [(caja.e_min_m + caja.e_max_m) / 2, (caja.n_min_m + caja.n_max_m) / 2, (caja.el_min_m + caja.el_max_m) / 2];
      const lims: Array<[number, number, number]> = [[0, caja.e_min_m, caja.e_max_m], [1, caja.n_min_m, caja.n_max_m], [2, caja.el_min_m, caja.el_max_m]];
      for (const [i, lo, hi] of lims) {
        for (const [valor, dentroEsperado] of [[lo + 0.001, true], [lo - 0.001, false], [hi - 0.001, true], [hi + 0.001, false]] as const) {
          const u = [...c];
          u[i] = valor;
          expect(dentroDeCaja(planos, w(u)), `eje ${i} = ${valor}`).toBe(dentroEsperado);
        }
      }
    });

    it("recortarSegmento: el tramo recortado termina en las caras y cae dentro; un tramo fuera da null", () => {
      const a = w([marco.e0_m, marco.n0_m, marco.h0_m]);
      const b = w([marco.e0_m + 30, marco.n0_m, marco.h0_m]);
      const r = recortarSegmento(a, b, planos)!;
      expect(r).not.toBeNull();
      const ra = me.worldAProyectado([r[0].x, r[0].y, r[0].z]);
      const rb = me.worldAProyectado([r[1].x, r[1].y, r[1].z]);
      expect(ra[0]).toBeCloseTo(caja.e_min_m, 6);
      expect(rb[0]).toBeCloseTo(caja.e_max_m, 6);
      expect(ra[1]).toBeCloseTo(marco.n0_m, 6);
      expect(recortarSegmento(w([marco.e0_m + 30, marco.n0_m, marco.h0_m]), w([marco.e0_m + 40, marco.n0_m, marco.h0_m]), planos)).toBeNull();
      const dentroTodo = recortarSegmento(w([marco.e0_m + 12, marco.n0_m, marco.h0_m]), w([marco.e0_m + 18, marco.n0_m, marco.h0_m]), planos)!;
      expect(dentroTodo[0].distanceTo(w([marco.e0_m + 12, marco.n0_m, marco.h0_m]))).toBeLessThan(1e-9);
    });

    it("aristasCaja: 12 aristas (24 puntos), todos sobre la caja", () => {
      const pts = aristasCaja(caja, me);
      expect(pts).toHaveLength(24);
      for (const p of pts) expect(dentroDeCaja(planos, p)).toBe(true);
    });
  });
}

describe("cajaDeBBox", () => {
  it("contiene la caja world y redondea hacia afuera al milímetro (sin rotación)", () => {
    const m: Marco = { e0_m: 300000, n0_m: 6000000, h0_m: 100, rotacion_deg: 0, factor_escala: 1 };
    const me = new MarcoEscena(m, [0, 0, 0]);
    // world mm: x=1234.5678 mm → E = 300001.2345678 m ; y=-500 → N = 5999999.5 ; z=20.0004 → EL = 100.0200004
    const c = cajaDeBBox({ min: [1234.5678, -500, 20.0004], max: [2000, 100, 50] }, me);
    expect(c.e_min_m).toBe(300001.234);
    expect(c.e_max_m).toBe(300002);
    expect(c.n_min_m).toBe(5999999.5);
    expect(c.n_max_m).toBe(6000000.1);
    expect(c.el_min_m).toBe(100.02);
    expect(c.el_max_m).toBe(100.05);
    expect(validarCaja(c)).toBeNull();
  });
  it("con marco rotado la caja resultante contiene los 8 vértices", () => {
    const me = new MarcoEscena(MARCOS[1][1], CENTRO);
    const bb = { min: [-3000, -2000, -500] as [number, number, number], max: [4000, 5000, 1500] as [number, number, number] };
    const c = cajaDeBBox(bb, me);
    const planos = planosDeCaja(c, me);
    for (const x of [bb.min[0], bb.max[0]]) for (const y of [bb.min[1], bb.max[1]]) for (const z of [bb.min[2], bb.max[2]]) {
      expect(dentroDeCaja(planos, new THREE.Vector3(x, y, z))).toBe(true);
    }
  });
});
