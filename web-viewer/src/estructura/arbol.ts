// Árbol de estructura por jej_id (capa → grupo → elemento). Lógica pura: sin DOM ni three.js.
export interface ElementoArbol {
  jej_id: string;
  capa: string;
  grupo: string | null;
  tipo: string;
  desc?: string;
}

export interface CapaArbol {
  k: string;
  label: string;
}

export interface NodoArbol {
  /** Identificador único del nodo dentro del árbol (el de una hoja es su jej_id). */
  id: string;
  tipo: "capa" | "grupo" | "elemento";
  etiqueta: string;
  hijos: NodoArbol[];
  /** Solo en hojas. */
  jej_id?: string;
  /** Cantidad de hojas bajo el nodo (1 en una hoja). */
  hojas: number;
}

export type ResultadoArbol = { ok: true; raiz: NodoArbol[]; hojas: number } | { ok: false; error: string; duplicados: string[] };

/**
 * Construye el árbol. Un jej_id repetido es un error de datos: no se construye nada (ni árbol parcial)
 * y se informa cuáles ids están duplicados.
 */
export function construirArbol(elementos: readonly ElementoArbol[], capas: readonly CapaArbol[]): ResultadoArbol {
  const vistos = new Set<string>();
  const dup = new Set<string>();
  for (const e of elementos) {
    if (vistos.has(e.jej_id)) dup.add(e.jej_id);
    vistos.add(e.jej_id);
  }
  if (dup.size) {
    const ids = [...dup].sort();
    return { ok: false, error: `jej_id duplicado: ${ids.join(", ")}`, duplicados: ids };
  }
  const orden = capas.map((c) => c.k);
  const etiquetas = new Map(capas.map((c) => [c.k, c.label]));
  for (const e of elementos) {
    if (!etiquetas.has(e.capa)) {
      etiquetas.set(e.capa, e.capa);
      orden.push(e.capa);
    }
  }
  const raiz: NodoArbol[] = [];
  for (const capa of orden) {
    const deCapa = elementos.filter((e) => e.capa === capa).sort((a, b) => (a.jej_id < b.jej_id ? -1 : 1));
    if (!deCapa.length) continue;
    const hijos: NodoArbol[] = [];
    const grupos = new Map<string, NodoArbol>();
    for (const e of deCapa) {
      const hoja: NodoArbol = { id: e.jej_id, tipo: "elemento", etiqueta: e.jej_id, hijos: [], jej_id: e.jej_id, hojas: 1 };
      if (e.grupo) {
        let g = grupos.get(e.grupo);
        if (!g) {
          g = { id: `grupo:${capa}:${e.grupo}`, tipo: "grupo", etiqueta: e.grupo, hijos: [], hojas: 0 };
          grupos.set(e.grupo, g);
          hijos.push(g);
        }
        g.hijos.push(hoja);
        g.hojas++;
      } else {
        hijos.push(hoja);
      }
    }
    raiz.push({ id: `capa:${capa}`, tipo: "capa", etiqueta: etiquetas.get(capa)!, hijos, hojas: deCapa.length });
  }
  return { ok: true, raiz, hojas: elementos.length };
}

const norm = (s: string) => s.normalize("NFD").replace(/\p{Diacritic}/gu, "").toLowerCase();

/**
 * Filtra por texto (sin distinguir mayúsculas ni tildes) sobre jej_id, tipo y descripción de las hojas,
 * y sobre la etiqueta de capas y grupos (si coincide una capa o un grupo se conservan todas sus hojas).
 * Los ancestros de una hoja que coincide se conservan. Texto vacío = árbol completo.
 */
export function filtrarArbol(raiz: readonly NodoArbol[], texto: string, datos: ReadonlyMap<string, ElementoArbol>): NodoArbol[] {
  const q = norm(texto.trim());
  if (!q) return raiz.map((n) => n);
  const coincideHoja = (n: NodoArbol) => {
    const e = datos.get(n.jej_id ?? "");
    return norm(n.etiqueta).includes(q) || (!!e && (norm(e.tipo).includes(q) || norm(e.desc ?? "").includes(q)));
  };
  const rec = (n: NodoArbol, ancestroCoincide: boolean): NodoArbol | null => {
    if (n.tipo === "elemento") return ancestroCoincide || coincideHoja(n) ? n : null;
    const propio = ancestroCoincide || norm(n.etiqueta).includes(q);
    const hijos = n.hijos.map((h) => rec(h, propio)).filter((h): h is NodoArbol => h !== null);
    if (!hijos.length) return null;
    return { ...n, hijos, hojas: hijos.reduce((s, h) => s + h.hojas, 0) };
  };
  return raiz.map((n) => rec(n, false)).filter((n): n is NodoArbol => n !== null);
}

export interface FilaArbol {
  nodo: NodoArbol;
  nivel: number;
  expandido: boolean | null;
  padre: string | null;
}

/** Filas visibles en orden de lectura; los hijos de un nodo colapsado no aparecen. `forzar` expande todo (búsqueda activa). */
export function filasVisibles(raiz: readonly NodoArbol[], colapsados: ReadonlySet<string>, forzar = false): FilaArbol[] {
  const out: FilaArbol[] = [];
  const rec = (n: NodoArbol, nivel: number, padre: string | null) => {
    const tieneHijos = n.hijos.length > 0;
    const exp = tieneHijos ? forzar || !colapsados.has(n.id) : null;
    out.push({ nodo: n, nivel, expandido: exp, padre });
    if (exp) for (const h of n.hijos) rec(h, nivel + 1, n.id);
  };
  for (const n of raiz) rec(n, 1, null);
  return out;
}

/** Hojas (jej_id) del árbol, en orden de lectura. */
export function hojasDe(raiz: readonly NodoArbol[]): string[] {
  const out: string[] = [];
  const rec = (n: NodoArbol) => (n.tipo === "elemento" ? out.push(n.jej_id!) : n.hijos.forEach(rec));
  raiz.forEach(rec);
  return out;
}

/** Ids de los ancestros de una hoja (para expandirlos al sincronizar la selección). */
export function ancestrosDe(raiz: readonly NodoArbol[], jej_id: string): string[] {
  const ruta: string[] = [];
  const rec = (n: NodoArbol): boolean => {
    if (n.tipo === "elemento") return n.jej_id === jej_id;
    ruta.push(n.id);
    if (n.hijos.some(rec)) return true;
    ruta.pop();
    return false;
  };
  raiz.some(rec);
  return ruta;
}
