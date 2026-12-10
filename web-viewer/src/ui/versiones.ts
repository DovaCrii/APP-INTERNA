// Línea de versiones: fecha y procedencia del reloj de diseño de cada versión, o «sin dato». Nunca se inventa una fecha.
export interface RelojDiseno {
  valor?: string | null;
  procedencia?: string;
  fuente?: string;
}

export interface CfgVersion {
  version: number;
  titulo?: string;
  relojes?: { diseno?: RelojDiseno };
}

export interface ItemVersion {
  version: number;
  /** Fecha (AAAA-MM-DD, tal como viene en el reloj de diseño) o «sin dato». */
  fecha: string;
  /** Procedencia declarada del reloj (FIXTURE, DECLARADA, …) o «sin dato». */
  procedencia: string;
  /** Versión de la que esta es copia FIXTURE (v3 de v1, v4 de v2), si el título lo declara. */
  copiaDe: number | null;
  texto: string;
}

const ISO = /^(\d{4}-\d{2}-\d{2})T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$/;

export function itemVersion(version: number, cfg: CfgVersion | null): ItemVersion {
  const m = cfg?.titulo?.match(/copia FIXTURE de v(\d+)/);
  const copiaDe = m ? Number(m[1]) : null;
  const r = cfg?.relojes?.diseno;
  const f = typeof r?.valor === "string" ? ISO.exec(r.valor) : null;
  const fecha = f ? f[1] : "sin dato";
  const procedencia = f && r?.procedencia && r.procedencia !== "NO_APLICA" ? r.procedencia : "sin dato";
  const pieza = copiaDe !== null ? `copia FIXTURE de v${copiaDe}` : "";
  const reloj = fecha === "sin dato" ? "fecha de diseño: sin dato" : `diseño ${fecha} · ${procedencia}`;
  return { version, fecha, procedencia, copiaDe, texto: [`v${version}`, pieza, reloj].filter(Boolean).join(" · ") };
}
