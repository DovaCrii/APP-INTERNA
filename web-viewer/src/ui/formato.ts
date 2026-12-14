// Formato numérico es-CL para lo que se MUESTRA (v3 T-t4): coma decimal, punto de miles, signo menos U+2212 y «sin dato» para ausentes.
// Lo que se COPIA o se exporta no usa este formato: punto decimal, sin miles, signo ASCII (ver textoCopia). No toca geo-core/canonico.ts.
export const SIN_DATO = "sin dato";
const MENOS = "−";

const valido = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v);

/** 489573.2143 con 3 decimales → «489.573,214». Siempre agrupa de a 3 desde 1.000 (sin la excepción de 4 dígitos de Intl; decisión [S]). */
export function formatoEsCL(v: number | null | undefined, decimales = 3): string {
  if (!valido(v)) return SIN_DATO;
  const t = Math.abs(v).toFixed(decimales);
  const [entera, frac] = t.split(".");
  const agrupada = entera.replace(/\B(?=(\d{3})+(?!\d))/g, ".");
  const cuerpo = frac === undefined ? agrupada : `${agrupada},${frac}`;
  const esCero = /^[0.,]*$/.test(cuerpo); // −0 y −0,0004 redondeado a 0 no llevan signo
  return v < 0 && !esCero ? `${MENOS}${cuerpo}` : cuerpo;
}

/** Valor con unidad pegada por espacio fino no separable: «10,000 m»; ausente → «sin dato» (sin unidad). */
export function conUnidad(v: number | null | undefined, unidad: string, decimales = 3): string {
  return valido(v) ? `${formatoEsCL(v, decimales)} ${unidad}` : SIN_DATO;
}

const PATRON = /^-?(?:\d{1,3}(?:\.\d{3})+|\d+)(?:,\d+)?$/;

/** Inverso de formatoEsCL; acepta «−» o «-». «sin dato», vacío o texto mal formado → null (nunca NaN ni 0 silencioso). */
export function parsearEsCL(texto: string | null | undefined): number | null {
  if (typeof texto !== "string") return null;
  const t = texto.trim().replace(/−/g, "-");
  if (!PATRON.test(t)) return null;
  const n = Number(t.replace(/\./g, "").replace(",", "."));
  return Number.isFinite(n) ? n : null;
}

/** Texto para el portapapeles: punto decimal, sin miles, signo ASCII; ausente → cadena vacía. */
export function textoCopia(v: number | null | undefined, decimales = 3): string {
  if (!valido(v)) return "";
  const t = v.toFixed(decimales);
  return /^-0(\.0*)?$/.test(t) ? t.slice(1) : t;
}
