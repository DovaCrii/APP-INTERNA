// Comparación C1 (comparison/1): validación estricta del JSON, símbolos y vínculo con los elementos del visor. Lógica pura.
// La validación es manual (sin ajv) porque ajv compila con `new Function`, prohibido en el build (ADR 0023). La prueba de
// Vitest cruza este validador con el esquema contracts/schemas/comparison-1.schema.json.
export type Categoria = "AGREGADO" | "QUITADO" | "DESPLAZADO" | "MODIFICADO" | "SIN_CAMBIO";
export const CATEGORIAS: readonly Categoria[] = ["AGREGADO", "QUITADO", "DESPLAZADO", "MODIFICADO", "SIN_CAMBIO"];
const CLASES = ["NODO", "TRAMO", "COMPONENTE", "SOPORTE"];

/** Símbolo de cada categoría (el color nunca va solo: ESPEC §4 «color + forma + texto»). */
export const SIMBOLO: Record<Categoria, string> = { AGREGADO: "+", QUITADO: "−", DESPLAZADO: "↔", MODIFICADO: "Δ", SIN_CAMBIO: "=" };
export const NOMBRE: Record<Categoria, string> = {
  AGREGADO: "agregado",
  QUITADO: "quitado",
  DESPLAZADO: "desplazado",
  MODIFICADO: "modificado",
  SIN_CAMBIO: "sin cambio",
};
/** Token CSS del color de cada categoría. */
export const TOKEN: Record<Categoria, string> = {
  AGREGADO: "cmp-agregado",
  QUITADO: "cmp-quitado",
  DESPLAZADO: "cmp-desplazado",
  MODIFICADO: "cmp-modificado",
  SIN_CAMBIO: "cmp-sin-cambio",
};

export interface FilaC1 {
  elemento_id: string;
  clase_elemento: string;
  categoria: Categoria;
  desplazamiento_mm: number | null;
  cambios_atributos: string[];
}

export interface ComparacionC1 {
  schema: "jej.comparison/1";
  tipo: "C1" | "C2" | "C3";
  entradas: { a: { etiqueta: string; route_sha256: string; georeference_id?: string }; b: { etiqueta: string; route_sha256: string; georeference_id?: string } };
  tolerancias: { c1_tol_pos_mm: { valor: number; unidad: "mm"; fuente: string } };
  resultados: FilaC1[];
  resumen: Record<"agregado" | "quitado" | "desplazado" | "modificado" | "sin_cambio", number>;
  que_no_demuestra: string[];
  relojes: unknown;
}

export type ResultadoValidacion = { ok: true; c: ComparacionC1 } | { ok: false; errores: string[] };

const esObj = (x: unknown): x is Record<string, unknown> => typeof x === "object" && x !== null && !Array.isArray(x);
const esTexto = (x: unknown): x is string => typeof x === "string" && x.length > 0;
const SHA = /^[0-9a-f]{64}$/;
const ID = /^[A-Z0-9][A-Z0-9._-]{0,63}$/;
const CLAVES_RAIZ = ["schema", "tipo", "entradas", "tolerancias", "resultados", "resumen", "que_no_demuestra", "relojes"];
const CLAVES_RESUMEN = ["agregado", "quitado", "desplazado", "modificado", "sin_cambio"];

/** Rechaza el documento completo ante cualquier incumplimiento: no se acepta una comparación parcial. */
export function validarComparacion(x: unknown): ResultadoValidacion {
  const err: string[] = [];
  if (!esObj(x)) return { ok: false, errores: ["la comparación no es un objeto"] };
  for (const k of CLAVES_RAIZ) if (!(k in x)) err.push(`falta «${k}»`);
  for (const k of Object.keys(x)) if (!CLAVES_RAIZ.includes(k)) err.push(`propiedad no permitida «${k}»`);
  if (x.schema !== "jej.comparison/1") err.push("schema debe ser jej.comparison/1");
  if (!["C1", "C2", "C3"].includes(x.tipo as string)) err.push("tipo inválido");

  if (esObj(x.entradas)) {
    for (const lado of ["a", "b"] as const) {
      const e = (x.entradas as Record<string, unknown>)[lado];
      if (!esObj(e) || !esTexto(e.etiqueta) || typeof e.route_sha256 !== "string" || !SHA.test(e.route_sha256)) err.push(`entradas.${lado}: requiere etiqueta y route_sha256 (64 hex)`);
    }
  } else if ("entradas" in x) err.push("entradas debe ser un objeto");

  if (esObj(x.tolerancias)) {
    const t = (x.tolerancias as Record<string, unknown>).c1_tol_pos_mm;
    if (!esObj(t)) err.push("tolerancias.c1_tol_pos_mm: falta");
    else {
      if (typeof t.valor !== "number" || !Number.isFinite(t.valor) || t.valor < 0) err.push("tolerancias.c1_tol_pos_mm.valor: número >= 0");
      if (t.unidad !== "mm") err.push("tolerancias.c1_tol_pos_mm.unidad debe ser «mm»");
      if (!esTexto(t.fuente)) err.push("tolerancias.c1_tol_pos_mm.fuente: obligatoria (la tolerancia sin fuente se rechaza)");
    }
  } else if ("tolerancias" in x) err.push("tolerancias debe ser un objeto");

  const cuenta: Record<string, number> = { agregado: 0, quitado: 0, desplazado: 0, modificado: 0, sin_cambio: 0 };
  if (Array.isArray(x.resultados)) {
    x.resultados.forEach((f, i) => {
      if (!esObj(f)) return err.push(`resultados[${i}]: no es un objeto`);
      const extra = Object.keys(f).filter((k) => !["elemento_id", "clase_elemento", "categoria", "desplazamiento_mm", "cambios_atributos"].includes(k));
      if (extra.length) err.push(`resultados[${i}]: propiedad no permitida ${extra.join(", ")}`);
      if (typeof f.elemento_id !== "string" || !ID.test(f.elemento_id)) err.push(`resultados[${i}].elemento_id inválido`);
      if (!CLASES.includes(f.clase_elemento as string)) err.push(`resultados[${i}].clase_elemento inválida`);
      if (!CATEGORIAS.includes(f.categoria as Categoria)) err.push(`resultados[${i}].categoria inválida`);
      else cuenta[(f.categoria as string).toLowerCase()]++;
      const d = f.desplazamiento_mm;
      if (!(d === null || (typeof d === "number" && Number.isFinite(d) && d >= 0))) err.push(`resultados[${i}].desplazamiento_mm inválido`);
      if (!Array.isArray(f.cambios_atributos) || !f.cambios_atributos.every((c) => typeof c === "string")) err.push(`resultados[${i}].cambios_atributos inválido`);
    });
  } else if ("resultados" in x) err.push("resultados debe ser una lista");

  if (esObj(x.resumen)) {
    for (const k of CLAVES_RESUMEN) {
      const v = (x.resumen as Record<string, unknown>)[k];
      if (!Number.isInteger(v)) err.push(`resumen.${k}: entero`);
      else if (Array.isArray(x.resultados) && v !== cuenta[k]) err.push(`resumen.${k}=${v} no coincide con los resultados (${cuenta[k]})`);
    }
    for (const k of Object.keys(x.resumen)) if (!CLAVES_RESUMEN.includes(k)) err.push(`resumen: propiedad no permitida «${k}»`);
  } else if ("resumen" in x) err.push("resumen debe ser un objeto");

  if (!Array.isArray(x.que_no_demuestra) || x.que_no_demuestra.length < 1 || !x.que_no_demuestra.every(esTexto)) {
    err.push("que_no_demuestra: al menos un texto no vacío (la comparación sin «qué no demuestra» se rechaza)");
  }
  if ("relojes" in x && !esObj(x.relojes)) err.push("relojes debe ser un objeto");

  return err.length ? { ok: false, errores: err } : { ok: true, c: x as unknown as ComparacionC1 };
}

export interface ElementoVinculable {
  jej_id: string;
  grupo: string | null;
  props: Record<string, unknown>;
}

/** ¿El elemento 3D representa al elemento de ruta `id`? (misma identidad, mismo grupo, mismo nodo o `id.` + sufijo). */
export function representa(e: ElementoVinculable, id: string): boolean {
  return e.jej_id === id || e.grupo === id || e.props.nodo === id || e.jej_id.startsWith(`${id}.`);
}

/** Elementos 3D de un elemento de ruta. */
export function elementosDe(id: string, elementos: readonly ElementoVinculable[]): string[] {
  return elementos.filter((e) => representa(e, id)).map((e) => e.jej_id);
}

/** Qué lado de la comparación es un modelo, según el SHA del route-model del que salió (manifiesto.origen). */
export function ladoDeModelo(c: ComparacionC1, routeSha256: string | null | undefined): "A" | "B" | null {
  if (!routeSha256) return null;
  if (c.entradas.a.route_sha256 === routeSha256) return "A";
  if (c.entradas.b.route_sha256 === routeSha256) return "B";
  return null;
}

/** jej_id (3D) → categoría. Si un elemento 3D corresponde a varias filas se queda con la de mayor gravedad. */
export function categoriasPorElemento(c: ComparacionC1, elementos: readonly ElementoVinculable[]): Map<string, Categoria> {
  const gravedad: Categoria[] = ["QUITADO", "AGREGADO", "DESPLAZADO", "MODIFICADO", "SIN_CAMBIO"];
  const out = new Map<string, Categoria>();
  for (const f of c.resultados) {
    for (const id of elementosDe(f.elemento_id, elementos)) {
      const previa = out.get(id);
      if (!previa || gravedad.indexOf(f.categoria) < gravedad.indexOf(previa)) out.set(id, f.categoria);
    }
  }
  return out;
}

/** Conteos por categoría de las filas del documento. */
export function conteos(c: ComparacionC1): Record<Categoria, number> {
  const o = { AGREGADO: 0, QUITADO: 0, DESPLAZADO: 0, MODIFICADO: 0, SIN_CAMBIO: 0 };
  for (const f of c.resultados) o[f.categoria]++;
  return o;
}
