// Medición múltiple (M1..Mn): lista de mediciones y texto en formato técnico. Lógica pura; medir() no se modifica.
import type { Vec3 } from "../geo-core/geo";
import { ejesDe, type ModoCoord } from "../app/marcos";
import { formatoEsCL } from "../ui/formato";
import type { Medicion } from "./medicion";

const f3 = (v: number) => v.toFixed(3);
const f2 = (v: number) => v.toFixed(2);

/** En qué coordenadas se muestran los puntos y deltas (distancia 3D, horizontal y pendiente salen siempre del modelo). */
export interface VistaMedicion {
  modo: ModoCoord;
  aVista: (p: Vec3) => Vec3;
}

const VALIDADA: VistaMedicion = { modo: "validado", aVista: (p) => p };
const ENCABEZADO: Record<ModoCoord, string> = {
  local: "x/y/z locales en m",
  "sin-validar": "E/N/EL en m (sin validar), ejes proyectados",
  validado: "E/N/EL en m, ejes proyectados",
};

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
export function formatoTecnico(lista: readonly Medicion[], vista: VistaMedicion = VALIDADA): string {
  const [x, y, z] = ejesDe(vista.modo);
  const punto = (p: Vec3) => `(${x} ${f3(p[0])}, ${y} ${f3(p[1])}, ${z} ${f3(p[2])})`;
  const [dx, dy, dz] = vista.modo === "local" ? ["dx", "dy", "dz"] : ["dE", "dN", "dZ"];
  const filas = lista.map((m, i) => {
    const a = vista.aVista(m.a);
    const b = vista.aVista(m.b);
    return [
      `${rotuloMedicion(i)}: L3D=${f3(m.L3d_m)} m; Lh=${f3(m.Lh_m)} m; ${dx}=${f3(b[0] - a[0])} m; ${dy}=${f3(b[1] - a[1])} m; ${dz}=${f3(b[2] - a[2])} m; pend=${m.pend_pct === null ? "—" : `${f2(m.pend_pct)} %`}`,
      `    A=${punto(a)} m; B=${punto(b)} m`,
    ].join("\n");
  });
  return [`Mediciones (${lista.length}) · ${ENCABEZADO[vista.modo]}`, ...filas].join("\n");
}
