// QA rápida R-PEND (espejo TS de server/jej_kernel/reglas.py::r_pend). Mismos fixtures que Python.
export interface Nodo {
  id: string;
  e_m: number;
  n_m: number;
  el_m: number;
}
export interface Tramo {
  id: string;
  desde: string;
  hasta: string;
}
export interface Ruta {
  nodos: Nodo[];
  tramos: Tramo[];
}
export interface ParametrosPend {
  pend_min_pct: { valor: number };
  pend_max_pct: { valor: number };
}
export type Veredicto = "OK" | "FALLA" | "NO_EVALUADO";
export interface ResultadoPend {
  regla: "R-PEND";
  elemento_id: string;
  veredicto: Veredicto;
  valor: number | null;
  unidad: "pct";
  limite: number | null;
  codigo: string | null;
}

const EPS = 1e-9;

export function rPend(ruta: Ruta, p: ParametrosPend): ResultadoPend[] {
  const nodos = new Map(ruta.nodos.map((n) => [n.id, n]));
  const pmin = p.pend_min_pct.valor;
  const pmax = p.pend_max_pct.valor;
  const out: ResultadoPend[] = ruta.tramos.map((t) => {
    const a = nodos.get(t.desde);
    const b = nodos.get(t.hasta);
    const base = { regla: "R-PEND" as const, elemento_id: t.id, unidad: "pct" as const };
    if (!a || !b) {
      return { ...base, veredicto: "NO_EVALUADO", valor: null, limite: null, codigo: "REFERENCIA_INEXISTENTE" };
    }
    const lh = Math.hypot(b.e_m - a.e_m, b.n_m - a.n_m);
    if (lh < 1e-6) {
      return { ...base, veredicto: "NO_EVALUADO", valor: null, limite: null, codigo: "TRAMO_VERTICAL" };
    }
    const pend = (100 * (b.el_m - a.el_m)) / lh;
    if (pend < pmin - EPS) return { ...base, veredicto: "FALLA", valor: pend, limite: pmin, codigo: null };
    if (pend > pmax + EPS) return { ...base, veredicto: "FALLA", valor: pend, limite: pmax, codigo: null };
    return { ...base, veredicto: "OK", valor: pend, limite: null, codigo: null };
  });
  return out.sort((x, y) => (x.elemento_id < y.elemento_id ? -1 : x.elemento_id > y.elemento_id ? 1 : 0));
}
