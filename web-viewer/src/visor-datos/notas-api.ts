// Notas (ADR 0057): pedidos a SOFOS Viewer. El servidor decide qué se ve y qué se puede hacer con cada nota.
import type { Ancla, Terna } from "./notas-geo";
import type { NotaVisor } from "./nota.gen";

export type EstadoNota = "BORRADOR" | "ABIERTA" | "RESUELTA" | "DESCARTADA";
export type AccionNota = "editar" | "enviar" | "borrar" | "resolver" | "descartar" | "reabrir" | "compartir" | "dejar";

export interface NotaFila {
  id: string;
  codigo: string;
  estado: EstadoNota;
  compartida: boolean;
  propia: boolean;
  rev: number;
  version: number;
  fecha: string;
  texto: string;
  ancla: Ancla;
  vista: NotaVisor["vista"];
  origen_local_m: Terna;
  mismo_sistema: boolean;
  historial: Array<{ accion: string; texto: string; fecha: string }>;
  acciones: AccionNota[];
  /** Solo para su autor y para quien publica. */
  autor?: string;
}

export interface ListaNotas {
  version: number;
  crear: boolean;
  publica: boolean;
  notas: NotaFila[];
}

/** `estado` 0: no hubo respuesta (sin conexión). */
export type Respuesta<T> = { ok: true; datos: T } | { ok: false; estado: number; mensaje: string };

const SIN_RESPUESTA = "No se pudo conectar.";

async function pedir<T>(url: string, cuerpo?: unknown): Promise<Respuesta<T>> {
  // el token lo trae el formulario de «Cerrar sesión» del menú de usuario
  const token = document.querySelector<HTMLInputElement>('input[name="csrfmiddlewaretoken"]')?.value;
  try {
    const r = await fetch(url, {
      credentials: "same-origin",
      redirect: "error",
      ...(cuerpo === undefined
        ? {}
        : { method: "POST", body: JSON.stringify(cuerpo), headers: { "Content-Type": "application/json", ...(token ? { "X-CSRFToken": token } : {}) } }),
    });
    const datos = (await r.json().catch(() => null)) as (T & { error?: string }) | null;
    if (r.ok && datos) return { ok: true, datos };
    const mensaje = r.status === 401 ? "Su sesión venció." : r.status === 404 ? "La nota ya no está disponible." : (datos?.error ?? "No se pudo completar.");
    return { ok: false, estado: r.status, mensaje };
  } catch {
    return { ok: false, estado: 0, mensaje: SIN_RESPUESTA };
  }
}

export const listar = (url: string) => pedir<ListaNotas>(url);
export const crear = (url: string, pedido: { id: string; texto: string; ancla: unknown; vista: NotaVisor["vista"]; enviar: boolean }) => pedir<{ id: string }>(url, pedido);
export const actuar = (url: string, id: string, accion: AccionNota, cuerpo: { rev: number; texto?: string }) => pedir<{ id: string }>(`${url}${id}/${accion}/`, cuerpo);

/** UUID v4 sin exigir contexto seguro. */
export function nuevoId(): string {
  const b = crypto.getRandomValues(new Uint8Array(16));
  b[6] = (b[6] & 15) | 64;
  b[8] = (b[8] & 63) | 128;
  const h = [...b].map((x) => x.toString(16).padStart(2, "0")).join("");
  return `${h.slice(0, 8)}-${h.slice(8, 12)}-${h.slice(12, 16)}-${h.slice(16, 20)}-${h.slice(20)}`;
}
