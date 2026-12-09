// geo-core (TS). Mismas definiciones que server/jej_kernel/geo.py. NO valida EPSG ni datum.
export type Vec3 = readonly [number, number, number];

export interface Marco {
  e0_m: number;
  n0_m: number;
  h0_m: number;
  rotacion_deg: number;
  factor_escala: number;
}

export const RTC_RADIO_MAX_MM = 262143.0;

function cs(m: Marco): [number, number] {
  const t = (m.rotacion_deg * Math.PI) / 180;
  return [Math.cos(t), Math.sin(t)];
}

export function glbAEscena(g: Vec3): Vec3 {
  return [g[0], -g[2], g[1]];
}

export function escenaAGlb(s: Vec3): Vec3 {
  return [s[0], s[2], -s[1]];
}

export function escenaAProyectado(s: Vec3, m: Marco): Vec3 {
  const [c, sn] = cs(m);
  const e = m.e0_m + (m.factor_escala * (c * s[0] - sn * s[1])) / 1000;
  const n = m.n0_m + (m.factor_escala * (sn * s[0] + c * s[1])) / 1000;
  const el = m.h0_m + s[2] / 1000;
  return [e, n, el];
}

export function proyectadoAEscena(u: Vec3, m: Marco): Vec3 {
  const [c, sn] = cs(m);
  const de = u[0] - m.e0_m;
  const dn = u[1] - m.n0_m;
  const dh = u[2] - m.h0_m;
  const sx = (1000 * (c * de + sn * dn)) / m.factor_escala;
  const sy = (1000 * (-sn * de + c * dn)) / m.factor_escala;
  return [sx, sy, 1000 * dh];
}

export function glbAProyectado(g: Vec3, m: Marco): Vec3 {
  return escenaAProyectado(glbAEscena(g), m);
}

export function proyectadoAGlb(u: Vec3, m: Marco): Vec3 {
  return escenaAGlb(proyectadoAEscena(u, m));
}

/** Resta el centro en float64 y recién entonces baja a float32. Devuelve longitud 3n. */
export function aRtcFloat32(s: Float64Array, centroMm: Vec3): Float32Array {
  const out = new Float32Array(s.length);
  for (let i = 0; i < s.length; i += 3) {
    out[i] = Math.fround(s[i] - centroMm[0]);
    out[i + 1] = Math.fround(s[i + 1] - centroMm[1]);
    out[i + 2] = Math.fround(s[i + 2] - centroMm[2]);
  }
  return out;
}

/** Media ulp de float32 en |x| = maxAbsMm: 2^(k-24) para |x| en [2^k, 2^(k+1)); 2^-24 si |x| < 1. */
export function cotaErrorFloat32Mm(maxAbsMm: number): number {
  const x = Math.abs(maxAbsMm);
  if (x < 1) return 2 ** -24;
  const k = Math.floor(Math.log2(x));
  return 2 ** (k - 24);
}

export function rtcDentroDePresupuesto(maxAbsMm: number, presupuestoMm = 0.01): boolean {
  return cotaErrorFloat32Mm(maxAbsMm) <= presupuestoMm;
}
