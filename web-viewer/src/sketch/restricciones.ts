// Restricciones de eje y plano de trabajo del boceto (README §2.7). Los significados exactos son [S] (ver docs/visor/CONTRATO_FUNCIONAL.md).
import type { Vec3 } from "../geo-core/geo";

export type Restriccion = "ninguna" | "E" | "N" | "Z" | "perp" | "orto";
export type PlanoTrabajo = "A" | "H" | "V";

/**
 * E/N/Z: solo varía ese eje respecto del punto previo.
 * perp: perpendicular EN PLANTA al tramo anterior (conserva ΔZ del cursor).
 * orto: eje dominante entre E, N y Z (cuadrícula) [S].
 */
export function aplicarRestriccion(r: Restriccion, prev: Vec3, p: Vec3, dirPrevHoriz?: [number, number]): Vec3 {
  const d: Vec3 = [p[0] - prev[0], p[1] - prev[1], p[2] - prev[2]];
  switch (r) {
    case "E":
      return [p[0], prev[1], prev[2]];
    case "N":
      return [prev[0], p[1], prev[2]];
    case "Z":
      return [prev[0], prev[1], p[2]];
    case "orto": {
      const a = d.map(Math.abs);
      const k = a.indexOf(Math.max(...a));
      const out: [number, number, number] = [prev[0], prev[1], prev[2]];
      out[k] = p[k];
      return out;
    }
    case "perp": {
      if (!dirPrevHoriz) return p;
      const l = Math.hypot(dirPrevHoriz[0], dirPrevHoriz[1]);
      if (l < 1e-12) return p;
      const px = -dirPrevHoriz[1] / l;
      const py = dirPrevHoriz[0] / l;
      const proy = d[0] * px + d[1] * py;
      return [prev[0] + px * proy, prev[1] + py * proy, p[2]];
    }
    default:
      return p;
  }
}

export interface Rayo {
  origen: Vec3;
  dir: Vec3;
}

/**
 * Intersección del rayo con el plano de trabajo.
 * H: plano horizontal a la cota del último punto. V: plano vertical que contiene el último tramo
 * (o, sin tramo previo, el perpendicular a la dirección horizontal de la cámara). A: H si no hay otro dato (la superficie la resuelve el snap).
 */
export function intersectarPlano(
  rayo: Rayo,
  modo: PlanoTrabajo,
  prev: Vec3,
  dirPrevHoriz?: [number, number],
  dirCamHoriz?: [number, number],
): Vec3 | null {
  let punto = prev;
  let normal: Vec3;
  if (modo === "V") {
    const h = dirPrevHoriz ?? dirCamHoriz ?? [1, 0];
    const l = Math.hypot(h[0], h[1]) || 1;
    // normal horizontal perpendicular a la dirección del plano
    normal = dirPrevHoriz ? [-h[1] / l, h[0] / l, 0] : [h[0] / l, h[1] / l, 0];
  } else {
    normal = [0, 0, 1];
  }
  const den = normal[0] * rayo.dir[0] + normal[1] * rayo.dir[1] + normal[2] * rayo.dir[2];
  if (Math.abs(den) < 1e-12) return null;
  const t = ((punto[0] - rayo.origen[0]) * normal[0] + (punto[1] - rayo.origen[1]) * normal[1] + (punto[2] - rayo.origen[2]) * normal[2]) / den;
  if (t < 0) return null;
  return [rayo.origen[0] + rayo.dir[0] * t, rayo.origen[1] + rayo.dir[1] * t, rayo.origen[2] + rayo.dir[2] * t];
}
