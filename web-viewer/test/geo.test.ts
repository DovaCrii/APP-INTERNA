import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import {
  RTC_RADIO_MAX_MM,
  aRtcFloat32,
  cotaErrorFloat32Mm,
  escenaAProyectado,
  glbAEscena,
  glbAProyectado,
  proyectadoAEscena,
  proyectadoAGlb,
  rtcDentroDePresupuesto,
  type Marco,
  type Vec3,
} from "../src/geo-core/geo";

const G = JSON.parse(
  readFileSync(resolve(__dirname, "../../contracts/fixtures/geo/golden_geo.json"), "utf-8"),
);
const MARCOS: Record<string, Marco> = G.marcos;
const TOL_MM: number = G.tolerancia_mm;

function mulberry32(seed: number) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

describe("geo-core TS: golden compartido con Python", () => {
  for (const c of G.glb_a_proyectado) {
    it(`glb->proyectado ${c.id}`, () => {
      const m = MARCOS[c.marco];
      expect(glbAEscena(c.glb_mm as Vec3).map((v, i) => Math.abs(v - c.escena_mm[i])).every((d) => d < 1e-9)).toBe(true);
      const u = glbAProyectado(c.glb_mm as Vec3, m);
      u.forEach((v, i) => expect(Math.abs(v - c.proyectado_m[i]) * 1000).toBeLessThanOrEqual(TOL_MM));
    });
  }

  for (const c of G.proyectado_a_glb) {
    it(`proyectado->glb ${c.id}`, () => {
      const m = MARCOS[c.marco];
      const s = proyectadoAEscena(c.proyectado_m as Vec3, m);
      s.forEach((v, i) => expect(Math.abs(v - c.escena_mm[i])).toBeLessThanOrEqual(TOL_MM));
      const g = proyectadoAGlb(c.proyectado_m as Vec3, m);
      g.forEach((v, i) => expect(Math.abs(v - c.glb_mm[i])).toBeLessThanOrEqual(TOL_MM));
    });
  }

  it("R1 calculo manual", () => {
    const u = escenaAProyectado([1000, 2000, 500], MARCOS.M1);
    expect(Math.abs(u[0] - 489572.866078993623)).toBeLessThan(1e-9);
    expect(Math.abs(u[1] - 7456837.231157987)).toBeLessThan(1e-9);
    expect(Math.abs(u[2] - 2230.5)).toBeLessThan(1e-12);
  });

  for (const nombre of G.ida_y_vuelta.marcos as string[]) {
    it(`ida y vuelta 1000 puntos ${nombre}`, () => {
      const cfg = G.ida_y_vuelta;
      const rnd = mulberry32(cfg.semilla);
      const [lo, hi] = cfg.rango_escena_mm as [number, number];
      const m = MARCOS[nombre];
      let maxErr = 0;
      for (let i = 0; i < cfg.n_puntos; i++) {
        const s: Vec3 = [lo + rnd() * (hi - lo), lo + rnd() * (hi - lo), lo + rnd() * (hi - lo)];
        const back = proyectadoAEscena(escenaAProyectado(s, m), m);
        maxErr = Math.max(maxErr, Math.abs(back[0] - s[0]), Math.abs(back[1] - s[1]), Math.abs(back[2] - s[2]));
      }
      expect(maxErr).toBeLessThan(cfg.error_max_mm);
    });
  }

  for (const c of G.rtc_float32) {
    it(`rtc float32 ${c.id}`, () => {
      const d = Math.abs(c.valor_mm - c.centro_mm);
      expect(cotaErrorFloat32Mm(d)).toBeCloseTo(c.cota_mm, 12);
      expect(rtcDentroDePresupuesto(d)).toBe(c.dentro_presupuesto);
      if ("float32_mm" in c) {
        const r = aRtcFloat32(new Float64Array([c.valor_mm, 0, 0]), [c.centro_mm, 0, 0]);
        expect(Math.abs(r[0] - c.float32_mm)).toBeLessThan(1e-9);
        expect(Math.abs(Math.abs(r[0] - (c.valor_mm - c.centro_mm)) - c.error_mm)).toBeLessThan(1e-9);
      }
    });
  }

  it("radio maximo RTC", () => {
    expect(RTC_RADIO_MAX_MM).toBe(262143);
    expect(rtcDentroDePresupuesto(RTC_RADIO_MAX_MM)).toBe(true);
    expect(rtcDentroDePresupuesto(RTC_RADIO_MAX_MM + 1)).toBe(false);
  });
});
