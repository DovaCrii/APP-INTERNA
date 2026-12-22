// Marcos de levantamiento en el visor (E24a §4, ficha E24b Parte D). Lógica pura, sin DOM.
// El visor no deriva estados: muestra el `estado_georreferencia` que trae el paquete (el servidor ya lo derivó y validó).
// Los permisos salen de `permisos.ts` (generado desde la matriz única). Nunca transforma CRS.
import type { Marco, Vec3 } from "../geo-core/geo";
import { AYUDA_ENTRADA, UMBRAL_ABSOLUTO_M, type EntradaParseada } from "../sketch/entrada-numerica";
import { formatoEsCL, SIN_DATO } from "../ui/formato";
import { truncarMedio } from "../ui/truncar";
import { componer, type ParametrosVinculo } from "./vinculo";
import { ESTADOS, PERMISOS, type EstadoGeorref } from "./permisos";

export const FRASE_NO_VALIDADA = "Georreferencia NO validada";

export interface MarcoDoc {
  id: string;
  nombre: string;
  caso: string;
  unidades_lineales?: { valor: string };
  crs_horizontal: { epsg: number | null };
  crs_vertical: { descripcion: string; epsg: number | null; modelo_geoide: string | null };
  sistema_local?: { nombre: string };
  declaracion: { persona: string; fecha: string } | null;
  estado_georreferencia: EstadoGeorref;
  vinculo_id?: string;
}

export interface VinculoDoc {
  id: string;
  marco_origen_id: string;
  marco_destino_id: string;
  estado: string;
  parametros: ParametrosVinculo;
  puntos: { uso: string }[];
  rms: { ajuste_2d_mm: number; ajuste_h_mm: number };
  maximos: { comprobacion_2d_mm: number | null; comprobacion_h_mm: number | null };
}

export interface Paquete {
  /** true si `paquete.json` declara `marcos[]` (o no se pudo leer por una causa distinta de 404). */
  declara: boolean;
  marcos: MarcoDoc[];
  vinculos: VinculoDoc[];
  errores: string[];
}

export const PAQUETE_SIN_MARCOS: Paquete = { declara: false, marcos: [], vinculos: [], errores: [] };

/** Georreferencia (`georeference/1`) del modelo; solo los campos que se usan. */
export interface GeoDoc {
  id?: string;
  marco_levantamiento_id?: string;
  crs_horizontal?: { epsg?: number | null };
  crs_vertical?: { descripcion?: string; epsg?: number | null; modelo_geoide?: string | null };
}

const esObj = (x: unknown): x is Record<string, any> => typeof x === "object" && x !== null && !Array.isArray(x);
const esTexto = (x: unknown): x is string => typeof x === "string" && x.length > 0;

/** Forma mínima de un `survey-frame/1`; devuelve null si no sirve. */
function marcoValido(x: unknown): x is MarcoDoc {
  return esObj(x) && esTexto(x.id) && esTexto(x.nombre) && (ESTADOS as readonly string[]).includes(x.estado_georreferencia) && esObj(x.crs_horizontal) && esObj(x.crs_vertical);
}

const esFinito = (x: unknown): x is number => Number.isFinite(x);

/** Lo que el visor usa de `frame-link/1`: parámetros finitos (escala en (0,9; 1,1), como el esquema), puntos con uso, RMS y máximos de comprobación. */
function vinculoValido(x: unknown): x is VinculoDoc {
  if (!(esObj(x) && esTexto(x.id) && esTexto(x.marco_origen_id) && esTexto(x.marco_destino_id))) return false;
  const { parametros: p, puntos, rms, maximos: m } = x;
  return (
    esObj(p) && [p.traslacion_e_m, p.traslacion_n_m, p.delta_h_m, p.rotacion_deg, p.factor_escala].every(esFinito) && p.factor_escala > 0.9 && p.factor_escala < 1.1 &&
    Array.isArray(puntos) && puntos.every((q) => esObj(q) && (q.uso === "AJUSTE" || q.uso === "COMPROBACION")) &&
    esObj(rms) && esFinito(rms.ajuste_2d_mm) && esFinito(rms.ajuste_h_mm) &&
    esObj(m) && [m.comprobacion_2d_mm, m.comprobacion_h_mm].every((v) => v === null || esFinito(v))
  );
}

export type Buscar = (url: string) => Promise<{ ok: boolean; status: number; json(): Promise<unknown> }>;

/**
 * Lee `paquete.json` y sus marcos y vínculos. Un 404 equivale a «sin marcos[]» (sin error); otra falla, o un documento
 * sin la forma mínima, se informa y nunca impide cargar el modelo.
 */
export async function cargarPaquete(base: string, buscar: Buscar): Promise<Paquete> {
  const fallo = (m: string): Paquete => ({ declara: true, marcos: [], vinculos: [], errores: [m] });
  let indice: unknown;
  try {
    const r = await buscar(`${base}/paquete.json`);
    if (r.status === 404) return PAQUETE_SIN_MARCOS;
    if (!r.ok) return fallo(`No se pudo leer paquete.json (HTTP ${r.status}).`);
    indice = await r.json();
  } catch {
    return fallo("No se pudo leer paquete.json.");
  }
  if (!esObj(indice)) return fallo("paquete.json no es un objeto.");
  if (!("marcos" in indice)) return PAQUETE_SIN_MARCOS;
  const errores: string[] = [];
  const leer = async <T>(rutas: unknown, valido: (x: unknown) => x is T, que: string): Promise<T[]> => {
    const out: T[] = [];
    for (const ruta of Array.isArray(rutas) ? rutas : []) {
      try {
        const r = await buscar(`${base}/${ruta}`);
        const doc = r.ok ? await r.json() : null;
        if (valido(doc)) out.push(doc);
        else errores.push(`${que} no válido en el paquete: ${ruta}.`);
      } catch {
        errores.push(`No se pudo leer ${ruta}.`);
      }
    }
    return out;
  };
  const marcos = await leer(indice.marcos, marcoValido, "Marco");
  const vinculos = await leer(indice.vinculos, vinculoValido, "Vínculo");
  return { declara: true, marcos, vinculos, errores };
}

export interface Eleccion {
  id: string | null;
  aviso: string | null;
  error: string | null;
}

/**
 * Qué marco usa la georreferencia del modelo. U2 = A: si no lo dice, no se supone ninguno (PENDIENTE_DECLARAR) y se avisa.
 * Cambia lo descrito en E24a §4.1 (tomar el primero de `marcos[]`).
 */
export function elegirMarco(geo: GeoDoc, marcos: readonly MarcoDoc[]): Eleccion {
  const id = geo.marco_levantamiento_id;
  if (!id) return { id: null, aviso: "El paquete no dice qué marco usa esta versión: se muestra «Sin declarar».", error: null };
  if (!marcos.some((m) => m.id === id)) return { id: null, aviso: null, error: `El marco ${id} de la georreferencia no está en el paquete: se muestra «Sin declarar».` };
  return { id, aviso: null, error: null };
}

export interface ContextoGeo {
  declara: boolean;
  estado: EstadoGeorref;
  /** Marco del modelo, si es válido. */
  marco: MarcoDoc | null;
  vinculo: VinculoDoc | null;
  destino: MarcoDoc | null;
  avisos: string[];
  errores: string[];
}

export function contextoGeo(geo: GeoDoc, paquete: Paquete): ContextoGeo {
  const base: ContextoGeo = { declara: paquete.declara, estado: "PENDIENTE_DECLARAR", marco: null, vinculo: null, destino: null, avisos: [], errores: [...paquete.errores] };
  if (!paquete.declara) return base; // D-G4
  const e = elegirMarco(geo, paquete.marcos);
  if (e.aviso) base.avisos.push(e.aviso);
  if (e.error) base.errores.push(e.error);
  const marco = paquete.marcos.find((m) => m.id === e.id) ?? null;
  if (!marco) return base;
  if (marco.estado_georreferencia !== "VINCULADO") return { ...base, marco, estado: marco.estado_georreferencia };
  const vinculo = paquete.vinculos.find((v) => v.id === marco.vinculo_id && v.estado === "CONFIRMADO" && v.marco_origen_id === marco.id) ?? null;
  const destino = vinculo ? (paquete.marcos.find((m) => m.id === vinculo.marco_destino_id) ?? null) : null;
  if (!vinculo || !destino) {
    base.errores.push(`El marco ${marco.id} dice VINCULADO sin un vínculo confirmado con su destino en el paquete: se muestra «Sin declarar».`);
    return { ...base, marco };
  }
  return { ...base, marco, vinculo, destino, estado: "VINCULADO" };
}

export const ETIQUETA_ESTADO: Record<EstadoGeorref, string> = {
  PENDIENTE_DECLARAR: "Sin declarar",
  SIN_GEOREFERENCIA: "Sin georreferencia",
  LOCAL_DECLARADO: "Local declarado",
  VINCULADO: "Vinculado",
  EPSG_DECLARADO: "EPSG declarado",
  EPSG_VALIDADO: "Georreferencia validada",
};

const CASOS: Record<string, string> = { A: "A · EPSG declarado", B: "B · sin georreferencia", C: "C · coordenadas locales" };

/** Cómo se muestran las coordenadas según el permiso del marco del modelo. */
export type ModoCoord = "local" | "sin-validar" | "validado";

export function modoCoordenadas(estado: EstadoGeorref): ModoCoord {
  const p = PERMISOS[estado].coordenadas_absolutas;
  return p === "NO" ? "local" : p === "SI" ? "validado" : "sin-validar";
}

const IDENTIDAD: Marco = { e0_m: 0, n0_m: 0, h0_m: 0, rotacion_deg: 0, factor_escala: 1 };

/** `Marco` en que se muestran las coordenadas; null = el mismo del modelo (no se recalcula nada). */
export function marcoDeVista(ctx: ContextoGeo, marcoModelo: Marco): Marco | null {
  const modo = modoCoordenadas(ctx.estado);
  if (modo === "local") return IDENTIDAD;
  return ctx.estado === "VINCULADO" && ctx.vinculo ? componer(marcoModelo, ctx.vinculo.parametros) : null;
}

export const ejesDe = (modo: ModoCoord): [string, string, string] => (modo === "local" ? ["x", "y", "z"] : ["E", "N", "EL"]);

export function textoBarraCoord(modo: ModoCoord, c: Vec3 | null): string {
  const v = (i: number) => (c ? formatoEsCL(c[i], 3) : SIN_DATO);
  const [a, b, z] = ejesDe(modo);
  const cuerpo = `${a} ${v(0)} · ${b} ${v(1)} · ${z} ${v(2)}${c ? " m" : ""}`;
  return modo === "local" ? `Local · ${cuerpo}` : modo === "sin-validar" && c ? `${cuerpo} (sin validar)` : cuerpo;
}

export const TEXTO_COPIA: Record<ModoCoord, { boton: string; tooltip: string; copiado: string }> = {
  local: { boton: "Copiar x y z", tooltip: "Copia x y z (m, local) con punto decimal y sin miles", copiado: "Copiado: x y z (m, local), punto decimal, sin miles" },
  "sin-validar": { boton: "Copiar E N EL", tooltip: "Copia E N EL (m, sin validar) con punto decimal y sin miles", copiado: "Copiado: E N EL (m, sin validar), punto decimal, sin miles" },
  validado: { boton: "Copiar E N EL", tooltip: "Copia E N EL (m) con punto decimal y sin miles", copiado: "Copiado: E N EL en metros, punto decimal, sin miles" },
};

function datumDe(crs: GeoDoc["crs_vertical"]): string {
  const d = crs?.modelo_geoide ?? (crs?.epsg ? `EPSG:${crs.epsg}` : null) ?? (crs?.descripcion && crs.descripcion !== "PENDIENTE" ? crs.descripcion : null);
  return d ?? SIN_DATO;
}

/** Ayuda de la línea de comandos: en local el incremento se nombra con x/y/z y el absoluto exige «@». «EL» se mantiene: es lo que acepta la gramática. */
export const ayudaEntrada = (modo: ModoCoord): string => (modo === "local" ? `${AYUDA_ENTRADA.replace("dE dN dZ", "dx dy dz")} · @x y z` : AYUDA_ENTRADA);

/** M4 (opción A): en local una terna sin «@» que no puede ser un incremento (o que la gramática toma como absoluta) se rechaza; no se convierte E N EL. */
export function faltaArroba(texto: string, e: EntradaParseada, modo: ModoCoord): boolean {
  if (modo !== "local" || texto.trim().startsWith("@")) return false;
  return e.tipo === "absoluto" || (e.tipo === "incremento" && e.d.some((v) => Math.abs(v) > UMBRAL_ABSOLUTO_M));
}

/** Parte un texto en tramos para que la vista no corte los id de marco. */
export function conIdsEnteros(texto: string, ids: readonly string[]): { texto: string; id: boolean }[] {
  let tramos = [{ texto, id: false }];
  for (const id of ids) {
    tramos = tramos.flatMap((t) => (t.id ? [t] : t.texto.split(id).flatMap((p, i) => [...(i ? [{ texto: id, id: true }] : []), { texto: p, id: false }])));
  }
  return tramos.filter((t) => t.texto !== "");
}

/** Segmentos `epsg` y `datum` de la barra. */
export function sistemaDe(ctx: ContextoGeo): { sistema: string; datum: string } {
  const m = ctx.estado === "VINCULADO" ? ctx.destino : ctx.marco;
  if (ctx.estado === "PENDIENTE_DECLARAR" || !m) return { sistema: `EPSG: ${SIN_DATO}`, datum: `Datum vertical: ${SIN_DATO}` };
  const datum = `Datum vertical: ${datumDe(m.crs_vertical)}`;
  if (ctx.estado === "SIN_GEOREFERENCIA") return { sistema: "Sistema: local", datum };
  if (ctx.estado === "LOCAL_DECLARADO") return { sistema: `Sistema: local${m.sistema_local?.nombre ? ` · ${m.sistema_local.nombre}` : ""}`, datum };
  return { sistema: `EPSG: ${m.crs_horizontal.epsg ?? SIN_DATO}`, datum };
}

/** Texto del segmento «Marco»: el nombre si es único y corto; si no, el id truncado al medio (en mono). */
export function textoMarco(m: MarcoDoc, todos: readonly MarcoDoc[]): { texto: string; mono: boolean } {
  const unico = todos.filter((x) => x.nombre === m.nombre).length === 1;
  return unico && Array.from(m.nombre).length <= 24 ? { texto: m.nombre, mono: false } : { texto: truncarMedio(m.id), mono: true };
}

export interface ItemMarco {
  id: string;
  etiqueta: string;
  marcado: boolean;
  motivo?: string;
}

/** Ítems del selector. Un marco sin vínculo confirmado con el del modelo se ve, pero no se puede activar. */
export function itemsSelector(ctx: ContextoGeo, paquete: Paquete, elegido: string | null): ItemMarco[] {
  const modelo = ctx.marco?.id ?? null;
  return paquete.marcos.map((m) => {
    const vinculado = paquete.vinculos.some((v) => v.estado === "CONFIRMADO" && ((v.marco_origen_id === modelo && v.marco_destino_id === m.id) || (v.marco_destino_id === modelo && v.marco_origen_id === m.id)));
    const activable = m.id === modelo || vinculado;
    return { id: m.id, etiqueta: `${m.id} · ${m.nombre} · ${ETIQUETA_ESTADO[m.estado_georreferencia]}`, marcado: m.id === elegido, ...(activable ? {} : { motivo: "sin vínculo con el marco del modelo" }) };
  });
}

export function mensajeCarga(estado: EstadoGeorref): string | null {
  if (estado === "EPSG_VALIDADO") return null;
  return `${FRASE_NO_VALIDADA} (${ETIQUETA_ESTADO[estado]}): ${modoCoordenadas(estado) === "local" ? "se muestran coordenadas locales." : "E, N y EL se muestran sin validar."}`;
}

export function mensajeBajada(antes: EstadoGeorref, despues: EstadoGeorref): string | null {
  return ESTADOS.indexOf(despues) < ESTADOS.indexOf(antes) ? `La georreferencia bajó de ${ETIQUETA_ESTADO[antes]} a ${ETIQUETA_ESTADO[despues]}.` : null;
}

export function filasPermisos(estado: EstadoGeorref): [string, string][] {
  const p = PERMISOS[estado];
  const siNo = (x: boolean) => (x ? "Sí" : "No");
  return [
    ["Coordenadas absolutas", p.coordenadas_absolutas === "NO" ? "No" : p.coordenadas_absolutas === "SI" ? "Sí" : "Sí, sin validar"],
    ["Exportar a SIG", siNo(p.exportar_sig)],
    ["Coordenadas al Mandante", siNo(p.coordenadas_mandante)],
  ];
}

/** `dd-mm-aaaa HH:mm` en hora de Chile; sin fecha válida, «sin dato». */
export function fechaChile(iso: string | null | undefined): string {
  const t = iso ? Date.parse(iso) : NaN;
  if (!Number.isFinite(t)) return SIN_DATO;
  const partes = new Intl.DateTimeFormat("es-CL", { timeZone: "America/Santiago", day: "2-digit", month: "2-digit", year: "numeric", hour: "2-digit", minute: "2-digit", hourCycle: "h23" }).formatToParts(new Date(t));
  const p = (k: Intl.DateTimeFormatPartTypes) => partes.find((x) => x.type === k)?.value ?? "";
  return `${p("day")}-${p("month")}-${p("year")} ${p("hour")}:${p("minute")}`;
}

export function filasCajetin(ctx: ContextoGeo, geo: GeoDoc): [string, string][] {
  const m = ctx.marco;
  const sys = ctx.estado === "VINCULADO" ? ctx.destino : m;
  const deGeoref = ctx.declara ? null : " (de la georreferencia del modelo, no de un marco)";
  const epsg = deGeoref ? (geo.crs_horizontal?.epsg ?? null) : (sys?.crs_horizontal.epsg ?? null);
  const datum = datumDe(deGeoref ? geo.crs_vertical : sys?.crs_vertical);
  const unidad = m?.unidades_lineales?.valor;
  const deDestino = ctx.estado === "VINCULADO" && ctx.destino ? ` (del marco destino ${ctx.destino.id})` : "";
  return [
    ["Marco", m ? `${m.nombre} (${m.id})` : SIN_DATO],
    ["Caso", (m && CASOS[m.caso]) || SIN_DATO],
    ["EPSG horizontal", `${epsg ?? SIN_DATO}${deGeoref ?? deDestino}`],
    ["Datum vertical", `${datum}${deGeoref ?? deDestino}`],
    ["Unidad", unidad && unidad !== "PENDIENTE" ? unidad : SIN_DATO],
    ["Declaró", m?.declaracion?.persona ?? SIN_DATO],
    ["Declarado el", fechaChile(m?.declaracion?.fecha)],
  ];
}

export function lineasVinculo(ctx: ContextoGeo): string[] {
  const v = ctx.vinculo;
  if (ctx.estado !== "VINCULADO" || !v || !ctx.destino) return [];
  const mm = (x: number | null | undefined) => (typeof x === "number" ? `${formatoEsCL(x, 2)} mm` : SIN_DATO);
  const n = (uso: string) => v.puntos.filter((q) => q.uso === uso).length;
  return [
    `Destino ${ctx.destino.id} · RMS de ajuste ${mm(v.rms.ajuste_2d_mm)} (2D) y ${mm(v.rms.ajuste_h_mm)} (Δh) · ${n("AJUSTE")} puntos de ajuste y ${n("COMPROBACION")} de comprobación · máximo de comprobación ${mm(v.maximos.comprobacion_2d_mm)} (2D) y ${mm(v.maximos.comprobacion_h_mm)} (Δh).`,
    "El vínculo es una similitud ajustada por mínimos cuadrados, no una transformación geodésica rigurosa.",
  ];
}
