// Lectura del manifiesto `viewer-package-1`. El navegador comprueba lo que usa; la validación completa es del publicador.
export interface ArchivoPaquete {
  ruta: string;
  tamano_bytes: number;
  sha256: string;
}

export interface Manifiesto {
  schema: string;
  id: string;
  es_fixture: boolean;
  tipo: "NUBE" | "IFC";
  origen_local_m: [number, number, number];
  caja_local_m: { min: [number, number, number]; max: [number, number, number] };
  origen: { nombre: string; formato: string; sha256: string; trae_crs: boolean };
  parametros: Array<{ nombre: string; valor: number | string | boolean; unidad: string; fuente: string }>;
  entrada: string;
  archivos: ArchivoPaquete[];
  nube?: {
    resolucion: { paso_guardado_m: number; error_guardado_max_mm: number };
    atributos: Array<"color" | "intensidad">;
    puntos_publicados_adim: number;
    puntos_invalidos_adim: number;
  };
  ifc?: {
    elementos_con_geometria_adim: number;
    elementos_publicados_adim: number;
    omitidos: Array<{ global_id: string; codigo: string; detalle?: string }>;
    bloque_adim: number;
  };
  que_no_demuestra: string[];
}

const RUTA = /^(?!\/)(?!.*\.\.)[A-Za-z0-9_./-]+$/;
const terna = (v: unknown) => Array.isArray(v) && v.length === 3 && v.every((x) => typeof x === "number" && Number.isFinite(x));

/** Devuelve el manifiesto o lanza con el motivo. */
export function leerManifiesto(dato: unknown): Manifiesto {
  const m = dato as Manifiesto;
  const falla = (motivo: string) => new Error(`manifiesto no válido: ${motivo}`);
  if (!m || m.schema !== "jej.viewer-package/1") throw falla("esquema");
  if (m.tipo !== "NUBE" && m.tipo !== "IFC") throw falla("tipo");
  if (!terna(m.origen_local_m) || !terna(m.caja_local_m?.min) || !terna(m.caja_local_m?.max)) throw falla("origen o caja");
  if (!Array.isArray(m.archivos) || !m.archivos.every((a) => RUTA.test(a.ruta) && a.tamano_bytes >= 1)) throw falla("archivos");
  if (!RUTA.test(m.entrada ?? "") || !m.archivos.some((a) => a.ruta === m.entrada)) throw falla("entrada");
  if (!Array.isArray(m.parametros) || !Array.isArray(m.que_no_demuestra) || !m.origen) throw falla("datos");
  if (m.tipo === "NUBE" ? !m.nube : !m.ifc) throw falla("detalle del tipo");
  return m;
}
