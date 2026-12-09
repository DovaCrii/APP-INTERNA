// Forma canónica del route-model (espejo de server/jej_kernel/canonico.py). Misma salida byte a byte.
// Redondeo por sufijo de clave: _m -> 6; _mm -> 3; _pct -> 4; _deg -> 6; otros -> 6. Enteros emitidos sin ".0".
import { createHash } from "node:crypto";

const COLECCIONES = ["nodos", "tramos", "componentes", "soportes"] as const;

function decimales(clave: string): number {
  if (clave.endsWith("_mm")) return 3;
  if (clave.endsWith("_pct")) return 4;
  return 6;
}

function normalizar(nodo: unknown, clave = ""): unknown {
  if (nodo === null || typeof nodo === "string" || typeof nodo === "boolean") return nodo;
  if (typeof nodo === "number") {
    const r = Number(nodo.toFixed(decimales(clave)));
    return r === 0 ? 0 : r;
  }
  if (Array.isArray(nodo)) return nodo.map((v) => normalizar(v, clave));
  if (typeof nodo === "object") {
    const out: Record<string, unknown> = {};
    for (const [k, v] of Object.entries(nodo as Record<string, unknown>)) out[k] = normalizar(v, k);
    return out;
  }
  throw new Error("tipo no soportado en forma canónica");
}

function stringify(v: unknown): string {
  if (v === null || typeof v !== "object") return JSON.stringify(v);
  if (Array.isArray(v)) return "[" + v.map(stringify).join(",") + "]";
  const o = v as Record<string, unknown>;
  const claves = Object.keys(o).sort();
  return "{" + claves.map((k) => JSON.stringify(k) + ":" + stringify(o[k])).join(",") + "}";
}

export function textoCanonico(route: Record<string, unknown>): string {
  const r: Record<string, unknown> = JSON.parse(JSON.stringify(route));
  delete r["relojes"];
  for (const col of COLECCIONES) {
    const arr = r[col] as Array<{ id: string }> | undefined;
    if (arr) arr.sort((a, b) => (a.id < b.id ? -1 : a.id > b.id ? 1 : 0));
  }
  return stringify(normalizar(r));
}

export function sha256Route(route: Record<string, unknown>): string {
  return createHash("sha256").update(textoCanonico(route), "utf8").digest("hex");
}
