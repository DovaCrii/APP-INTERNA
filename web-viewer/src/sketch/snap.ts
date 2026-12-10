// Snap del boceto y de la medición (README §2.7): vértice (extremos de eje y soportes) > eje > cara (superficie).
// Los ejes salen del manifiesto en float64 (props.eje_desde_m / eje_hasta_m): el snap al eje es exacto, no depende de la malla.
import * as THREE from "three";
import type { ModeloCargado } from "../models/glb";
import { pickear } from "../models/picking";
import { dentroDeCaja, recortarSegmento } from "../corte/caja";

export type ModoSnap = "Auto" | "Eje" | "Superficie";

export interface ResultadoSnap {
  tipo: "vértice" | "eje" | "cara";
  /** world (mm relativos al centro RTC) */
  punto: THREE.Vector3;
  /** jej_id de la pieza enganchada (o "") */
  pieza: string;
}

interface Segmento {
  id: string;
  a: THREE.Vector3;
  b: THREE.Vector3;
}
interface Vertice {
  id: string;
  p: THREE.Vector3;
}

const cache = new WeakMap<ModeloCargado, { segmentos: Segmento[]; vertices: Vertice[] }>();
export const RADIO_SNAP_PX = 12;

function datos(m: ModeloCargado) {
  let d = cache.get(m);
  if (d) return d;
  const segmentos: Segmento[] = [];
  const vertices: Vertice[] = [];
  const w = (u: unknown) => new THREE.Vector3(...m.marco.proyectadoAWorld(u as [number, number, number]));
  for (const e of m.elementos) {
    const desde = e.props.eje_desde_m;
    const hasta = e.props.eje_hasta_m;
    if (Array.isArray(desde) && Array.isArray(hasta)) {
      const a = w(desde);
      const b = w(hasta);
      segmentos.push({ id: e.jej_id, a, b });
      vertices.push({ id: e.jej_id, p: a }, { id: e.jej_id, p: b });
    }
    const punto = e.props.punto_m;
    if (e.tipo === "SOPORTE" && Array.isArray(punto)) vertices.push({ id: e.jej_id, p: w(punto) });
  }
  d = { segmentos, vertices };
  cache.set(m, d);
  return d;
}

function aPx(p: THREE.Vector3, cam: THREE.Camera, ancho: number, alto: number): { x: number; y: number } | null {
  const v = p.clone().project(cam);
  if (v.z < -1 || v.z > 1) return null;
  return { x: (v.x * 0.5 + 0.5) * ancho, y: (-v.y * 0.5 + 0.5) * alto };
}

/** Punto del segmento ab más cercano al rayo (origen o, dirección d unitaria). */
export function cercanoRayoSegmento(o: THREE.Vector3, d: THREE.Vector3, a: THREE.Vector3, b: THREE.Vector3): THREE.Vector3 {
  const u = b.clone().sub(a);
  const w0 = a.clone().sub(o);
  const A = u.dot(u);
  const B = u.dot(d);
  const C = d.dot(d);
  const D = u.dot(w0);
  const E = d.dot(w0);
  const den = A * C - B * B;
  const s = den < 1e-12 ? 0 : THREE.MathUtils.clamp((B * E - C * D) / den, 0, 1);
  return a.clone().addScaledVector(u, s);
}

export function buscarSnap(args: {
  modelo: ModeloCargado;
  camara: THREE.Camera;
  rayo: THREE.Raycaster;
  /** posición del cursor en px relativa al canvas */
  px: { x: number; y: number };
  ancho: number;
  alto: number;
  modo: ModoSnap;
  ignorarFondo: boolean;
  radioPx?: number;
  /** Planos de la caja de sección activa (D7): lo que queda fuera del corte no engancha. Sin planos, comportamiento original. */
  corte?: readonly THREE.Plane[] | null;
}): ResultadoSnap | null {
  const { modelo, camara, rayo, px, ancho, alto, modo, ignorarFondo } = args;
  const corte = args.corte && args.corte.length ? args.corte : null;
  const radio = args.radioPx ?? RADIO_SNAP_PX;
  const { segmentos, vertices } = datos(modelo);
  if (modo !== "Superficie") {
    let mejorV: { v: Vertice; d: number } | null = null;
    for (const v of vertices) {
      if (corte && !dentroDeCaja(corte, v.p)) continue;
      const q = aPx(v.p, camara, ancho, alto);
      if (!q) continue;
      const d = Math.hypot(q.x - px.x, q.y - px.y);
      if (d <= radio && (!mejorV || d < mejorV.d)) mejorV = { v, d };
    }
    if (mejorV) return { tipo: "vértice", punto: mejorV.v.p.clone(), pieza: mejorV.v.id };
    let mejorE: { s: Segmento; p: THREE.Vector3; d: number } | null = null;
    for (const s of segmentos) {
      const tramo = corte ? recortarSegmento(s.a, s.b, corte) : ([s.a, s.b] as [THREE.Vector3, THREE.Vector3]);
      if (!tramo) continue;
      const p = cercanoRayoSegmento(rayo.ray.origin, rayo.ray.direction, tramo[0], tramo[1]);
      const q = aPx(p, camara, ancho, alto);
      if (!q) continue;
      const d = Math.hypot(q.x - px.x, q.y - px.y);
      if (d <= radio && (!mejorE || d < mejorE.d)) mejorE = { s, p, d };
    }
    if (mejorE) return { tipo: "eje", punto: mejorE.p, pieza: mejorE.s.id };
  }
  if (modo !== "Eje") {
    const h = pickear(modelo, rayo, ignorarFondo ? new Set(["terreno", "ortofoto"]) : new Set(), corte ? (p) => dentroDeCaja(corte, p) : null);
    if (h) return { tipo: "cara", punto: h.punto, pieza: h.jej_id };
  }
  return null;
}
