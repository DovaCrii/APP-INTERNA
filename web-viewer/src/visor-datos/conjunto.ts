// Varios archivos de un proyecto en la misma escena (E66 adenda 3 y T-D3). El primero fija el origen; los demás se
// corren por la diferencia de sus `origen_local_m` (metros enteros, float64). No hay rotación ni escala. El visor no
// comprueba que la declaración «mismo sistema» sea cierta: eso lo decide quien sube (lo verifica el servidor).
import type * as THREE from "three";
import { siguientePaso, type Detalle } from "./calidad";
import { LADO_CONJUNTO_MAX_M, MAXIMO_IFC, TOPE_PUNTOS, type Relieve } from "./config";
import type { Conjunto as ConjuntoPropiedades, Elemento, IndiceElementos } from "./elementos";
import type { Manifiesto } from "./manifiesto";
import type { Modelo, Toque } from "./modelo";
import { formatoEsCL } from "../ui/formato";

export type Terna = [number, number, number];
export interface CajaM {
  min: Terna;
  max: Terna;
}

/** Datos que entrega la página (`<script type="application/json" id="visor-conjunto">`), ya filtrados por permiso. */
export interface DatosArchivo {
  id: number;
  version: number;
  nombre: string;
  tipo: "NUBE" | "IFC";
  /** Carpeta de datos del paquete, mismo origen, terminada en «/». */
  base: string;
  /** Página del archivo solo. */
  abrir?: string;
  responder?: string;
  /** false: hay una versión más nueva. */
  ultima?: boolean;
}
export type DatosAgregable = Pick<DatosArchivo, "id" | "version" | "nombre" | "tipo">;
export interface DatosConjunto {
  archivos: DatosArchivo[];
  agregables: DatosAgregable[];
  noCombinables: Array<{ nombre: string; motivo: string; abrir?: string }>;
  /** Dirección de la vista conjunta, sin consulta. */
  juntos: string;
  /** Sistema de coordenadas declarado en el proyecto. */
  sistema?: string;
}

const texto = (v: unknown): v is string => typeof v === "string" && v !== "";
const archivo = (v: unknown): v is DatosAgregable => {
  const a = v as DatosAgregable;
  return !!a && Number.isInteger(a.id) && Number.isInteger(a.version) && texto(a.nombre) && (a.tipo === "NUBE" || a.tipo === "IFC");
};

/** null si no hay bloque o no tiene la forma esperada. */
export function leerConjunto(contenido: string | null | undefined): DatosConjunto | null {
  if (!contenido) return null;
  let d: DatosConjunto;
  try {
    d = JSON.parse(contenido) as DatosConjunto;
  } catch {
    return null;
  }
  if (!d || !texto(d.juntos) || !Array.isArray(d.archivos) || !d.archivos.length) return null;
  if (!d.archivos.every((a) => archivo(a) && texto(a.base))) return null;
  const agregables = Array.isArray(d.agregables) ? d.agregables.filter(archivo) : [];
  const noCombinables = Array.isArray(d.noCombinables) ? d.noCombinables.filter((n) => texto(n?.nombre) && texto(n?.motivo)) : [];
  return { juntos: d.juntos, archivos: d.archivos, agregables, noCombinables, ...(texto(d.sistema) ? { sistema: d.sistema } : {}) };
}

export function direccionJuntos(juntos: string, archivos: ReadonlyArray<{ id: number; version: number }>): string {
  return `${juntos}?${archivos.map((a) => `v=${a.id}:${a.version}`).join("&")}`;
}

/** Cuáles se cargan: hasta `maximo` archivos y `MAXIMO_IFC` modelos, en el orden pedido. */
export function repartirLimite<T extends { tipo: "NUBE" | "IFC" }>(archivos: readonly T[], maximo: number): { dentro: T[]; fuera: T[] } {
  const dentro: T[] = [];
  const fuera: T[] = [];
  for (const a of archivos) {
    const sobra = dentro.length >= maximo || (a.tipo === "IFC" && dentro.filter((x) => x.tipo === "IFC").length >= MAXIMO_IFC);
    (sobra ? fuera : dentro).push(a);
  }
  return { dentro, fuera };
}

type Ubicado = Pick<Manifiesto, "origen_local_m" | "caja_local_m">;

/** Corrimiento del archivo `m` respecto del de referencia, en metros. */
export function corrimiento(referencia: Ubicado, m: Ubicado): Terna {
  return [0, 1, 2].map((i) => m.origen_local_m[i] - referencia.origen_local_m[i]) as Terna;
}

/** Centro de la escena (mm), expresado en las coordenadas locales del archivo `m`: es lo que se le resta al dibujar. */
export function centroEnArchivo(referencia: Ubicado, m: Ubicado): Terna {
  const d = corrimiento(referencia, m);
  const c = referencia.caja_local_m;
  return [0, 1, 2].map((i) => ((c.min[i] + c.max[i]) / 2 - d[i]) * 1000) as Terna;
}

/** Local del archivo `m` llevado al marco del archivo de referencia (m). */
export function aComun(referencia: Ubicado, m: Ubicado, local: Terna): Terna {
  const d = corrimiento(referencia, m);
  return [local[0] + d[0], local[1] + d[1], local[2] + d[2]];
}

export function cajaComun(referencia: Ubicado, m: Ubicado): CajaM {
  return { min: aComun(referencia, m, m.caja_local_m.min), max: aComun(referencia, m, m.caja_local_m.max) };
}

export function unirCajas(cajas: readonly CajaM[]): CajaM {
  return {
    min: [0, 1, 2].map((i) => Math.min(...cajas.map((c) => c.min[i]))) as Terna,
    max: [0, 1, 2].map((i) => Math.max(...cajas.map((c) => c.max[i]))) as Terna,
  };
}

/** Distancia entre dos cajas (m); 0 si se tocan. */
export function distanciaCajas(a: CajaM, b: CajaM): number {
  return Math.hypot(...[0, 1, 2].map((i) => Math.max(0, a.min[i] - b.max[i], b.min[i] - a.max[i])));
}

/** Archivos que no tocan a ningún otro, con la distancia al más cercano. */
export function separados(cajas: readonly CajaM[]): Array<{ indice: number; m: number }> {
  if (cajas.length < 2) return [];
  return cajas.flatMap((c, i) => {
    const m = Math.min(...cajas.flatMap((o, j) => (i === j ? [] : [distanciaCajas(c, o)])));
    return m > 0 ? [{ indice: i, m }] : [];
  });
}

/**
 * Avisos de archivos que no tocan a los demás. Con dos, uno solo. Bajo 10 m van dos decimales: «0 m» diría que se
 * tocan. Dos sectores separados pueden estar bien, por eso el aviso solo pide revisar si debían coincidir.
 */
export function textosSeparados(nombres: readonly string[], cajas: readonly CajaM[]): string[] {
  const distancia = (m: number) => `${formatoEsCL(m, m < 10 ? 2 : 0)} m`;
  const cierre = "Si deberían coincidir, revise el sistema declarado.";
  const sueltos = separados(cajas);
  if (cajas.length === 2 && sueltos.length) return [`${nombres[0]} y ${nombres[1]} no se tocan: están a ${distancia(sueltos[0].m)}. ${cierre}`];
  return sueltos.map((s) => `${nombres[s.indice]} no toca a los demás: está a ${distancia(s.m)}. ${cierre}`);
}

/** Cuántos archivos se ven de los pedidos, para el título. */
export function nombreConjunto(abiertos: number, pedidos: number): string {
  return abiertos < pedidos ? `${abiertos} de ${pedidos} archivos` : `${pedidos} archivos`;
}

/** Mayor que el límite de interfaz (FIXTURE) en algún lado. */
export function ladoExcesivo(c: CajaM): boolean {
  return [0, 1, 2].some((i) => c.max[i] - c.min[i] > LADO_CONJUNTO_MAX_M);
}

export type Rechazo = "nube" | "ifc" | null;
export interface EstadoRechazo {
  confirmar: boolean;
  aviso: Rechazo;
}

/**
 * La caché puede estar llena solo un momento: con la cámara quieta y sin carga se pide una actualización más y el
 * aviso sale si el rechazo persiste. Se quita cuando todas las capas vuelven a 0. El del modelo tiene prioridad.
 */
export function evaluarRechazo(e: EstadoRechazo, m: { cambio: boolean; cargando: boolean; nube: boolean; ifc: boolean }): { estado: EstadoRechazo; pedir: boolean } {
  if (!m.nube && !m.ifc) return { estado: { confirmar: false, aviso: null }, pedir: false };
  if (m.cargando) return { estado: { confirmar: false, aviso: e.aviso }, pedir: false };
  const tipo: Rechazo = m.ifc ? "ifc" : "nube";
  if (m.cambio) return { estado: { confirmar: false, aviso: e.aviso }, pedir: true };
  if (e.aviso) return { estado: { confirmar: true, aviso: tipo }, pedir: false };
  if (!e.confirmar) return { estado: { confirmar: true, aviso: null }, pedir: true };
  return { estado: { confirmar: true, aviso: tipo }, pedir: false };
}

/** Lo que el conjunto necesita de una nube y de un modelo (`Nube` e `Ifc`). */
export interface CapaModelo extends Modelo {
  /** Con esto puesto, `actualizar()` solo avisa: el conjunto decide cuándo recorrer. */
  delegar: (() => void) | null;
  refrescar(): void;
  mostrar(si: boolean): void;
  readonly rechazadas: number;
}
export interface CapaNube extends CapaModelo {
  readonly puntosCargados: number;
  fijarPaso(paso: number): void;
  relieveSoloQuieto: boolean;
  readonly relieve: Relieve;
  readonly relieveDisponible: boolean;
  realzar(r: Relieve): void;
}
export interface CapaIfc extends CapaModelo {
  destacar(numero: number | null): void;
  cajaDe(numero: number): { min: [number, number, number]; max: [number, number, number] } | null;
}

export type Capa = { m: Manifiesto; nombre: string; visible: boolean } & ({ tipo: "NUBE"; modelo: CapaNube } | { tipo: "IFC"; modelo: CapaIfc });

/** Cámara, lienzo y proyección: si cambia algo, se olvida el piso. */
export interface Lienzo {
  camara: THREE.Camera;
  canvas: { clientWidth: number; clientHeight: number };
  pedirRender(): void;
}

export class Conjunto implements Modelo {
  readonly capas: Capa[] = [];
  /** Manifiesto del archivo que fija el origen: en su marco van las coordenadas de cada toque. */
  referencia: Manifiesto | null = null;
  private estado: Detalle = { paso: 0, piso: 0 };
  private rechazo: EstadoRechazo = { confirmar: false, aviso: null };
  private tope = TOPE_PUNTOS;
  private soloQuieto = false;
  private vista = "";
  private pendiente = false;
  alCambiar: () => void = () => {};

  constructor(private readonly esc: Lienzo) {}

  agregar(capa: Capa): void {
    capa.modelo.delegar = () => this.actualizar();
    this.capas.push(capa);
  }

  private get visibles(): Capa[] {
    return this.capas.filter((c) => c.visible);
  }

  private get nubes(): CapaNube[] {
    return this.capas.flatMap((c) => (c.tipo === "NUBE" ? [c.modelo] : []));
  }

  mostrar(i: number, si: boolean): void {
    this.capas[i].visible = si;
    this.capas[i].modelo.mostrar(si);
    this.esc.pedirRender();
    this.actualizar();
  }

  actualizar(): void {
    if (this.pendiente) return;
    this.pendiente = true;
    requestAnimationFrame(() => {
      this.pendiente = false;
      this.evaluar();
    });
  }

  /** Recorre todas las capas visibles con un mismo paso y decide una sola vez, con la suma de sus puntos. */
  private evaluar(): void {
    const visibles = this.visibles;
    for (const c of visibles) {
      if (c.tipo === "NUBE") c.modelo.fijarPaso(this.estado.paso);
      c.modelo.refrescar();
    }
    const cam = this.esc.camara;
    const vista = [...cam.matrixWorld.elements, ...cam.projectionMatrix.elements, this.esc.canvas.clientWidth, this.esc.canvas.clientHeight, ...this.capas.map((c) => c.visible)].join();
    const cambio = vista !== this.vista;
    this.vista = vista;
    const cargando = this.cargando;
    const antes = this.estado.paso;
    this.estado = siguientePaso(this.estado, {
      puntos: this.puntosCargados,
      tope: this.tope,
      cambio,
      cargando,
      rechazadas: visibles.reduce((n, c) => n + c.modelo.rechazadas, 0),
    });
    const rechaza = (tipo: Capa["tipo"]) => visibles.some((c) => c.tipo === tipo && c.modelo.rechazadas > 0);
    const r = evaluarRechazo(this.rechazo, { cambio, cargando, nube: rechaza("NUBE"), ifc: rechaza("IFC") });
    this.rechazo = r.estado;
    if (r.pedir || this.estado.paso !== antes || (cambio && this.estado.paso > this.estado.piso)) this.actualizar();
    this.esc.pedirRender();
    this.alCambiar();
  }

  get avisoMemoria(): Rechazo {
    return this.rechazo.aviso;
  }

  get detalle(): Detalle {
    return this.estado;
  }

  get factorDetalle(): number {
    return Math.SQRT2 ** this.estado.paso;
  }

  get cargando(): boolean {
    return this.visibles.some((c) => c.modelo.cargando);
  }

  get hayDatos(): boolean {
    return this.visibles.some((c) => c.modelo.hayDatos);
  }

  get puntosCargados(): number {
    return this.visibles.reduce((n, c) => n + (c.tipo === "NUBE" ? c.modelo.puntosCargados : 0), 0);
  }

  get topePuntos(): number {
    return this.tope;
  }

  fijarTope(puntos: number): void {
    this.tope = puntos;
    this.estado = { paso: 0, piso: 0 };
    this.actualizar();
  }

  get relieveSoloQuieto(): boolean {
    return this.soloQuieto;
  }

  set relieveSoloQuieto(si: boolean) {
    this.soloQuieto = si;
    for (const n of this.nubes) n.relieveSoloQuieto = si;
  }

  get relieve(): Relieve {
    return this.nubes[0]?.relieve ?? "no";
  }

  get relieveDisponible(): boolean {
    return this.nubes.some((n) => n.relieveDisponible);
  }

  realzar(r: Relieve): void {
    for (const n of this.nubes) n.realzar(r);
  }

  cortar(planos: THREE.Plane[]): void {
    for (const c of this.capas) c.modelo.cortar(planos);
  }

  /** El toque más cercano a la cámara entre las capas visibles, con el archivo y sus coordenadas comunes. */
  elegir(rayo: THREE.Ray, radioMm: (distancia: number) => number): Toque | null {
    let mejor: Toque | null = null;
    let cerca = Infinity;
    this.capas.forEach((c, i) => {
      if (!c.visible) return;
      const t = c.modelo.elegir(rayo, radioMm);
      if (!t) return;
      const d = rayo.direction.dot(t.mundo.clone().sub(rayo.origin));
      if (d >= cerca) return;
      cerca = d;
      mejor = { ...t, capa: i, comun: aComun(this.referencia ?? this.capas[0].m, c.m, t.local) };
    });
    return mejor;
  }
}

/**
 * Elementos de varios modelos. Los números se repiten entre archivos: cada uno recibe un número propio del conjunto
 * y se sabe de qué capa y con qué número original vino.
 */
export class IndiceConjunto implements IndiceElementos {
  readonly lista: Elemento[] = [];
  private readonly origen: Array<{ capa: number; numero: number; indice: IndiceElementos }> = [];
  private readonly porCapa = new Map<number, Map<number, number>>();

  agregar(capa: number, archivo: string, indice: IndiceElementos): void {
    const mapa = new Map<number, number>();
    for (const e of indice.lista) {
      const numero = this.lista.length;
      this.lista.push({ ...e, numero, archivo });
      this.origen.push({ capa, numero: e.numero, indice });
      mapa.set(e.numero, numero);
    }
    this.porCapa.set(capa, mapa);
  }

  porNumero(n: number): Elemento | undefined {
    return this.lista[n];
  }

  /** Capa y número original de un elemento del conjunto. */
  de(n: number): { capa: number; numero: number } | undefined {
    const o = this.origen[n];
    return o && { capa: o.capa, numero: o.numero };
  }

  /** Número del conjunto para el elemento `numero` tocado en la capa. */
  numeroDe(capa: number, numero: number): number | null {
    return this.porCapa.get(capa)?.get(numero) ?? null;
  }

  propiedades(n: number): Promise<ConjuntoPropiedades[]> {
    const o = this.origen[n];
    return o ? o.indice.propiedades(o.numero) : Promise.resolve([]);
  }
}
