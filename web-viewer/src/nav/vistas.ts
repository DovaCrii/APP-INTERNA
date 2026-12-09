// Matemática pura de vistas de cámara (README §2.2). Sistema Z-up. Interpretaciones [S]: Frontal = cámara al sur mirando al norte;
// Lateral = cámara al este mirando al oeste; Iso SO = cámara en (−E, −N, +Z).
export type V3 = [number, number, number];
export type PresetVista = "1" | "2" | "3" | "0";

export interface DirVista {
  /** Dirección unitaria desde el objetivo hacia la cámara. */
  dir: V3;
  up: V3;
}

function unit(v: V3): V3 {
  const l = Math.hypot(v[0], v[1], v[2]);
  return [v[0] / l, v[1] / l, v[2] / l];
}

export function dirPreset(p: PresetVista): DirVista {
  switch (p) {
    case "1": // Planta
      return { dir: [0, 0, 1], up: [0, 1, 0] };
    case "2": // Frontal
      return { dir: [0, -1, 0], up: [0, 0, 1] };
    case "3": // Lateral
      return { dir: [1, 0, 0], up: [0, 0, 1] };
    default: // Iso SO
      return { dir: unit([-1, -1, 1]), up: [0, 0, 1] };
  }
}

/** Dirección desde un punto local del ViewCube (cada componente en [-1,1]): cara, arista o esquina (26 zonas). */
export function dirDesdeCubo(local: V3, umbral = 0.6): V3 | null {
  const c: V3 = [0, 0, 0];
  for (let i = 0; i < 3; i++) c[i] = Math.abs(local[i]) > umbral ? Math.sign(local[i]) : 0;
  if (c[0] === 0 && c[1] === 0 && c[2] === 0) return null;
  return unit(c);
}

export interface BBox {
  min: V3;
  max: V3;
}

export function bboxDe(puntos: V3[]): BBox {
  const min: V3 = [Infinity, Infinity, Infinity];
  const max: V3 = [-Infinity, -Infinity, -Infinity];
  for (const p of puntos) for (let i = 0; i < 3; i++) {
    min[i] = Math.min(min[i], p[i]);
    max[i] = Math.max(max[i], p[i]);
  }
  return { min, max };
}

export function centroBBox(b: BBox): V3 {
  return [(b.min[0] + b.max[0]) / 2, (b.min[1] + b.max[1]) / 2, (b.min[2] + b.max[2]) / 2];
}

export function radioBBox(b: BBox): number {
  return Math.hypot(b.max[0] - b.min[0], b.max[1] - b.min[1], b.max[2] - b.min[2]) / 2;
}

/** Distancia cámara-objetivo para que la esfera del bbox quepa con 10 % de margen. */
export function distanciaEncuadre(b: BBox, fovVerticalRad: number, aspecto: number): number {
  const r = Math.max(radioBBox(b), 1e-6);
  const fovH = 2 * Math.atan(Math.tan(fovVerticalRad / 2) * aspecto);
  const fov = Math.min(fovVerticalRad, fovH);
  return (r / Math.sin(fov / 2)) * 1.1;
}
