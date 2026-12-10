// Picking por BVH sobre las mallas fusionadas (README §2.1): clic → pieza original; el grupo (válvula completa) se expande.
import * as THREE from "three";
import { buscarRango } from "./fusion";
import { colorToken } from "../ui/tokens";
import type { ModeloCargado } from "./glb";

export interface Impacto {
  jej_id: string;
  /** jej_id de toda la selección (incluye el grupo: cuerpo + actuador de una válvula). */
  ids: string[];
  capa: string;
  /** Punto del impacto en world (mm relativos al centro RTC). */
  punto: THREE.Vector3;
  distancia: number;
}

/**
 * `dentro` (opcional): con la caja de sección activa decide si un punto de impacto (world, mm) está dentro del corte.
 * Sin `dentro` el comportamiento es el de siempre (primer impacto por capa); con `dentro` se salta lo recortado.
 */
export function pickear(
  modelo: ModeloCargado,
  rayo: THREE.Raycaster,
  excluirCapas: ReadonlySet<string> = new Set(),
  dentro: ((p: THREE.Vector3) => boolean) | null = null,
): Impacto | null {
  (rayo as any).firstHitOnly = !dentro;
  let mejor: Impacto | null = null;
  for (const [capa, c] of modelo.capas) {
    if (!c.mesh.visible || excluirCapas.has(capa)) continue;
    const hits = rayo.intersectObject(c.mesh, false);
    const h = dentro ? hits.find((x) => x.faceIndex != null && dentro(x.point)) : hits[0];
    if (!h || h.faceIndex == null) continue;
    const r = buscarRango(c.rangos, h.faceIndex);
    if (!r) continue;
    if (!mejor || h.distance < mejor.distancia) {
      const el = modelo.porId.get(r.jej_id);
      // La pieza tocada va primero (el panel de propiedades muestra la primera); el resto del grupo la sigue.
      const grupo = el?.grupo ? (modelo.grupos.get(el.grupo) ?? []) : [];
      const ids = [r.jej_id, ...grupo.filter((x) => x !== r.jej_id)];
      mejor = { jej_id: r.jej_id, ids, capa, punto: h.point.clone(), distancia: h.distance };
    }
  }
  return mejor;
}

/** Malla de resalte con las caras de los elementos seleccionados (comparte el atributo de posición). */
export function construirResalte(modelo: ModeloCargado, ids: readonly string[], planos: THREE.Plane[] | null = null): THREE.Mesh[] {
  const mallas: THREE.Mesh[] = [];
  const conjunto = new Set(ids);
  for (const c of modelo.capas.values()) {
    const indicesFuente = c.mesh.geometry.getIndex()!.array as Uint32Array;
    const sel: number[] = [];
    for (const r of c.rangos) {
      if (!conjunto.has(r.jej_id)) continue;
      for (let t = r.ini; t < r.ini + r.n; t++) sel.push(indicesFuente[3 * t], indicesFuente[3 * t + 1], indicesFuente[3 * t + 2]);
    }
    if (!sel.length) continue;
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", c.mesh.geometry.getAttribute("position"));
    g.setIndex(sel);
    g.computeVertexNormals();
    const m = new THREE.Mesh(
      g,
      new THREE.MeshBasicMaterial({
        color: colorToken("escena-resalte"),
        side: THREE.DoubleSide,
        polygonOffset: true,
        polygonOffsetFactor: -2,
        polygonOffsetUnits: -2,
        clippingPlanes: planos,
      }),
    );
    m.name = "resalte";
    mallas.push(m);
  }
  return mallas;
}
