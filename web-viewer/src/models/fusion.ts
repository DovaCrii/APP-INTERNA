// Fusión de piezas por capa con rango de caras por pieza (README §2.1) y búsqueda de rango para el picking.
export interface Pieza {
  jej_id: string;
  capa: string;
  /** Posiciones absolutas relativas al centro RTC (float32, x,y,z). */
  posiciones: Float32Array;
  /** Triángulos con índices locales a la pieza. */
  indices: Uint32Array;
}

export interface Rango {
  jej_id: string;
  /** Índice del primer triángulo en la geometría fusionada. */
  ini: number;
  /** Cantidad de triángulos. */
  n: number;
}

export interface CapaFusionada {
  capa: string;
  posiciones: Float32Array;
  indices: Uint32Array;
  rangos: Rango[];
}

export function fusionar(piezas: Pieza[]): CapaFusionada[] {
  const porCapa = new Map<string, Pieza[]>();
  for (const p of [...piezas].sort((a, b) => (a.jej_id < b.jej_id ? -1 : 1))) {
    if (!porCapa.has(p.capa)) porCapa.set(p.capa, []);
    porCapa.get(p.capa)!.push(p);
  }
  const out: CapaFusionada[] = [];
  for (const [capa, lista] of [...porCapa.entries()].sort()) {
    const nv = lista.reduce((s, p) => s + p.posiciones.length / 3, 0);
    const ni = lista.reduce((s, p) => s + p.indices.length, 0);
    const posiciones = new Float32Array(nv * 3);
    const indices = new Uint32Array(ni);
    const rangos: Rango[] = [];
    let ov = 0;
    let oi = 0;
    for (const p of lista) {
      posiciones.set(p.posiciones, ov * 3);
      for (let i = 0; i < p.indices.length; i++) indices[oi + i] = p.indices[i] + ov;
      rangos.push({ jej_id: p.jej_id, ini: oi / 3, n: p.indices.length / 3 });
      ov += p.posiciones.length / 3;
      oi += p.indices.length;
    }
    out.push({ capa, posiciones, indices, rangos });
  }
  return out;
}

/** Búsqueda binaria del rango que contiene la cara `faceIndex`. */
export function buscarRango(rangos: Rango[], faceIndex: number): Rango | null {
  let lo = 0;
  let hi = rangos.length - 1;
  while (lo <= hi) {
    const mid = (lo + hi) >> 1;
    const r = rangos[mid];
    if (faceIndex < r.ini) hi = mid - 1;
    else if (faceIndex >= r.ini + r.n) lo = mid + 1;
    else return r;
  }
  return null;
}
