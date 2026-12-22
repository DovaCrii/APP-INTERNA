// Composición del vínculo entre marcos (ADR 0032 §5), fuera de geo-core. Mismas fórmulas que
// server/jej_kernel/vinculo.py (similitud 2D + Δh), en float64; la paridad la fija test/vinculo.test.ts.
// NO es una transformación geodésica rigurosa y el visor nunca transforma CRS.
import type { Marco, Vec3 } from "../geo-core/geo";

export interface ParametrosVinculo {
  traslacion_e_m: number;
  traslacion_n_m: number;
  delta_h_m: number;
  rotacion_deg: number;
  factor_escala: number;
}

/** H sobre un punto (E, N, EL) del marco de origen → marco de destino. */
export function aplicarVinculo(par: ParametrosVinculo, p: Vec3): Vec3 {
  const t = (par.rotacion_deg * Math.PI) / 180;
  const a = par.factor_escala * Math.cos(t);
  const b = par.factor_escala * Math.sin(t);
  return [par.traslacion_e_m + a * p[0] - b * p[1], par.traslacion_n_m + b * p[0] + a * p[1], p[2] + par.delta_h_m];
}

/** Ángulo a (-180, 180]. */
function envolverDeg(x: number): number {
  const y = x % 360;
  return y <= -180 ? y + 360 : y > 180 ? y - 360 : y;
}

/** Marco escena → destino: k' = kH·kL, θ' = θH + θL, origen' = H(origen L), H0' = H0L + Δh. */
export function componer(marcoL: Marco, par: ParametrosVinculo): Marco {
  const [e, n] = aplicarVinculo(par, [marcoL.e0_m, marcoL.n0_m, marcoL.h0_m]);
  return {
    e0_m: e,
    n0_m: n,
    h0_m: marcoL.h0_m + par.delta_h_m,
    rotacion_deg: envolverDeg(marcoL.rotacion_deg + par.rotacion_deg),
    factor_escala: marcoL.factor_escala * par.factor_escala,
  };
}
