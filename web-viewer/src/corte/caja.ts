// Caja de sección en E/N/EL (m). Lógica pura: convierte la caja a 6 planos world (mm relativos al centro RTC)
// usando solo las funciones existentes de geo-core (MarcoEscena → geo.ts). Efecto sobre coordenadas: ninguno.
import * as THREE from "three";
import type { MarcoEscena } from "../geo-core/marco-escena";
import type { BBox, V3 } from "../nav/vistas";

export interface Caja {
  e_min_m: number;
  e_max_m: number;
  n_min_m: number;
  n_max_m: number;
  el_min_m: number;
  el_max_m: number;
}

export const CLAVES_CAJA: ReadonlyArray<keyof Caja> = ["e_min_m", "e_max_m", "n_min_m", "n_max_m", "el_min_m", "el_max_m"];

/** Devuelve el motivo del rechazo o null si la caja es válida: seis números finitos y mínimo < máximo en cada eje. */
export function validarCaja(c: Partial<Record<keyof Caja, unknown>>, ejes: readonly [string, string, string] = ["E", "N", "EL"]): string | null {
  for (const k of CLAVES_CAJA) {
    if (typeof c[k] !== "number" || !Number.isFinite(c[k] as number)) return `${k}: falta un número válido`;
  }
  const v = c as Caja;
  if (!(v.e_min_m < v.e_max_m)) return `${ejes[0]}: el mínimo (${v.e_min_m}) debe ser menor que el máximo (${v.e_max_m})`;
  if (!(v.n_min_m < v.n_max_m)) return `${ejes[1]}: el mínimo (${v.n_min_m}) debe ser menor que el máximo (${v.n_max_m})`;
  if (!(v.el_min_m < v.el_max_m)) return `${ejes[2]}: el mínimo (${v.el_min_m}) debe ser menor que el máximo (${v.el_max_m})`;
  return null;
}

const centro = (c: Caja): V3 => [(c.e_min_m + c.e_max_m) / 2, (c.n_min_m + c.n_max_m) / 2, (c.el_min_m + c.el_max_m) / 2];

/**
 * Seis planos cuyo lado positivo es el interior de la caja (three descarta lo que queda en el lado negativo).
 * Las normales salen de los ejes E, N y EL proyectados expresados en world (incluye la rotación del marco).
 */
export function planosDeCaja(c: Caja, marco: MarcoEscena): THREE.Plane[] {
  const m = centro(c);
  const w = (u: V3) => new THREE.Vector3(...marco.proyectadoAWorld(u));
  const p0 = w(m);
  const eje = (i: 0 | 1 | 2) => {
    const u: V3 = [m[0], m[1], m[2]];
    u[i] += 1;
    return w(u).sub(p0).normalize();
  };
  const dirs = [eje(0), eje(1), eje(2)];
  const lims: Array<[number, number]> = [[c.e_min_m, c.e_max_m], [c.n_min_m, c.n_max_m], [c.el_min_m, c.el_max_m]];
  const planos: THREE.Plane[] = [];
  for (let i = 0; i < 3; i++) {
    for (const [valor, signo] of [[lims[i][0], 1], [lims[i][1], -1]] as const) {
      const u: V3 = [m[0], m[1], m[2]];
      u[i] = valor;
      planos.push(new THREE.Plane().setFromNormalAndCoplanarPoint(dirs[i].clone().multiplyScalar(signo), w(u)));
    }
  }
  return planos;
}

/** Holgura numérica (mm) solo para absorber el ruido de float64 de un punto exactamente sobre una cara; muy por debajo de 0,01 mm. */
const RUIDO_F64_MM = 1e-6;

/** Un punto está dentro si su distancia con signo a los 6 planos es >= 0 (salvo ruido de float64). */
export function dentroDeCaja(planos: readonly THREE.Plane[], p: THREE.Vector3): boolean {
  return planos.every((pl) => pl.distanceToPoint(p) >= -RUIDO_F64_MM);
}

/** Recorta el segmento ab a la caja; null si queda totalmente fuera. */
export function recortarSegmento(a: THREE.Vector3, b: THREE.Vector3, planos: readonly THREE.Plane[]): [THREE.Vector3, THREE.Vector3] | null {
  let p = a.clone();
  let q = b.clone();
  for (const pl of planos) {
    const dp = pl.distanceToPoint(p);
    const dq = pl.distanceToPoint(q);
    if (dp < 0 && dq < 0) return null;
    if (dp < 0) p = p.clone().lerp(q, dp / (dp - dq));
    else if (dq < 0) q = q.clone().lerp(p, dq / (dq - dp));
  }
  return [p, q];
}

function haciaMm(x: number, sentido: "abajo" | "arriba"): number {
  const k = x * 1000;
  const r = Math.round(k);
  if (Math.abs(k - r) < 1e-6) return r / 1000;
  return (sentido === "abajo" ? Math.floor(k) : Math.ceil(k)) / 1000;
}

/** Caja E/N/EL que contiene una caja world (se redondea hacia afuera al milímetro, la precisión mostrada). */
export function cajaDeBBox(bbox: BBox, marco: MarcoEscena): Caja {
  const mn = [Infinity, Infinity, Infinity];
  const mx = [-Infinity, -Infinity, -Infinity];
  for (const x of [bbox.min[0], bbox.max[0]]) for (const y of [bbox.min[1], bbox.max[1]]) for (const z of [bbox.min[2], bbox.max[2]]) {
    const u = marco.worldAProyectado([x, y, z]);
    for (let i = 0; i < 3; i++) {
      mn[i] = Math.min(mn[i], u[i]);
      mx[i] = Math.max(mx[i], u[i]);
    }
  }
  return {
    e_min_m: haciaMm(mn[0], "abajo"), e_max_m: haciaMm(mx[0], "arriba"),
    n_min_m: haciaMm(mn[1], "abajo"), n_max_m: haciaMm(mx[1], "arriba"),
    el_min_m: haciaMm(mn[2], "abajo"), el_max_m: haciaMm(mx[2], "arriba"),
  }; // fmt: skip
}

/** Las 12 aristas de la caja como pares de puntos world (24 puntos), para dibujarla con LineSegments. */
export function aristasCaja(c: Caja, marco: MarcoEscena): THREE.Vector3[] {
  const e = [c.e_min_m, c.e_max_m];
  const n = [c.n_min_m, c.n_max_m];
  const z = [c.el_min_m, c.el_max_m];
  const v = (i: number, j: number, k: number) => new THREE.Vector3(...marco.proyectadoAWorld([e[i], n[j], z[k]]));
  const pts: THREE.Vector3[] = [];
  for (let a = 0; a < 2; a++) for (let b = 0; b < 2; b++) {
    pts.push(v(0, a, b), v(1, a, b)); // aristas paralelas a E
    pts.push(v(a, 0, b), v(a, 1, b)); // paralelas a N
    pts.push(v(a, b, 0), v(a, b, 1)); // paralelas a EL
  }
  return pts;
}
