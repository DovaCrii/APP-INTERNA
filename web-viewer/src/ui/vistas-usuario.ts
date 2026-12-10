// Vistas del usuario: cámara (E/N/EL en m) + miniatura 160×90, guardadas en localStorage por línea. Lógica pura con almacén inyectable.
// Un contenido corrupto da lista vacía + aviso (no se borra nada hasta que el usuario guarde); si la cuota se excede se informa y se
// conservan las vistas previas.
import type { Vec3 } from "../geo-core/geo";

export const MINIATURA_ANCHO = 160;
export const MINIATURA_ALTO = 90;
export const ESQUEMA_VISTAS = "jej.vistas-usuario/1";

export interface VistaUsuario {
  id: number;
  nombre: string;
  /** Posición y mira de la cámara en E/N/EL (m), sin redondear. */
  pos_m: Vec3;
  mira_m: Vec3;
  ortografica: boolean;
  /** data URL PNG de 160×90 («» si no se pudo capturar). */
  miniatura: string;
}

export interface Almacen {
  getItem(k: string): string | null;
  setItem(k: string, v: string): void;
}

export interface Lectura {
  vistas: VistaUsuario[];
  /** Aviso para mostrar al usuario (contenido dañado) o "" si todo está bien. */
  aviso: string;
}

export const claveVistas = (linea: string) => `jej.vistas.${linea}`;

const vec3 = (v: unknown): v is Vec3 => Array.isArray(v) && v.length === 3 && v.every((x) => typeof x === "number" && Number.isFinite(x));

function esVista(v: unknown): v is VistaUsuario {
  if (typeof v !== "object" || v === null) return false;
  const o = v as Record<string, unknown>;
  return (
    Number.isInteger(o.id) && typeof o.nombre === "string" && o.nombre.length > 0 && vec3(o.pos_m) && vec3(o.mira_m) &&
    typeof o.ortografica === "boolean" && typeof o.miniatura === "string" && (o.miniatura === "" || o.miniatura.startsWith("data:image/png;base64,"))
  ); // fmt: skip
}

export function leerVistas(almacen: Pick<Almacen, "getItem"> | null, linea: string): Lectura {
  let crudo: string | null = null;
  try {
    crudo = almacen?.getItem(claveVistas(linea)) ?? null;
  } catch {
    return { vistas: [], aviso: "No se pudo leer el almacenamiento del navegador: las vistas guardadas no están disponibles." };
  }
  if (crudo === null) return { vistas: [], aviso: "" };
  try {
    const j = JSON.parse(crudo);
    if (j?.schema === ESQUEMA_VISTAS && Array.isArray(j.vistas) && j.vistas.every(esVista)) return { vistas: j.vistas as VistaUsuario[], aviso: "" };
  } catch {
    /* cae al aviso */
  }
  return { vistas: [], aviso: "Las vistas guardadas están dañadas y se ignoran. Al guardar una vista nueva se reemplazan." };
}

export type ResultadoGuardar = { ok: true; vistas: VistaUsuario[] } | { ok: false; vistas: VistaUsuario[]; mensaje: string };

function escribir(almacen: Pick<Almacen, "setItem">, linea: string, vistas: VistaUsuario[]): string | null {
  try {
    almacen.setItem(claveVistas(linea), JSON.stringify({ schema: ESQUEMA_VISTAS, vistas }));
    return null;
  } catch (e) {
    const cuota = e instanceof Error && (e.name === "QuotaExceededError" || e.name === "NS_ERROR_DOM_QUOTA_REACHED");
    return cuota
      ? "No hay espacio en el navegador para guardar la vista. Las vistas anteriores se conservan; borra alguna e intenta de nuevo."
      : "No se pudo guardar la vista en el navegador. Las vistas anteriores se conservan.";
  }
}

/** Agrega una vista. Si falla el guardado (cuota u otro), devuelve las vistas previas sin cambios y el mensaje. */
export function agregarVista(almacen: Almacen | null, linea: string, previas: readonly VistaUsuario[], nueva: Omit<VistaUsuario, "id">): ResultadoGuardar {
  const nombre = nueva.nombre.trim();
  if (!nombre) return { ok: false, vistas: [...previas], mensaje: "Escribe un nombre para la vista." };
  const id = previas.reduce((m, v) => Math.max(m, v.id), 0) + 1;
  const lista = [...previas, { ...nueva, nombre, id }];
  const falla = almacen ? escribir(almacen, linea, lista) : "El almacenamiento del navegador no está disponible.";
  return falla ? { ok: false, vistas: [...previas], mensaje: falla } : { ok: true, vistas: lista };
}

export function borrarVista(almacen: Almacen | null, linea: string, previas: readonly VistaUsuario[], id: number): ResultadoGuardar {
  const lista = previas.filter((v) => v.id !== id);
  const falla = almacen ? escribir(almacen, linea, lista) : "El almacenamiento del navegador no está disponible.";
  return falla ? { ok: false, vistas: [...previas], mensaje: falla } : { ok: true, vistas: lista };
}
