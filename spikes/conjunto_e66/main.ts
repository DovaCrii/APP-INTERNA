// Spike T-D0 (desechable): varias capas del visor real (Nube, Ifc) en una sola Escena.
// El origen de escena se simula sin tocar web-viewer: se entrega a cada capa una caja corrida para que su
// centro sea «centro del primero − (origen_i − origen_0)». T-D3 debe pasar ese centro de forma explícita.
import * as THREE from "three";
import "../../web-viewer/src/ui/tokens.css";
import { Escena } from "../../web-viewer/src/scene/escena";
import { Fuente } from "../../web-viewer/src/visor-datos/fuente";
import { Ifc } from "../../web-viewer/src/visor-datos/ifc";
import { leerManifiesto, type Manifiesto } from "../../web-viewer/src/visor-datos/manifiesto";
import { abrirNube, centroMm, Nube } from "../../web-viewer/src/visor-datos/nube";
import { CONOCIDOS, VERTICES_IFC } from "./datos-comunes";

interface Pedido { clase: string; d: [number, number, number] }
interface Config { capas: Pedido[]; centrarPropio?: boolean; tope?: number; cache?: { maxBytesSize: number; minBytesSize: number; minSize: number } }
interface Capa { pedido: Pedido; m: Manifiesto; capa: Nube | Ifc; rel: number[] }

const canvas = document.querySelector("canvas")!;
const esc = new Escena(canvas);
const capas: Capa[] = [];
const errores: string[] = [];
let centro0: number[] = [0, 0, 0]; // mm

async function cargar(c: Config): Promise<void> {
  let origen0: number[] | null = null;
  for (const pedido of c.capas) {
    const fuente = new Fuente(new URL(`/p/${pedido.clase}/${pedido.d.join("_")}/`, location.href).href, (e) => errores.push(e.message));
    const propio = leerManifiesto(await fuente.json("paquete.json"));
    origen0 ??= propio.origen_local_m;
    if (!capas.length) centro0 = centroMm(propio);
    const rel = propio.origen_local_m.map((v, i) => v - origen0![i]);
    const cp = centroMm(propio);
    const corrimiento = c.centrarPropio ? [0, 0, 0] : [0, 1, 2].map((i) => (centro0[i] - rel[i] * 1000 - cp[i]) / 1000);
    const mover = (v: number[]) => v.map((x, i) => x + corrimiento[i]) as [number, number, number];
    const m: Manifiesto = { ...propio, caja_local_m: { min: mover(propio.caja_local_m.min), max: mover(propio.caja_local_m.max) } };
    const capa = m.tipo === "NUBE" ? await abrirNube(esc, fuente, m) : new Ifc(esc, fuente, m);
    if (c.cache) Object.assign(capa.tiles.lruCache, c.cache);
    capa.tiles.addEventListener("load-error", (e: { error?: unknown }) => errores.push(String(e.error)));
    capas.push({ pedido, m, capa, rel });
  }
  const nubes = capas.flatMap((x) => (x.capa instanceof Nube ? [x.capa] : []));
  if (c.tope) for (const n of nubes) n.fijarTope(c.tope / nubes.length);
  for (const n of nubes) n.realzar("suave");
  esc.persp.position.set(0, -60_000, 60_000);
  esc.persp.lookAt(0, 0, 0);
  esc.persp.updateMatrixWorld(true);
  capas.forEach((x) => x.capa.actualizar()); // pide las raíces
}

const cuadro = () => new Promise<void>((r) => requestAnimationFrame(() => r()));

/** Espera a que ninguna capa cargue y el total dibujado no cambie durante 30 cuadros. */
async function reposo(limiteMs = 60_000): Promise<boolean> {
  const t0 = performance.now();
  let quietos = 0;
  let previo = "";
  while (performance.now() - t0 < limiteMs) {
    await cuadro();
    const estado = capas.map((x) => (x.capa instanceof Nube ? x.capa.puntosCargados : Number(x.capa.hayDatos))).join();
    quietos = capas.every((x) => !x.capa.cargando) && estado === previo ? quietos + 1 : 0;
    previo = estado;
    if (quietos >= 30) return true;
  }
  console.log("sin reposo", JSON.stringify(estado()));
  return false;
}

/** Cámara en mm de la escena; `ancho` = ancho visible (paralela) o distancia (perspectiva). */
async function vista(tipo: "orto" | "persp", objetivo: [number, number, number], ancho: number, pedir = true): Promise<void> {
  const [x, y, z] = objetivo;
  if (tipo === "orto") {
    const alto = ancho / esc.aspecto;
    Object.assign(esc.orto, { left: -ancho / 2, right: ancho / 2, top: alto / 2, bottom: -alto / 2 });
    esc.orto.up.set(0, 1, 0);
    esc.orto.position.set(x, y, z + 100_000);
    esc.orto.lookAt(x, y, z);
    esc.orto.updateProjectionMatrix();
    esc.orto.updateMatrixWorld(true);
    esc.camara = esc.orto;
  } else {
    esc.persp.position.set(x, y - ancho * 0.7, z + ancho * 0.7);
    esc.persp.lookAt(x, y, z);
    esc.persp.updateMatrixWorld(true);
    esc.camara = esc.persp;
  }
  if (pedir) {
    capas.forEach((x_) => x_.capa.actualizar());
    await reposo();
  }
  esc.pedirRender();
  await cuadro();
}

const contenedor = (x: Capa) => (x.capa as unknown as { contenedor: THREE.Group }).contenedor;
function visibles(cuales: number[]): void {
  capas.forEach((x, i) => (contenedor(x).visible = cuales.includes(i)));
}

/** Posición verdadera (mm de escena) de un punto local de la capa, calculada en float64 aparte del visor. */
const verdad = (x: Capa, p: number[]) => new THREE.Vector3(...[0, 1, 2].map((i) => (p[i] + x.rel[i]) * 1000 - centro0[i]));

/** Error de dibujo: vértices float32 llevados al mundo frente a los enteros del archivo en float64. */
function errorPosicion() {
  return capas.map((x) => {
    let max = 0;
    let n = 0;
    const v = new THREE.Vector3();
    contenedor(x).updateMatrixWorld(true);
    x.capa.tiles.group.traverse((o: THREE.Object3D) => {
      const g = (o as THREE.Points).geometry;
      if (!g?.getAttribute("position") || o.userData.resalte || !g.attributes.position.count) return;
      const pos = g.getAttribute("position");
      const local = g.userData.local as Float64Array | undefined;
      for (let i = 0; i < pos.count; i++, n++) {
        v.fromBufferAttribute(pos, i).applyMatrix4(o.matrixWorld);
        const d = local
          ? v.distanceTo(verdad(x, [local[i * 3], local[i * 3 + 1], local[i * 3 + 2]]))
          : Math.min(...VERTICES_IFC.map((p) => v.distanceTo(verdad(x, p))));
        max = Math.max(max, d);
      }
    });
    return { clase: x.pedido.clase, d: x.pedido.d, vertices: n, errorMaxMm: max };
  });
}

/** Puntos conocidos: elegidos con `elegir` del visor (rayo desde arriba) frente a la verdad. */
async function errorPicking() {
  const salida: Array<{ capa: number; punto: number; mm: number | null; localM: number | null }> = [];
  for (const [k, x] of capas.entries()) {
    if (!(x.capa instanceof Nube)) continue;
    for (const [i, p] of CONOCIDOS.entries()) {
      const t = verdad(x, p);
      visibles([k]);
      await vista("orto", [t.x, t.y, t.z], 8_000); // carga lo que rodea al punto
      const toque = x.capa.elegir(new THREE.Ray(t.clone().add(new THREE.Vector3(0, 0, 50_000)), new THREE.Vector3(0, 0, -1)), () => 5);
      salida.push({ capa: k, punto: i, mm: toque ? toque.mundo.distanceTo(t) : null, localM: toque ? Math.hypot(...p.map((v, j) => v - toque.local[j])) : null });
    }
  }
  visibles(capas.map((_, i) => i));
  return salida;
}

function pixeles(): ImageData {
  esc.renderAhora();
  const c = document.createElement("canvas");
  c.width = canvas.width;
  c.height = canvas.height;
  const g = c.getContext("2d")!;
  g.drawImage(canvas, 0, 0);
  return g.getImageData(0, 0, c.width, c.height);
}

/**
 * Error de dibujo medido en los píxeles de la GPU: cámara paralela de 1 mm de ancho centrada en la posición
 * verdadera. Punto de nube: centro de la mancha azul. IFC: esquina superior del primer prisma (borde).
 */
async function errorPixel() {
  const salida: Array<{ capa: number; punto: number; mm: number | null; mmPorPx: number }> = [];
  for (const [k, x] of capas.entries()) {
    const esNube = x.capa instanceof Nube;
    if (esNube) (x.capa as Nube).realzar("no");
    for (const [i, p] of (esNube ? CONOCIDOS : [VERTICES_IFC[4]]).entries()) {
      const t = verdad(x, p);
      visibles([k]);
      await vista("orto", [t.x, t.y, t.z], 8_000);
      await vista("orto", [t.x, t.y, t.z], 1, false);
      const img = pixeles();
      const mmPorPx = 1 / img.width;
      const fondo = [img.data[0], img.data[1], img.data[2]];
      let sx = 0, sy = 0, n = 0, minX = Infinity, maxY = -Infinity;
      for (let py = 0; py < img.height; py++)
        for (let px = 0; px < img.width; px++) {
          const o = (py * img.width + px) * 4;
          const [r, g, b] = [img.data[o], img.data[o + 1], img.data[o + 2]];
          const es = esNube ? b > 200 && r < 90 && g < 90 : Math.abs(r - fondo[0]) + Math.abs(g - fondo[1]) + Math.abs(b - fondo[2]) > 30;
          if (!es) continue;
          sx += px + 0.5; sy += py + 0.5; n++;
          minX = Math.min(minX, px); maxY = Math.max(maxY, py + 1);
        }
      let mm: number | null = null;
      // IFC: el prisma ocupa x ≥ esquina e y ≥ esquina, o sea el cuadrante superior derecho de la imagen
      if (n && esNube) mm = Math.hypot(sx / n - img.width / 2, sy / n - img.height / 2) * mmPorPx;
      else if (n && n < img.width * img.height * 0.5) mm = Math.hypot(minX - img.width / 2, maxY - img.height / 2) * mmPorPx;
      salida.push({ capa: k, punto: i, mm, mmPorPx });
    }
    if (esNube) (x.capa as Nube).realzar("suave");
  }
  visibles(capas.map((_, i) => i));
  return salida;
}

function diferencia(a: ImageData, b: ImageData): number {
  let n = 0;
  for (let o = 0; o < a.data.length; o += 4)
    if (Math.abs(a.data[o] - b.data[o]) + Math.abs(a.data[o + 1] - b.data[o + 1]) + Math.abs(a.data[o + 2] - b.data[o + 2]) > 6) n++;
  return n;
}

/**
 * Relieve: cada nube sola (con y sin) y las dos juntas. `arriba` es el índice de la nube que tapa a la otra
 * en esta vista. Lo esperado juntas es, píxel a píxel, la de arriba donde dibuja y si no la otra.
 */
function relieve(arriba: number) {
  const nubes = capas.flatMap((x, k) => (x.capa instanceof Nube ? [k] : []));
  const fijar = (r: "no" | "suave") => nubes.forEach((k) => (capas[k].capa as Nube).realzar(r));
  visibles([]);
  const vacio = pixeles();
  const toma = (cuales: number[]) => (visibles(cuales), pixeles());
  fijar("no");
  const sin = nubes.map((k) => toma([k]));
  const juntasSin = toma(nubes);
  fijar("suave");
  const con = nubes.map((k) => toma([k]));
  const juntas = toma(nubes);
  visibles(capas.map((_, i) => i));
  const esperada = (sola: ImageData[]) => {
    const orden = arriba === nubes[0] ? [1, 0] : [0, 1];
    const r = new ImageData(new Uint8ClampedArray(vacio.data), vacio.width, vacio.height);
    for (const j of orden)
      for (let o = 0; o < r.data.length; o += 4) {
        const d = sola[j].data;
        if (d[o] !== vacio.data[o] || d[o + 1] !== vacio.data[o + 1] || d[o + 2] !== vacio.data[o + 2]) r.data.set(d.subarray(o, o + 4), o);
      }
    return r;
  };
  return {
    pixeles: vacio.width * vacio.height,
    dibujados: nubes.map((_, j) => diferencia(con[j], vacio)),
    efectoRelieve: nubes.map((_, j) => diferencia(con[j], sin[j])),
    juntasDistintasDeEsperado: diferencia(juntas, esperada(con)),
    sinRelieveDistintasDeEsperado: diferencia(juntasSin, esperada(sin)),
    controlSinRelieveVsEsperadoCon: diferencia(juntasSin, esperada(con)),
  };
}

function estado() {
  const lru = capas[0]?.capa.tiles.lruCache as unknown as { cachedBytes: number; maxBytesSize: number; isFull: () => boolean; itemSet: Map<unknown, unknown> };
  return {
    errores: errores.slice(0, 5),
    nErrores: errores.length,
    puntos: capas.map((x) => (x.capa instanceof Nube ? x.capa.puntosCargados : null)),
    hayDatos: capas.map((x) => x.capa.hayDatos),
    rechazadas: capas.map((x) => (x.capa.tiles as unknown as { stats: { refused: number } }).stats.refused),
    cargando: capas.map((x) => x.capa.cargando),
    cacheCompartida: capas.every((x) => x.capa.tiles.lruCache === capas[0].capa.tiles.lruCache),
    cacheLlena: lru.isFull(),
    cacheBytes: lru.cachedBytes,
    cacheMaxBytes: lru.maxBytesSize,
    cacheItems: lru.itemSet.size,
    heapJsBytes: (performance as unknown as { memory: { usedJSHeapSize: number } }).memory.usedJSHeapSize,
    mallas: capas.map((x) => {
      let n = 0;
      x.capa.tiles.group.traverseVisible((o: THREE.Object3D) => void (n += Number((o as THREE.Mesh).isMesh === true && !!(o as THREE.Mesh).geometry.getAttribute("_feature_id_0"))));
      return n;
    }),
    geometrias: esc.renderer.info.memory.geometries,
    texturas: esc.renderer.info.memory.textures,
  };
}

function gpu(): string {
  const gl = esc.renderer.getContext();
  const ext = gl.getExtension("WEBGL_debug_renderer_info");
  return String(gl.getParameter(ext ? ext.UNMASKED_RENDERER_WEBGL : gl.RENDERER));
}

(window as never as Record<string, unknown>).e66 = { cargar, reposo, vista, visibles, errorPosicion, errorPicking, errorPixel, relieve, estado, gpu };
