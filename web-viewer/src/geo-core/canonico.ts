// Forma canónica jej.canonico/2 (espejo de server/jej_kernel/canonico.py). Misma salida byte a byte.
import { createHash } from "node:crypto";

export const CANONICO_VERSION = "jej.canonico/2";
const COLECCIONES = ["nodos", "tramos", "componentes", "soportes"] as const;
const LIMITE_ENTERO = 2 ** 53;

function decimales(clave: string): number {
  if (clave.endsWith("_mm")) return 3;
  if (clave.endsWith("_pct")) return 4;
  return 6;
}

/** Redondeo escalado con medio-par explícito y salida por aritmética entera (sin toFixed ni exponentes). */
export function formatearNumero(x: number, clave = ""): string {
  if (!Number.isFinite(x)) throw new Error("NaN/Inf no permitidos en la forma canónica");
  const d = decimales(clave);
  const escala = 10 ** d;
  const escalado = x * escala;
  if (Math.abs(escalado) >= LIMITE_ENTERO) throw new Error(`valor fuera de rango: ${x}`);
  let n = Math.floor(escalado);
  const resto = escalado - n;
  if (resto > 0.5 || (resto === 0.5 && Math.abs(n) % 2 === 1)) n += 1;
  const signo = n < 0 ? "-" : "";
  const a = Math.abs(n);
  const entero = Math.floor(a / escala);
  const frac = a - entero * escala;
  const textoFrac = String(frac).padStart(d, "0").replace(/0+$/, "");
  return `${signo}${entero}` + (textoFrac ? `.${textoFrac}` : "");
}

function emitir(v: unknown, clave = ""): string {
  if (v === null) return "null";
  if (v === true) return "true";
  if (v === false) return "false";
  if (typeof v === "string") return JSON.stringify(v);
  if (typeof v === "number") return Number.isInteger(v) ? String(v) : formatearNumero(v, clave);
  if (Array.isArray(v)) return "[" + v.map((i) => emitir(i, clave)).join(",") + "]";
  if (typeof v === "object") {
    const o = v as Record<string, unknown>;
    return (
      "{" +
      Object.keys(o)
        .sort()
        .map((k) => JSON.stringify(k) + ":" + emitir(o[k], k))
        .join(",") +
      "}"
    );
  }
  throw new Error("tipo no soportado en forma canónica");
}

export function textoCanonico(route: Record<string, unknown>): string {
  const r: Record<string, unknown> = JSON.parse(JSON.stringify(route));
  delete r["relojes"];
  for (const col of COLECCIONES) {
    const arr = r[col] as Array<{ id: string }> | undefined;
    if (arr) arr.sort((a, b) => (a.id < b.id ? -1 : a.id > b.id ? 1 : 0));
  }
  return emitir(r);
}

export function sha256Route(route: Record<string, unknown>): string {
  return createHash("sha256").update(textoCanonico(route), "utf8").digest("hex");
}
