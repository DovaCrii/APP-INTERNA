// Medición pura en coordenadas proyectadas (E, N, EL en m). README §2.2: distancia 3D, horizontal, ΔE, ΔN, ΔZ y pendiente.
import type { Vec3 } from "../geo-core/geo";

export interface Medicion {
  a: Vec3;
  b: Vec3;
  L3d_m: number;
  Lh_m: number;
  dE_m: number;
  dN_m: number;
  dZ_m: number;
  /** 100·ΔZ/Lh; null si Lh < 1e-6 (misma convención que server/jej_kernel/ruta.py). */
  pend_pct: number | null;
}

export function medir(a: Vec3, b: Vec3): Medicion {
  const dE = b[0] - a[0];
  const dN = b[1] - a[1];
  const dZ = b[2] - a[2];
  const Lh = Math.hypot(dE, dN);
  return {
    a,
    b,
    L3d_m: Math.sqrt(Lh * Lh + dZ * dZ),
    Lh_m: Lh,
    dE_m: dE,
    dN_m: dN,
    dZ_m: dZ,
    pend_pct: Lh < 1e-6 ? null : (100 * dZ) / Lh,
  };
}
