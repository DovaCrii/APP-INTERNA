// Aplicación del coloreo sobre las mallas fusionadas: atributo `color` Uint8 por vértice.
// Técnica: cada pieza ocupa vértices propios (fusion.ts no comparte vértices entre piezas), así que los vértices de una pieza
// se obtienen recorriendo los índices de su rango de triángulos: no hacen falta sobremallas ni geometrías nuevas.
import * as THREE from "three";
import type { ModeloCargado } from "../models/glb";

interface Guardado {
  color: THREE.Color;
  vertexColors: boolean;
}
const base = new WeakMap<THREE.Material, Guardado>();

/** Pinta cada pieza con `colorDe(jej_id)`. Reversible con `quitarColoreo`. No crea geometrías ni mallas. */
export function aplicarColoreo(modelo: ModeloCargado, colorDe: (jej_id: string) => THREE.Color): void {
  for (const c of modelo.capas.values()) {
    const geo = c.mesh.geometry;
    const mat = c.mesh.material as THREE.MeshStandardMaterial;
    const pos = geo.getAttribute("position");
    const idx = geo.getIndex()!.array as Uint32Array;
    if (!base.has(mat)) base.set(mat, { color: mat.color.clone(), vertexColors: mat.vertexColors });
    let attr = geo.getAttribute("color") as THREE.BufferAttribute | undefined;
    if (!attr) {
      attr = new THREE.BufferAttribute(new Uint8Array(pos.count * 3), 3, true);
      geo.setAttribute("color", attr);
    }
    const datos = attr.array as Uint8Array;
    for (const r of c.rangos) {
      const col = colorDe(r.jej_id);
      const rgb = [Math.round(col.r * 255), Math.round(col.g * 255), Math.round(col.b * 255)];
      for (let t = r.ini * 3; t < (r.ini + r.n) * 3; t++) {
        const v = idx[t] * 3;
        datos[v] = rgb[0];
        datos[v + 1] = rgb[1];
        datos[v + 2] = rgb[2];
      }
    }
    attr.needsUpdate = true;
    if (!mat.vertexColors) {
      mat.vertexColors = true;
      mat.needsUpdate = true;
    }
    mat.color.set(0xffffff); // el color de la capa se multiplica con el de vértice: se neutraliza mientras dura el coloreo
  }
}

/**
 * Vuelve a las mallas al estado previo exacto (color de capa, `vertexColors` como estaba). El atributo `color` se conserva
 * (sin usar) para reutilizar su buffer en GPU: three no libera el buffer de un atributo borrado de una geometría viva.
 */
export function quitarColoreo(modelo: ModeloCargado): void {
  for (const c of modelo.capas.values()) {
    const mat = c.mesh.material as THREE.MeshStandardMaterial;
    const g = base.get(mat);
    if (g) {
      mat.color.copy(g.color);
      if (mat.vertexColors !== g.vertexColors) {
        mat.vertexColors = g.vertexColors;
        mat.needsUpdate = true;
      }
      base.delete(mat);
    }
  }
}

export function hayColoreo(modelo: ModeloCargado): boolean {
  return [...modelo.capas.values()].some((c) => (c.mesh.material as THREE.MeshStandardMaterial).vertexColors);
}
