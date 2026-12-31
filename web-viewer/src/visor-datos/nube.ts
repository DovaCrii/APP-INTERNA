// Nube Potree 2 dentro de la Escena del visor: mm relativos al centro de la caja del paquete (RTC).
// Las posiciones para medir se calculan en float64 desde los enteros del archivo, no desde el float32 dibujado.
import * as THREE from "three";
import { TilesRenderer } from "3d-tiles-renderer/three";
// @ts-expect-error 0.5.5 exporta PotreePlugin en tiempo de ejecución pero no en sus tipos
import { PotreePlugin } from "3d-tiles-renderer/three/plugins";
import { dentroDeCaja } from "../corte/caja";
import { siguientePaso, type Detalle } from "./calidad";
import type { Escena } from "../scene/escena";
import { BLOQUE_DETALLE_PX, DETALLE_FACTOR_PASO, RELIEVE_RADIO_PX, RELIEVES, TAMANOS_PUNTO, TOPE_PUNTOS, type Relieve, type TamanoPunto } from "./config";
import type { Fuente } from "./fuente";
import type { Manifiesto } from "./manifiesto";
import { controlarPase, prepararMaterial, type Efectos } from "./material-nube";
import type { Modelo, Toque } from "./modelo";
import { colorAltura, colorArchivo, coloresRampa, colorIntensidad, factorColor, type ModoColor } from "./rampa";

interface Meta {
  scale: [number, number, number];
  offset: [number, number, number];
  attributes: Array<{ name: string; size: number; min?: number[]; max?: number[] }>;
}

/** Lo que deja de verse puede salir de la caché compartida (sin esto seguiría marcado como en uso). */
export function soltarCache(tiles: TilesRenderer): void {
  const t = tiles as unknown as { usedSet: Set<object>; lruCache: { markUnused(x: object): void } };
  t.usedSet.forEach((x) => t.lruCache.markUnused(x));
  t.usedSet.clear();
}

/** `centro`: punto del archivo (mm) que va al origen de la escena; sin él, el centro de su caja. */
export async function abrirNube(esc: Escena, fuente: Fuente, m: Manifiesto, centro?: [number, number, number]): Promise<Nube> {
  const meta = (await fuente.json(m.entrada)) as Meta;
  if (meta.scale?.some((s) => s !== m.nube!.resolucion.paso_guardado_m)) throw new Error("metadata.json: escala distinta de la declarada");
  return new Nube(esc, fuente, m, meta, centro);
}

export class Nube implements Modelo {
  readonly tiles = new TilesRenderer();
  private contenedor = new THREE.Group();
  private planos: THREE.Plane[] = [];
  private modo: ModoColor;
  private tamano: TamanoPunto = "normal";
  private pendiente = false;
  private tope = TOPE_PUNTOS;
  private estado: Detalle = { paso: 0, piso: 0 };
  private camaraVista = "";
  private efectos: Efectos & { pointScale: number; minPointSize: number };
  private relieveElegido: Relieve = "suave";
  readonly relieveDisponible: boolean;
  /** El relieve se dibuja solo con la cámara quieta (calidad adaptable). */
  relieveSoloQuieto = false;
  private readonly factorRgb: number;
  private readonly rangoI: [number, number];
  private rampa = coloresRampa();
  alCambiar: () => void = () => {};
  delegar: (() => void) | null = null;

  constructor(
    private esc: Escena,
    fuente: Fuente,
    private m: Manifiesto,
    meta: Meta,
    private readonly centro: [number, number, number] = centroMm(m),
  ) {
    const rgb = meta.attributes.find((a) => a.name === "rgb");
    const intensidad = meta.attributes.find((a) => a.name === "intensity");
    this.factorRgb = factorColor(Math.max(0, ...(rgb?.max ?? [])));
    this.rangoI = [intensidad?.min?.[0] ?? 0, intensidad?.max?.[0] ?? 65535];
    this.modo = m.nube!.atributos.includes("color") ? "color" : m.nube!.atributos.includes("intensidad") ? "intensidad" : "altura";

    this.tiles.registerPlugin({
      name: "GUARDA_DATOS",
      priority: -2000,
      fetchData: (url: string, opciones: RequestInit) => (/\.potree$/.test(url) ? null : fuente.pedir(url, opciones)),
    } as never);
    // la biblioteca mide el tamaño del punto en las unidades del archivo (m); la escena está en mm
    this.relieveDisponible = esc.renderer.extensions.has("EXT_color_buffer_float"); // el relieve dibuja en coma flotante
    const potree = new PotreePlugin({
      url: new URL(m.entrada, fuente.base).href,
      pointScale: 1000,
      minPointSize: TAMANOS_PUNTO.normal.minimoPx,
      edlStrength: this.relieveDisponible ? RELIEVES[this.relieveElegido] : 0,
      edlRadius: RELIEVE_RADIO_PX,
    });
    this.tiles.registerPlugin(potree);
    this.efectos = potree;
    controlarPase(this.efectos, () => this.relieveSoloQuieto, () => esc.pedirRender());

    // conservar los enteros originales de cada nodo para medir en float64
    const lector = (potree as { loader: { parsePointData: (...a: unknown[]) => { geometry: THREE.BufferGeometry } } }).loader;
    const leer = lector.parsePointData.bind(lector);
    let ancho = 0;
    let desde = 0;
    for (const a of meta.attributes) {
      if (a.name === "position") desde = ancho;
      ancho += a.size;
    }
    lector.parsePointData = (...args: unknown[]) => {
      const r = leer(...args);
      const vista = new DataView(args[0] as ArrayBuffer);
      const n = Math.floor(vista.byteLength / ancho);
      const local = new Float64Array(n * 3);
      for (let i = 0; i < n; i++)
        for (let k = 0; k < 3; k++)
          local[i * 3 + k] = vista.getInt32(i * ancho + desde + k * 4, true) * meta.scale[k] + meta.offset[k] - m.origen_local_m[k];
      r.geometry.userData.local = local;
      return r;
    };

    this.contenedor.scale.setScalar(1000);
    this.contenedor.position.set(-centro[0], -centro[1], -centro[2]);
    this.tiles.group.position.set(-m.origen_local_m[0], -m.origen_local_m[1], -m.origen_local_m[2]);
    this.contenedor.add(this.tiles.group);
    esc.raiz.add(this.contenedor);
    this.contenedor.updateMatrixWorld(true);

    this.tiles.addEventListener("load-model", (e: { scene: THREE.Object3D }) => {
      e.scene.traverse((o) => o instanceof THREE.Points && this.vestir(o));
      this.actualizar();
    });
    for (const ev of ["needs-update", "load-tileset", "tile-visibility-change"] as const) this.tiles.addEventListener(ev, () => this.actualizar());
  }

  /** Pide recalcular el detalle en el próximo cuadro (cambió la cámara o llegó un nodo). */
  actualizar(): void {
    if (this.delegar) return this.delegar();
    if (this.pendiente) return;
    this.pendiente = true;
    requestAnimationFrame(() => {
      this.pendiente = false;
      this.refrescar();
      this.ajustarDetalle(this.esc.camara);
      this.esc.pedirRender();
      this.alCambiar();
    });
  }

  /** Recorre las teselas con la cámara y el paso vigentes; no decide el paso. */
  refrescar(): void {
    const cam = this.esc.camara;
    // en proyección paralela la biblioteca no descuenta la escala del grupo (m -> mm)
    const base = cam instanceof THREE.OrthographicCamera ? BLOQUE_DETALLE_PX / 1000 : BLOQUE_DETALLE_PX;
    this.tiles.errorTarget = base * this.factorDetalle;
    this.tiles.setCamera(cam);
    for (const otra of [this.esc.persp, this.esc.orto]) if (otra !== cam) this.tiles.deleteCamera(otra);
    this.tiles.setResolutionFromRenderer(cam, this.esc.renderer);
    this.contenedor.updateMatrixWorld(true);
    this.tiles.update();
  }

  /** En la vista conjunta el paso es común y lo fija el conjunto. */
  fijarPaso(paso: number): void {
    this.estado = { paso, piso: paso };
  }

  mostrar(si: boolean): void {
    this.contenedor.visible = si;
    if (!si) soltarCache(this.tiles);
  }

  get rechazadas(): number {
    return (this.tiles as unknown as { stats: { refused: number } }).stats.refused;
  }

  /** Recalcula el paso con lo que quedó a la vista; si cambia, se vuelve a pedir el detalle. */
  private ajustarDetalle(cam: THREE.Camera): void {
    const lienzo = this.esc.canvas;
    const vista = [...cam.matrixWorld.elements, ...cam.projectionMatrix.elements, lienzo.clientWidth, lienzo.clientHeight].join();
    const cambio = vista !== this.camaraVista;
    this.camaraVista = vista;
    const antes = this.estado.paso;
    this.estado = siguientePaso(this.estado, { puntos: this.puntosCargados, tope: this.tope, cambio, cargando: this.cargando, rechazadas: this.rechazadas });
    // recién movida no se baja: se pide otra evaluación, ya quieta, por si no llega ningún otro aviso
    if (this.estado.paso !== antes || (cambio && this.estado.paso > this.estado.piso)) this.actualizar();
  }

  get detalle(): Detalle {
    return this.estado;
  }

  /** Cuánto se agrandó el error objetivo para respetar el tope (1 = sin reducción). */
  get factorDetalle(): number {
    return DETALLE_FACTOR_PASO ** this.estado.paso;
  }

  get topePuntos(): number {
    return this.tope;
  }

  /** Cambiar el tope es otra cosa que mover la cámara: el detalle se calcula de nuevo desde el completo. */
  fijarTope(puntos: number): void {
    this.tope = puntos;
    this.estado = { paso: 0, piso: 0 };
    this.actualizar();
  }

  get cargando(): boolean {
    const s = (this.tiles as unknown as { stats: { downloading: number; parsing: number; queued: number } }).stats;
    return !this.tiles.root || s.downloading + s.parsing + s.queued > 0;
  }

  get hayDatos(): boolean {
    return this.puntosCargados > 0;
  }

  private nodos(): THREE.Points[] {
    const r: THREE.Points[] = [];
    // `traverseVisible` parte en el grupo y no ve que el contenedor esté oculto
    if (this.contenedor.visible) this.tiles.group.traverseVisible((o) => o instanceof THREE.Points && r.push(o));
    return r;
  }

  get puntosCargados(): number {
    return this.nodos().reduce((n, p) => n + p.geometry.getAttribute("position").count, 0);
  }

  private vestir(p: THREE.Points): void {
    const g = p.geometry;
    const material = p.material as THREE.PointsMaterial;
    g.userData.color ??= g.getAttribute("color")?.array ?? null;
    let colores: Float32Array | null = null;
    if (this.modo === "color" && g.userData.color) colores = colorArchivo(g.userData.color as Float32Array, this.factorRgb);
    else if (this.modo === "intensidad" && g.getAttribute("intensity"))
      colores = colorIntensidad(g.getAttribute("intensity").array as Float32Array, ...this.rangoI);
    if (!colores) {
      const local = g.userData.local as Float64Array;
      const z = new Float64Array(local.length / 3);
      for (let i = 0; i < z.length; i++) z[i] = local[i * 3 + 2];
      colores = colorAltura(z, this.m.caja_local_m.min[2], this.m.caja_local_m.max[2], this.rampa);
    }
    prepararMaterial(material);
    g.setAttribute("color", new THREE.BufferAttribute(colores, 3));
    material.vertexColors = true;
    material.clippingPlanes = this.planos.length ? this.planos : null;
    material.needsUpdate = true;
  }

  private vestirTodo(): void {
    this.tiles.forEachLoadedModel((s: THREE.Object3D) => s.traverse((o) => o instanceof THREE.Points && this.vestir(o)));
    this.esc.pedirRender();
  }

  get modoColor(): ModoColor {
    return this.modo;
  }

  colorear(modo: ModoColor): void {
    this.modo = modo;
    this.vestirTodo();
  }

  get relieve(): Relieve {
    return this.relieveDisponible ? this.relieveElegido : "no";
  }

  realzar(r: Relieve): void {
    if (!this.relieveDisponible) return;
    this.relieveElegido = r;
    this.efectos.edlStrength = RELIEVES[r];
    this.esc.pedirRender();
  }

  get tamanoPunto(): TamanoPunto {
    return this.tamano;
  }

  dimensionar(t: TamanoPunto): void {
    this.tamano = t;
    this.efectos.pointScale = 1000 * TAMANOS_PUNTO[t].factor;
    this.efectos.minPointSize = TAMANOS_PUNTO[t].minimoPx;
    this.esc.pedirRender();
  }

  cortar(planos: THREE.Plane[]): void {
    this.planos = planos;
    this.vestirTodo();
  }

  /** Siempre un punto real del archivo: el más cercano a la cámara entre los que caen bajo el puntero. */
  elegir(rayo: THREE.Ray, radioMm: (distancia: number) => number): Toque | null {
    const centro = this.centro;
    let mejor: Toque | null = null;
    let cerca = Infinity;
    const p = new THREE.Vector3();
    const esfera = new THREE.Sphere();
    for (const nodo of this.nodos()) {
      const g = nodo.geometry;
      g.boundingSphere ?? g.computeBoundingSphere();
      esfera.copy(g.boundingSphere!).applyMatrix4(nodo.matrixWorld);
      esfera.radius += radioMm(rayo.origin.distanceTo(esfera.center) + esfera.radius);
      if (!rayo.intersectsSphere(esfera)) continue;
      const local = g.userData.local as Float64Array;
      for (let i = 0; i < local.length; i += 3) {
        p.set(local[i] * 1000 - centro[0], local[i + 1] * 1000 - centro[1], local[i + 2] * 1000 - centro[2]);
        const t = (p.x - rayo.origin.x) * rayo.direction.x + (p.y - rayo.origin.y) * rayo.direction.y + (p.z - rayo.origin.z) * rayo.direction.z;
        if (t < 0 || t >= cerca) continue;
        const r = radioMm(t);
        if (rayo.distanceSqToPoint(p) > r * r || (this.planos.length && !dentroDeCaja(this.planos, p))) continue;
        cerca = t;
        mejor = { mundo: p.clone(), local: [local[i], local[i + 1], local[i + 2]] };
      }
    }
    return mejor;
  }
}

export function centroMm(m: Manifiesto): [number, number, number] {
  const c = (i: number) => ((m.caja_local_m.min[i] + m.caja_local_m.max[i]) / 2) * 1000;
  return [c(0), c(1), c(2)];
}
