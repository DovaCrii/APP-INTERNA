// Entrada numérica del boceto (README §2.7). Gramática cerrada:
//   `3.5` largo (m)            `-1%` pendiente            `EL 2242.1` cota
//   `dE dN dZ` incremento      `E N EL` o `@E N EL` punto absoluto
// Acepta coma o punto decimal (un solo separador por número) y el signo «−» (U+2212). Rechaza la agrupación de miles («1.234,5», «1,234.5», «1.234.567»). Un triple se interpreta como absoluto si empieza con `@` o si |primer valor| > 1e5 [S].
import type { Vec3 } from "../geo-core/geo";

export type EntradaParseada =
  | { tipo: "largo"; valor_m: number }
  | { tipo: "pendiente"; pct: number }
  | { tipo: "cota"; el_m: number }
  | { tipo: "incremento"; d: Vec3 }
  | { tipo: "absoluto"; p: Vec3 }
  | { tipo: "invalida"; motivo: string };

const NUM = String.raw`[-+]?\d+(?:[.,]\d+)?`;
const RE_LARGO = new RegExp(`^(${NUM})$`);
const RE_PEND = new RegExp(`^(${NUM})\\s*%$`);
const RE_COTA = new RegExp(`^EL\\s+(${NUM})$`, "i");
const RE_TRIPLE = new RegExp(`^(@)?\\s*(${NUM})[\\s;]+(${NUM})[\\s;]+(${NUM})$`);
export const UMBRAL_ABSOLUTO_M = 1e5;

function n(s: string): number {
  return Number(s.replace(",", "."));
}

/** Ayuda de formato que se muestra como marcador del campo y en el aviso de entrada no válida. */
export const AYUDA_ENTRADA = "3,5 · −1 % · EL 99,9 · dE dN dZ";
// Más de un separador en un mismo número es agrupación de miles (rechazada, U1 = C).
const RE_VARIOS_SEP = /\d+[.,]\d*[.,]\d/;

// Un solo punto seguido de exactamente 3 dígitos y sin coma es ambiguo (¿miles o decimal?) solo si la parte entera puede ser un grupo de miles:
// de 1 a 3 dígitos y sin cero inicial («300.010», «1.234»). «0.125», «2242.123» y «299990.500» no lo son (U6 acotada, 7e).
const RE_AMBIGUO = /^[-+]?[1-9]\d{0,2}\.\d{3}$/;
export const MOTIVO_AMBIGUO = "Número ambiguo: use coma decimal (300,010) o escriba sin separador de miles";

export function parsearEntrada(texto: string): EntradaParseada {
  const t = texto.trim().replace(/−/g, "-");
  if (t === "") return { tipo: "invalida", motivo: "vacía" };
  if (t.split(/[\s;@%]+/).some((tok) => RE_AMBIGUO.test(tok))) return { tipo: "invalida", motivo: MOTIVO_AMBIGUO };
  if (RE_VARIOS_SEP.test(t)) return { tipo: "invalida", motivo: "no se admite separador de miles; usa un solo separador decimal (coma o punto)" };
  let m = RE_LARGO.exec(t);
  if (m) return { tipo: "largo", valor_m: n(m[1]) };
  m = RE_PEND.exec(t);
  if (m) return { tipo: "pendiente", pct: n(m[1]) };
  m = RE_COTA.exec(t);
  if (m) return { tipo: "cota", el_m: n(m[1]) };
  m = RE_TRIPLE.exec(t);
  if (m) {
    const v: Vec3 = [n(m[2]), n(m[3]), n(m[4])];
    if (m[1] || Math.abs(v[0]) > UMBRAL_ABSOLUTO_M) return { tipo: "absoluto", p: v };
    return { tipo: "incremento", d: v };
  }
  return { tipo: "invalida", motivo: "formato no reconocido" };
}

/** R-6 (7d): un solo número con la misma gramática que `parsearEntrada` (U1 = C + U6): «299990.5» -> 299990,5; «299.990,5» y «300.010» se rechazan con motivo. */
export function parsearNumero(texto: string): { ok: true; valor: number } | { ok: false; motivo: string } {
  const e = parsearEntrada(texto);
  if (e.tipo === "largo") return { ok: true, valor: e.valor_m };
  return { ok: false, motivo: e.tipo === "invalida" ? e.motivo : "se espera un solo número" };
}

export interface ContextoEntrada {
  /** Último punto del trazado (proyectado, m). */
  prev: Vec3;
  /** Punto actual del cursor (proyectado, m), ya con plano de trabajo/restricciones aplicados. */
  cursor: Vec3;
}

/** Calcula el punto resultante de aplicar la entrada numérica. Devuelve null si no se puede (p. ej. largo con cursor sobre prev). */
export function aplicarEntrada(e: EntradaParseada, ctx: ContextoEntrada): Vec3 | null {
  const { prev, cursor } = ctx;
  switch (e.tipo) {
    case "absoluto":
      return e.p;
    case "incremento":
      return [prev[0] + e.d[0], prev[1] + e.d[1], prev[2] + e.d[2]];
    case "cota":
      return [cursor[0], cursor[1], e.el_m];
    case "largo": {
      // Largo 3D en la dirección prev -> cursor [S].
      const d: Vec3 = [cursor[0] - prev[0], cursor[1] - prev[1], cursor[2] - prev[2]];
      const l = Math.hypot(d[0], d[1], d[2]);
      if (l < 1e-9) return null;
      const k = e.valor_m / l;
      return [prev[0] + d[0] * k, prev[1] + d[1] * k, prev[2] + d[2] * k];
    }
    case "pendiente": {
      // Mantiene la dirección y el largo horizontal del cursor y fija dZ = Lh·p/100.
      const dE = cursor[0] - prev[0];
      const dN = cursor[1] - prev[1];
      if (Math.hypot(dE, dN) < 1e-9) return null;
      return [cursor[0], cursor[1], prev[2] + (Math.hypot(dE, dN) * e.pct) / 100];
    }
    default:
      return null;
  }
}
