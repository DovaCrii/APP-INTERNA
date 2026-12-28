// Spike E42 T0 (desechable). PotreePlugin de 3d-tiles-renderer 0.5.5 sobre un octree Potree 2 sintético.
// Escena Z-up mm como el visor; las coordenadas del octree quedan en metros proyectados.
import * as THREE from "three";
import { TilesRenderer } from "3d-tiles-renderer/three";
// @ts-expect-error 0.5.5 exporta PotreePlugin en tiempo de ejecución pero no en el index.d.ts
import { PotreePlugin } from "3d-tiles-renderer/three/plugins";

THREE.Object3D.DEFAULT_UP.set(0, 0, 1);

const q = new URLSearchParams(location.search);
const nube = q.get("nube") ?? "nube_2000000_b17";
const soloRaiz = q.has("raiz");
const conGuarda = q.get("guarda") !== "0";
const conocido = (q.get("conocido") ?? "500123.456,6300234.567,512.345").split(",").map(Number);

const errores: string[] = [];
const inicio = performance.now();
const renderer = new THREE.WebGLRenderer({ canvas: document.querySelector("canvas")!, preserveDrawingBuffer: true });
renderer.setSize(innerWidth, innerHeight, false);
const escena = new THREE.Scene();
const camara = new THREE.PerspectiveCamera(50, innerWidth / innerHeight, 1_000, 10_000_000);

const tiles = new TilesRenderer();
if (conGuarda) {
  // El lector solo mira res.ok: un 200 a una petición con Range dibujaría el archivo entero como un nodo.
  tiles.registerPlugin({
    name: "GUARDA_RANGO",
    priority: -2000,
    fetchData(url: string, opciones: RequestInit & { headers?: Record<string, string> }) {
      const rango = opciones?.headers?.Range;
      if (!rango) return null;
      return fetch(url, opciones).then((r) => {
        if (r.status === 206) return r;
        errores.push(`rango ignorado (HTTP ${r.status})`);
        return new Response(null, { status: 502 });
      });
    },
  } as never);
}
tiles.registerPlugin(new PotreePlugin({ url: `files/potree/${nube}/metadata.json` }));
tiles.errorTarget = soloRaiz ? 1e12 : 0; // 0: cargar todos los nodos visibles
tiles.lruCache.minSize = 20_000;
tiles.lruCache.maxSize = 30_000;
tiles.lruCache.minBytesSize = 2 ** 31;
tiles.lruCache.maxBytesSize = 2 ** 31;
tiles.addEventListener("load-error", (e: { error?: unknown }) => errores.push(String(e.error)));

const grupoMm = new THREE.Group();
grupoMm.scale.setScalar(1000);
grupoMm.add(tiles.group);
escena.add(grupoMm);

let centrado = false;
let primerosMs: number | null = null;

function centrar(): void {
  const caja = new THREE.Box3();
  if (!tiles.getBoundingBox(caja)) return;
  const c = caja.getCenter(new THREE.Vector3());
  tiles.group.position.copy(c).negate();
  camara.position.set(0, -1, 1_500_000);
  camara.lookAt(0, 0, 0);
  centrado = true;
}

function mallas(): THREE.Points[] {
  const r: THREE.Points[] = [];
  tiles.group.traverse((o) => {
    if ((o as THREE.Points).isPoints) r.push(o as THREE.Points);
  });
  return r;
}

function cuadro(): void {
  if (!centrado) centrar();
  camara.updateMatrixWorld();
  tiles.setCamera(camara);
  tiles.setResolutionFromRenderer(camara, renderer);
  grupoMm.updateMatrixWorld(true);
  tiles.update();
  renderer.render(escena, camara);
  if (primerosMs === null && renderer.info.render.points > 0) primerosMs = performance.now() - inicio;
  requestAnimationFrame(cuadro);
}
requestAnimationFrame(cuadro);

(window as never as { spike: unknown }).spike = {
  errores,
  estado() {
    const m = mallas();
    const s = (tiles as unknown as { stats: { downloading: number; parsing: number; queued: number } }).stats;
    let puntos = 0;
    let bytes = 0;
    for (const p of m) {
      puntos += p.geometry.attributes.position.count;
      for (const a of Object.values(p.geometry.attributes)) bytes += (a as THREE.BufferAttribute).array.byteLength;
    }
    return {
      nodos: m.length,
      puntos,
      dibujados: renderer.info.render.points,
      pendientes: s.downloading + s.parsing + s.queued,
      primerosMs,
      ms: performance.now() - inicio,
      mbGeometria: bytes / 2 ** 20,
      mbHeap: (performance as never as { memory: { usedJSHeapSize: number } }).memory.usedJSHeapSize / 2 ** 20,
    };
  },
  /** Distancia (mm) del punto conocido al vértice más cercano, reconstruido como lo deja el lector. */
  errorConocidoMm() {
    let mejor = Infinity;
    for (const p of mallas()) {
      const a = p.geometry.attributes.position as THREE.BufferAttribute;
      for (let i = 0; i < a.count; i++) {
        const dx = p.position.x + a.getX(i) - conocido[0];
        const dy = p.position.y + a.getY(i) - conocido[1];
        const dz = p.position.z + a.getZ(i) - conocido[2];
        mejor = Math.min(mejor, dx * dx + dy * dy + dz * dz);
      }
    }
    return Math.sqrt(mejor) * 1000;
  },
  pixelesPintados() {
    const gl = renderer.getContext();
    const w = gl.drawingBufferWidth;
    const h = gl.drawingBufferHeight;
    const px = new Uint8Array(w * h * 4);
    renderer.render(escena, camara);
    gl.readPixels(0, 0, w, h, gl.RGBA, gl.UNSIGNED_BYTE, px);
    let n = 0;
    for (let i = 0; i < px.length; i += 4) if (px[i] + px[i + 1] + px[i + 2] > 0) n++;
    return n;
  },
};
