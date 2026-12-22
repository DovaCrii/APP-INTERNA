// Coloreo por atributo: clasificación pura (sin DOM ni three.js) de los elementos del modelo.
// Numéricos → cuantiles calculados de los datos visibles (ningún corte constante); categóricos → valores distintos.
// Todo valor sin dato (atributo ausente o inexistente) cae en «sin dato».
export type Valor = number | string | null;

export interface ElementoColoreable {
  jej_id: string;
  capa: string;
  tipo: string;
  props: Record<string, unknown>;
}

export interface DefAtributo {
  clave: string;
  etiqueta: string;
  /** Unidad por sufijo del nombre (`_m`, `_mm`, `_pct`, `_deg`); null si no tiene. */
  unidad: string | null;
  origen: "nucleo" | "propiedad" | "derivado";
}

export interface Clase {
  indice: number;
  /** Texto de la leyenda: valor (categórico) o rango con unidad (numérico). */
  etiqueta: string;
  n: number;
  min?: number;
  max?: number;
  valor?: string;
}

export interface Clasificacion {
  clave: string;
  tipo: "numerica" | "categorica" | "inexistente";
  unidad: string | null;
  clases: Clase[];
  /** Cantidad de elementos visibles sin dato para este atributo. */
  sinDato: number;
  /** Elementos visibles considerados. */
  total: number;
  /** jej_id → índice de clase; -1 = sin dato. Incluye también a los elementos no visibles. */
  asignacion: Map<string, number>;
}

/** Cantidad de clases por cuantil (quintiles): es una convención de presentación, no un umbral de ingeniería. */
export const CLASES_NUMERICAS = 5;
/** Colores categóricos disponibles (tokens --cat-1..8); si hay más valores, el último agrupa «otros». */
export const COLORES_CATEGORICOS = 8;

const UNIDADES: Array<[string, string]> = [["_mm", "mm"], ["_m", "m"], ["_pct", "%"], ["_deg", "°"]];

export function unidadDe(clave: string): string | null {
  for (const [suf, u] of UNIDADES) if (clave.endsWith(suf)) return u;
  return null;
}

const NUCLEO: Array<[string, string]> = [["capa", "Capa"], ["tipo", "Tipo"]];
const DERIVADOS: Array<[string, string]> = [
  ["cota_eje_m", "Cota EL del eje (punto medio) o del punto"],
  ["pendiente_eje_pct", "Pendiente del eje"],
];

const esEscalar = (v: unknown): v is number | string => (typeof v === "number" && Number.isFinite(v)) || typeof v === "string";

/** Copia de un elemento con sus vectores `*_m` llevados a otras coordenadas (solo para mostrar; el modelo no cambia). */
export function enOtrasCoordenadas<T extends ElementoColoreable>(e: T, convertir: (p: [number, number, number]) => readonly [number, number, number]): T {
  const props: Record<string, unknown> = {};
  for (const [k, v] of Object.entries(e.props)) {
    const p = /_m$/.test(k) ? vec3(v) : null;
    props[k] = p ? [...convertir(p)] : v;
  }
  return { ...e, props };
}

/** Atributos que se pueden usar para colorear: núcleo (capa, tipo), derivados del eje y propiedades escalares del manifiesto. */
export function atributosDisponibles(elementos: readonly ElementoColoreable[]): DefAtributo[] {
  const out: DefAtributo[] = NUCLEO.map(([clave, etiqueta]) => ({ clave, etiqueta, unidad: null, origen: "nucleo" as const }));
  const props = new Set<string>();
  for (const e of elementos) for (const [k, v] of Object.entries(e.props)) if (k !== "grupo" && esEscalar(v)) props.add(k);
  for (const k of [...props].sort()) out.push({ clave: k, etiqueta: k, unidad: unidadDe(k), origen: "propiedad" });
  for (const [clave, etiqueta] of DERIVADOS) {
    if (elementos.some((e) => valorAtributo(e, clave) !== null)) out.push({ clave, etiqueta, unidad: unidadDe(clave), origen: "derivado" });
  }
  return out;
}

const vec3 = (v: unknown): [number, number, number] | null =>
  Array.isArray(v) && v.length === 3 && v.every((x) => typeof x === "number" && Number.isFinite(x)) ? (v as [number, number, number]) : null;

export function valorAtributo(e: ElementoColoreable, clave: string): Valor {
  if (clave === "capa") return e.capa;
  if (clave === "tipo") return e.tipo;
  if (clave === "cota_eje_m" || clave === "pendiente_eje_pct") {
    const a = vec3(e.props.eje_desde_m);
    const b = vec3(e.props.eje_hasta_m);
    if (clave === "cota_eje_m") {
      if (a && b) return (a[2] + b[2]) / 2;
      const p = vec3(e.props.punto_m);
      return p ? p[2] : null;
    }
    if (!a || !b) return null;
    const lh = Math.hypot(b[0] - a[0], b[1] - a[1]);
    return lh < 1e-6 ? null : (100 * (b[2] - a[2])) / lh; // misma convención que medir() y ruta.py
  }
  const v = e.props[clave];
  return esEscalar(v) ? v : null;
}

export function formatoNumero(v: number): string {
  return String(Number(v.toFixed(3)));
}

function etiquetaRango(min: number, max: number, unidad: string | null): string {
  const u = unidad ? ` ${unidad}` : "";
  return min === max ? `${formatoNumero(min)}${u}` : `${formatoNumero(min)} a ${formatoNumero(max)}${u}`;
}

/**
 * Cortes por cuantiles de `valores`: el corte i (i = 1..k−1) es el valor con rango ceil(n·i/k) en el orden ascendente.
 * Se descartan cortes repetidos y los iguales al máximo, de modo que ninguna clase queda vacía.
 */
export function cortesCuantiles(valores: readonly number[], k: number): number[] {
  const v = [...valores].sort((a, b) => a - b);
  const n = v.length;
  if (n === 0 || k < 2) return [];
  const max = v[n - 1];
  const cortes: number[] = [];
  for (let i = 1; i < k; i++) {
    const c = v[Math.ceil((n * i) / k) - 1];
    if (c < max && (cortes.length === 0 || c > cortes[cortes.length - 1])) cortes.push(c);
  }
  return cortes;
}

const claseNumerica = (x: number, cortes: readonly number[]) => cortes.filter((c) => x > c).length;

/**
 * Clasifica `elementos` por `clave`. Las estadísticas (cuantiles, conteos) usan solo los elementos visibles
 * (`visible(e)`); los no visibles reciben clase con los mismos cortes para que reaparezcan coherentes.
 */
export function clasificar(elementos: readonly ElementoColoreable[], clave: string, visible: (e: ElementoColoreable) => boolean = () => true): Clasificacion {
  const unidad = unidadDe(clave);
  const valores = new Map<string, Valor>(elementos.map((e) => [e.jej_id, valorAtributo(e, clave)]));
  const vis = elementos.filter(visible);
  const asignacion = new Map<string, number>(elementos.map((e) => [e.jej_id, -1]));
  const conDato = vis.filter((e) => valores.get(e.jej_id) !== null);
  const sinDato = vis.length - conDato.length;
  const todosNumeros = conDato.length > 0 && conDato.every((e) => typeof valores.get(e.jej_id) === "number");
  const existe = elementos.some((e) => valores.get(e.jej_id) !== null);
  if (!existe) return { clave, tipo: "inexistente", unidad, clases: [], sinDato, total: vis.length, asignacion };

  if (todosNumeros || (conDato.length === 0 && elementos.every((e) => valores.get(e.jej_id) === null || typeof valores.get(e.jej_id) === "number"))) {
    const nums = conDato.map((e) => valores.get(e.jej_id) as number);
    const cortes = cortesCuantiles(nums, CLASES_NUMERICAS);
    const grupos: number[][] = Array.from({ length: cortes.length + 1 }, () => []);
    for (const x of nums) grupos[claseNumerica(x, cortes)].push(x);
    const clases: Clase[] = grupos
      .map((g, indice) => ({ indice, g }))
      .filter(({ g }) => g.length)
      .map(({ indice, g }) => ({ indice, etiqueta: etiquetaRango(Math.min(...g), Math.max(...g), unidad), n: g.length, min: Math.min(...g), max: Math.max(...g) }));
    // los índices de clase se compactan al orden de aparición para que los colores sean consecutivos
    const remap = new Map(clases.map((c, i) => [c.indice, i]));
    for (const e of elementos) {
      const x = valores.get(e.jej_id);
      if (typeof x === "number") asignacion.set(e.jej_id, remap.get(claseNumerica(x, cortes)) ?? -1);
    }
    return { clave, tipo: "numerica", unidad, clases: clases.map((c, i) => ({ ...c, indice: i })), sinDato, total: vis.length, asignacion };
  }

  // categórico: valores distintos (como texto), por frecuencia descendente y luego alfabético
  const cuenta = new Map<string, number>();
  for (const e of conDato) cuenta.set(String(valores.get(e.jej_id)), (cuenta.get(String(valores.get(e.jej_id))) ?? 0) + 1);
  const orden = [...cuenta.entries()].sort((a, b) => b[1] - a[1] || (a[0] < b[0] ? -1 : 1));
  const propios = orden.length > COLORES_CATEGORICOS ? orden.slice(0, COLORES_CATEGORICOS - 1) : orden;
  const clases: Clase[] = propios.map(([valor, n], indice) => ({ indice, etiqueta: valor, n, valor }));
  const resto = orden.slice(propios.length);
  if (resto.length) clases.push({ indice: clases.length, etiqueta: `otros (${resto.length} valores)`, n: resto.reduce((s, [, n]) => s + n, 0) });
  const indiceDe = new Map(propios.map(([valor], i) => [valor, i]));
  for (const e of elementos) {
    const x = valores.get(e.jej_id);
    if (x === null || x === undefined) continue;
    asignacion.set(e.jej_id, indiceDe.get(String(x)) ?? (resto.length ? clases.length - 1 : -1));
  }
  return { clave, tipo: "categorica", unidad, clases, sinDato, total: vis.length, asignacion };
}
