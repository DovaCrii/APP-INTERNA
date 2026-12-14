// Medición múltiple (M1..Mn): lista de mediciones y texto en formato técnico. Lógica pura; medir() no se modifica.
import type { Vec3 } from "../geo-core/geo";
import { formatoEsCL } from "../ui/formato";
import type { Medicion } from "./medicion";

const f3 = (v: number) => v.toFixed(3);
const f2 = (v: number) => v.toFixed(2);
const punto = (p: Vec3) => `(E ${f3(p[0])}, N ${f3(p[1])}, EL ${f3(p[2])})`;

export function rotuloMedicion(indice: number): string {
  return `M${indice + 1}`;
}

/** Rótulo corto para el lienzo: «M2 · 10.000 m». */
export function rotuloCorto(indice: number, m: Medicion): string {
  return `${rotuloMedicion(indice)} · ${formatoEsCL(m.L3d_m, 3)} m`; // pantalla: es-CL; formatoTecnico (copia) conserva punto decimal
}

/**
 * Texto técnico para copiar: una línea por medición con distancias en m (3 decimales), pendiente en % (2 decimales)
 * y los dos puntos en E/N/EL (m). La pendiente es 100·ΔZ/Lh; sin dato («—») si Lh es casi cero.
 */
export function formatoTecnico(lista: readonly Medicion[]): string {
  const filas = lista.map((m, i) =>
    [
      `${rotuloMedicion(i)}: L3D=${f3(m.L3d_m)} m; Lh=${f3(m.Lh_m)} m; dE=${f3(m.dE_m)} m; dN=${f3(m.dN_m)} m; dZ=${f3(m.dZ_m)} m; pend=${m.pend_pct === null ? "—" : `${f2(m.pend_pct)} %`}`,
      `    A=${punto(m.a)} m; B=${punto(m.b)} m`,
    ].join("\n"),
  );
  return [`Mediciones (${lista.length}) · E/N/EL en m, ejes proyectados`, ...filas].join("\n");
}
