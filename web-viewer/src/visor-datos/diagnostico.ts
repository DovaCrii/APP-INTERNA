// Prueba de rendimiento (ficha R1, T4), solo con `?diagnostico=1`. No envía nada: entrega texto para copiar a mano.
// El texto no lleva nombre de archivo, proyecto, usuario ni coordenadas.
import type { Escena } from "../scene/escena";
import { el } from "../ui/dom";
import { formatoEsCL } from "../ui/formato";
import type { Calidad } from "./calidad";
import { DIAGNOSTICO_CARGA_MS, DIAGNOSTICO_GIRO_MS, DIAGNOSTICO_REPOSO_CUADROS, DIAGNOSTICO_TOPES } from "./config";
import type { Modelo } from "./modelo";
import type { Nube } from "./nube";
import { NOMBRE_RELIEVE } from "./panel";

/** Radianes que gira la navegación por píxel arrastrado (nav/cadnav.ts, `orbitar`). */
const RAD_POR_PX = 0.006;

export interface Diagnostico {
  esc: Escena;
  mod: Modelo;
  /** La nube, o el conjunto de nubes. */
  nube: Pick<Nube, "topePuntos" | "fijarTope" | "puntosCargados" | "relieve" | "relieveSoloQuieto"> | null;
  calidad: Calidad;
  encuadrar: () => void;
  girar: (dx: number) => void;
  hayGpu: () => boolean;
  perdidasGpu: () => number;
  /** Rangos releídos por no coincidir con lo pedido. */
  reintentos: () => number;
  /** Milisegundos desde que se abrió la página. */
  hitos: { primerDato?: number; cargaCompleta?: number };
}

/** Mediana y percentil 95 (rango más cercano). */
export function resumen(ms: number[]): { mediana: number; p95: number } | null {
  if (!ms.length) return null;
  const o = [...ms].sort((a, b) => a - b);
  const m = o.length >> 1;
  return { mediana: o.length % 2 ? o[m] : (o[m - 1] + o[m]) / 2, p95: o[Math.ceil(o.length * 0.95) - 1] };
}

/** Corrida que no sirve como medición: se informa el motivo y no se entrega texto. */
class Anulada extends Error {}

const cuadro = () => new Promise<number>((ok) => requestAnimationFrame(ok));
const n = (v: number | undefined, dec = 0) => formatoEsCL(v, dec);

export function instalarDiagnostico(sec: HTMLElement, d: Diagnostico): void {
  const tope = el("select", { id: "diag-tope" }, ...DIAGNOSTICO_TOPES.map(([v, t]) => el("option", { value: String(v) }, t)));
  tope.value = String(d.calidad.ajuste().tope);
  if (!tope.value) tope.value = String(DIAGNOSTICO_TOPES[1][0]);
  const salida = el("textarea", { readonly: true, rows: "12", class: "diag-salida mono", "aria-label": "Resultado de la prueba" });
  const estado = el("p", { role: "status" });
  const boton = el("button", { type: "button", onclick: () => void medir() }, "Medir rendimiento");
  sec.append(
    el("h2", {}, "Diagnóstico"),
    ...(d.nube ? [el("p", { class: "fila" }, el("label", { for: "diag-tope" }, "Tope de puntos"), tope)] : []),
    boton,
    estado,
    salida,
  );

  async function medir(): Promise<void> {
    boton.disabled = tope.disabled = true;
    estado.textContent = "Midiendo…";
    salida.value = "";
    d.calidad.fija = true;
    const elegido = Number(tope.value);
    const nivel = d.calidad.nivel;
    // «fija» detiene la bajada por lentitud, no la de una segunda pérdida de GPU ni «Usar calidad completa»
    const revisarCalidad = () => {
      if (d.calidad.nivel !== nivel || (d.nube && d.nube.topePuntos !== elegido)) throw new Anulada("cambió el nivel de calidad durante la corrida.");
    };
    let anular!: (motivo: Anulada) => void;
    const anulada = new Promise<never>((_, no) => (anular = no));
    anulada.catch(() => {}); // puede rechazarse cuando ya nadie la espera
    const alOcultar = () => {
      if (document.visibilityState === "hidden") anular(new Anulada("la pestaña se ocultó."));
    };
    // oculta no hay cuadros: la anulación no puede depender de que llegue el siguiente
    const siguiente = () => Promise.race([anulada, cuadro()]);
    let plazo = 0;
    document.addEventListener("visibilitychange", alOcultar);
    try {
      alOcultar();
      d.nube?.fijarTope(elegido);
      d.encuadrar();
      plazo = window.setTimeout(() => anular(new Anulada("el archivo no terminó de cargar a tiempo.")), DIAGNOSTICO_CARGA_MS);
      for (let quietos = 0; quietos < DIAGNOSTICO_REPOSO_CUADROS; quietos = d.mod.cargando ? 0 : quietos + 1) await siguiente();
      clearTimeout(plazo);
      const muestras: number[] = [];
      const inicio = await siguiente();
      for (let previo = inicio, t = inicio; t - inicio < DIAGNOSTICO_GIRO_MS; previo = t) {
        t = await siguiente();
        revisarCalidad();
        // sin GPU el intervalo no dice nada de la fluidez
        if (!d.hayGpu()) continue;
        muestras.push(t - previo);
        d.girar((((t - previo) / DIAGNOSTICO_GIRO_MS) * 2 * Math.PI) / RAD_POR_PX);
      }
      revisarCalidad();
      salida.value = informe(elegido, muestras);
      estado.textContent = "Prueba terminada.";
    } catch (e) {
      if (!(e instanceof Anulada)) throw e;
      estado.textContent = `Prueba anulada: ${e.message}`;
    } finally {
      clearTimeout(plazo);
      document.removeEventListener("visibilitychange", alOcultar);
      d.calidad.fija = false;
      d.nube?.fijarTope(d.calidad.ajuste().tope);
      boton.disabled = tope.disabled = false;
    }
  }

  function informe(elegido: number, muestras: number[]): string {
    const gl = d.esc.renderer.getContext();
    const ext = gl.getExtension("WEBGL_debug_renderer_info");
    const r = resumen(muestras);
    return [
      `GPU: ${String(gl.getParameter(ext ? ext.UNMASKED_RENDERER_WEBGL : gl.RENDERER))}`,
      `Navegador: ${navigator.userAgent}`,
      `Lienzo: ${gl.drawingBufferWidth} × ${gl.drawingBufferHeight} px`,
      `Densidad de píxeles: ${n(d.esc.renderer.getPixelRatio(), 2)}`,
      `Nivel de calidad: ${d.calidad.nivel}`,
      `Tope de puntos: ${d.nube ? n(elegido) : "no aplica"}`,
      `Puntos a la vista: ${d.nube ? n(d.nube.puntosCargados) : "no aplica"}`,
      `Relieve: ${d.nube ? `${NOMBRE_RELIEVE[d.nube.relieve]}${d.nube.relieveSoloQuieto ? " (solo al detenerse)" : ""}` : "no aplica"}`,
      `Primer dato: ${n(d.hitos.primerDato)} ms`,
      `Carga completa: ${n(d.hitos.cargaCompleta)} ms`,
      `Cuadros medidos: ${n(muestras.length)}`,
      `Mediana entre cuadros: ${n(r?.mediana, 1)} ms`,
      `p95 entre cuadros: ${n(r?.p95, 1)} ms`,
      `Pérdidas de GPU: ${n(d.perdidasGpu())}`,
      `Reintentos de lectura: ${n(d.reintentos())}`,
    ].join("\n");
  }
}
