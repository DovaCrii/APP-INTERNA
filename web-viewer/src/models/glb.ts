// Carga de GLB + manifiesto + meta → modelo con geometría fusionada por capa (README §2.1 y §3).
import * as THREE from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { computeBoundsTree, disposeBoundsTree, acceleratedRaycast } from "three-mesh-bvh";
import { glbAEscena, RTC_RADIO_MAX_MM, type Marco, type Vec3 } from "../geo-core/geo";
import { MarcoEscena } from "../geo-core/marco-escena";
import { bboxDe, type BBox } from "../nav/vistas";
import { colorToken } from "../ui/tokens";
import { fusionar, type Pieza, type Rango } from "./fusion";

// Raycast acelerado por BVH (picking rápido sobre mallas fusionadas).
(THREE.BufferGeometry.prototype as any).computeBoundsTree = computeBoundsTree;
(THREE.BufferGeometry.prototype as any).disposeBoundsTree = disposeBoundsTree;
(THREE.Mesh.prototype as any).raycast = acceleratedRaycast;

export interface ElementoModelo {
  jej_id: string;
  nodo: string;
  capa: string;
  tipo: string;
  grupo: string | null;
  desc: string;
  ifc_guid: string | null;
  props: Record<string, unknown>;
}

export interface CapaCargada {
  capa: string;
  mesh: THREE.Mesh;
  rangos: Rango[];
}

export interface ModeloCargado {
  id: string;
  version: number;
  elementos: ElementoModelo[];
  porId: Map<string, ElementoModelo>;
  grupos: Map<string, string[]>;
  capas: Map<string, CapaCargada>;
  marco: MarcoEscena;
  /** Caja del modelo en world (mm relativos al centro RTC). */
  bbox: BBox;
  bytes: number;
  /** SHA-256 del route-model del que salió el modelo (manifiesto.origen); vincula el modelo con un lado de la comparación C1. */
  routeSha256: string | null;
}

export interface SceneConfig {
  schema: string;
  linea: string;
  version: number;
  titulo?: string;
  modelo: { glb: string; meta: string; manifiesto: string };
  georeference: string;
  capas: { k: string; label: string; color: string; opacidad: number }[];
  vistas: { k: string; label: string; pos: Vec3; mira: Vec3; proyeccion: "perspectiva" | "ortografica" }[];
  planos: unknown[];
}

/** Registro de peticiones de red a GLB (prueba del caché de 3 modelos). */
export const peticionesGlb: string[] = [];

async function jsonDe(url: string): Promise<any> {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`HTTP ${r.status} en ${url}`);
  return r.json();
}

async function bytesDe(url: string, progreso: (frac: number) => void): Promise<ArrayBuffer> {
  peticionesGlb.push(url);
  const r = await fetch(url);
  if (!r.ok || !r.body) throw new Error(`HTTP ${r.status} en ${url}`);
  const total = Number(r.headers.get("Content-Length") ?? 0);
  const lector = r.body.getReader();
  const partes: Uint8Array[] = [];
  let leidos = 0;
  for (;;) {
    const { done, value } = await lector.read();
    if (done) break;
    partes.push(value);
    leidos += value.length;
    if (total) progreso(Math.min(1, leidos / total));
  }
  const out = new Uint8Array(leidos);
  let o = 0;
  for (const p of partes) {
    out.set(p, o);
    o += p.length;
  }
  progreso(1);
  return out.buffer;
}

export async function cargarModelo(
  baseUrl: string,
  cfg: SceneConfig,
  marcoGeo: Marco,
  progreso: (frac: number) => void,
): Promise<ModeloCargado> {
  const [manifiesto, meta] = await Promise.all([
    jsonDe(`${baseUrl}/${cfg.modelo.manifiesto}`),
    jsonDe(`${baseUrl}/${cfg.modelo.meta}`),
  ]);
  const buf = await bytesDe(`${baseUrl}/${cfg.modelo.glb}`, progreso);
  const gltf = await new GLTFLoader().parseAsync(buf, "");

  type Cruda = { el: ElementoModelo; sceneMm: Float64Array; indices: Uint32Array };
  // GLTFLoader "sanea" los nombres de nodo (quita '.', ' ' y otros): la clave segura es extras.jej_id,
  // no el nombre. Por eso el nombre de la malla es solo una etiqueta (ADR 0005).
  const porId = new Map<string, any>(manifiesto.elementos.map((e: any) => [e.jej_id, e]));
  const crudas: Cruda[] = [];
  const min: Vec3 = [Infinity, Infinity, Infinity];
  const max: Vec3 = [-Infinity, -Infinity, -Infinity];
  const mn = min as unknown as number[];
  const mx = max as unknown as number[];
  gltf.scene.traverse((o) => {
    const m = o as THREE.Mesh;
    if (!m.isMesh) return;
    const e = porId.get(m.userData?.jej_id);
    if (!e) throw new Error(`nodo GLB sin entrada en el manifiesto: ${m.name} (jej_id=${m.userData?.jej_id})`);
    const pos = m.geometry.getAttribute("position");
    const t = m.position; // traslación en doble precisión (Y-up, mm)
    const abs = new Float64Array(pos.count * 3);
    for (let i = 0; i < pos.count; i++) {
      const s = glbAEscena([pos.getX(i) + t.x, pos.getY(i) + t.y, pos.getZ(i) + t.z]);
      abs[3 * i] = s[0];
      abs[3 * i + 1] = s[1];
      abs[3 * i + 2] = s[2];
      for (let k = 0; k < 3; k++) {
        if (s[k] < mn[k]) mn[k] = s[k];
        if (s[k] > mx[k]) mx[k] = s[k];
      }
    }
    const idx = m.geometry.getIndex();
    if (!idx) throw new Error(`nodo GLB sin índices: ${m.name}`);
    const props = (e.props ?? {}) as Record<string, unknown>;
    crudas.push({
      el: {
        jej_id: e.jej_id,
        nodo: e.nodo_glb,
        capa: e.capa,
        tipo: e.tipo,
        grupo: (props.grupo as string | null) ?? null,
        desc: meta[e.nodo_glb]?.d ?? "",
        ifc_guid: e.ifc_guid ?? null,
        props,
      },
      sceneMm: abs,
      indices: Uint32Array.from(idx.array as ArrayLike<number>),
    });
  });
  if (crudas.length !== manifiesto.elementos.length) {
    throw new Error(`el GLB tiene ${crudas.length} piezas y el manifiesto ${manifiesto.elementos.length}`);
  }

  // Centro RTC en float64; cada pieza se guarda en float32 relativa a ese centro.
  const centro: Vec3 = [(min[0] + max[0]) / 2, (min[1] + max[1]) / 2, (min[2] + max[2]) / 2];
  const radio = Math.max(max[0] - min[0], max[1] - min[1], max[2] - min[2]) / 2;
  if (radio > RTC_RADIO_MAX_MM) {
    console.info(`modelo de ${(radio / 1000).toFixed(1)} m de radio: sobre el presupuesto RTC de float32; falta partir en teselas`);
  }
  const marco = new MarcoEscena(marcoGeo, centro);
  const piezas: Pieza[] = crudas.map((c) => {
    const f32 = new Float32Array(c.sceneMm.length);
    for (let i = 0; i < c.sceneMm.length; i += 3) {
      f32[i] = c.sceneMm[i] - centro[0];
      f32[i + 1] = c.sceneMm[i + 1] - centro[1];
      f32[i + 2] = c.sceneMm[i + 2] - centro[2];
    }
    return { jej_id: c.el.jej_id, capa: c.el.capa, posiciones: f32, indices: c.indices };
  });

  const colores = new Map(cfg.capas.map((c) => [c.k, c]));
  const capas = new Map<string, CapaCargada>();
  for (const f of fusionar(piezas)) {
    const g = new THREE.BufferGeometry();
    g.setAttribute("position", new THREE.BufferAttribute(f.posiciones, 3));
    g.setIndex(new THREE.BufferAttribute(f.indices, 1));
    g.computeVertexNormals();
    // indirect: el BVH NO reordena el buffer de índices; sin esto el faceIndex del picking y los rangos por pieza
    // quedarían desfasados (bug encontrado en el E2E de picking).
    (g as any).computeBoundsTree({ indirect: true });
    const c = colores.get(f.capa);
    const mat = new THREE.MeshStandardMaterial({
      color: c?.color ? new THREE.Color(c.color) : colorToken("cat-sin-dato"),
      roughness: 0.8,
      metalness: 0.1,
      side: THREE.DoubleSide,
      opacity: c?.opacidad ?? 1,
      transparent: (c?.opacidad ?? 1) < 1,
    });
    const mesh = new THREE.Mesh(g, mat);
    mesh.name = `capa:${f.capa}`;
    capas.set(f.capa, { capa: f.capa, mesh, rangos: f.rangos });
  }

  const elementos = crudas.map((c) => c.el).sort((a, b) => (a.jej_id < b.jej_id ? -1 : 1));
  const grupos = new Map<string, string[]>();
  for (const e of elementos) {
    if (e.grupo) grupos.set(e.grupo, [...(grupos.get(e.grupo) ?? []), e.jej_id]);
  }
  const bbox = bboxDe([[...marco.aWorld(min)] as [number, number, number], [...marco.aWorld(max)] as [number, number, number]]);
  return {
    id: `${cfg.linea}:v${cfg.version}`,
    version: cfg.version,
    elementos,
    porId: new Map(elementos.map((e) => [e.jej_id, e])),
    grupos,
    capas,
    marco,
    bbox,
    bytes: buf.byteLength,
    routeSha256: typeof manifiesto.origen?.route_sha256 === "string" ? manifiesto.origen.route_sha256 : null,
  };
}

export function liberar(m: ModeloCargado): void {
  for (const c of m.capas.values()) {
    (c.mesh.geometry as any).disposeBoundsTree?.();
    c.mesh.geometry.dispose();
    (c.mesh.material as THREE.Material).dispose();
  }
}
