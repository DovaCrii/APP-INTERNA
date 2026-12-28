// De dónde salen los datos y cómo se leen. La página no acepta direcciones desde la URL en producción:
// usa `data-base` (mismo origen, terminado en «/»); `?paquete=` existe solo en desarrollo.
export type Falla = "lectura" | "verificacion" | "no-disponible" | "sesion" | "conexion";

export class ErrorDatos extends Error {
  constructor(
    readonly falla: Falla,
    detalle: string,
  ) {
    super(detalle);
  }
}

const CARPETA_DEV = /^[A-Za-z0-9_-]+$/;

/** URL base absoluta del paquete, o null si no hay una admisible (no se descarga nada). */
export function resolverBase(dataBase: string | undefined, busqueda: string, pagina: string, desarrollo: boolean): string | null {
  // `import.meta.env.DEV` escrito aquí para que el empaquetado elimine esta vía
  if (import.meta.env.DEV && desarrollo && !dataBase) {
    const carpeta = new URLSearchParams(busqueda).get("paquete");
    if (carpeta !== null) return CARPETA_DEV.test(carpeta) ? new URL(`/paquetes/${carpeta}/`, pagina).href : null;
  }
  if (!dataBase || !dataBase.endsWith("/") || /[?#]/.test(dataBase)) return null;
  const url = new URL(dataBase, pagina);
  return url.origin === new URL(pagina).origin ? url.href : null;
}

export function clasificar(estado: number): Falla {
  if (estado === 401) return "sesion";
  if (estado === 404) return "no-disponible";
  if (estado === 409) return "verificacion";
  return estado >= 500 ? "conexion" : "lectura";
}

/**
 * Lectura vigilada: exige 206 con el total declarado cuando pide un rango, y el tamaño del manifiesto
 * cuando pide el archivo entero. Cualquier falla se avisa una vez por `alFallar`.
 */
export class Fuente {
  private tamanos = new Map<string, number>();
  private detenida = new AbortController();

  constructor(
    readonly base: string,
    private alFallar: (e: ErrorDatos) => void,
  ) {}

  declarar(archivos: ReadonlyArray<{ ruta: string; tamano_bytes: number }>): void {
    for (const a of archivos) this.tamanos.set(new URL(a.ruta, this.base).href, a.tamano_bytes);
  }

  detener(): void {
    this.detenida.abort();
  }

  async pedir(url: string, opciones: RequestInit = {}): Promise<Response> {
    const absoluta = new URL(url, this.base).href;
    try {
      return await this.leer(absoluta, opciones);
    } catch (e) {
      if (opciones.signal?.aborted) throw e; // cancelado por quien lo pidió
      const error = e instanceof ErrorDatos ? e : new ErrorDatos("conexion", String(e));
      if (error.falla === "sesion") this.detener();
      this.alFallar(error);
      throw error;
    }
  }

  private async leer(url: string, opciones: RequestInit): Promise<Response> {
    if (!url.startsWith(this.base)) throw new ErrorDatos("lectura", "dirección fuera del paquete");
    const rango = (opciones.headers as Record<string, string> | undefined)?.Range;
    const senales = [this.detenida.signal, ...(opciones.signal ? [opciones.signal] : [])];
    const r = await fetch(url, { ...opciones, signal: AbortSignal.any(senales), credentials: "same-origin", redirect: "error" });
    if (!r.ok) throw new ErrorDatos(clasificar(r.status), `HTTP ${r.status}`);
    const esperado = this.tamanos.get(url);
    const cuerpo = await r.arrayBuffer();
    if (rango) {
      if (r.status !== 206) throw new ErrorDatos("lectura", `rango ignorado (HTTP ${r.status})`);
      const m = /^bytes (\d+)-(\d+)\/(\d+)$/.exec(r.headers.get("Content-Range") ?? "");
      if (!m || (esperado !== undefined && Number(m[3]) !== esperado)) throw new ErrorDatos("lectura", "tamaño total distinto");
      if (`bytes=${m[1]}-${m[2]}` !== rango || cuerpo.byteLength !== Number(m[2]) - Number(m[1]) + 1)
        throw new ErrorDatos("lectura", "rango distinto del pedido");
    } else if (esperado !== undefined && cuerpo.byteLength !== esperado) {
      throw new ErrorDatos("lectura", "tamaño distinto del declarado");
    }
    return new Response(cuerpo, { status: r.status, headers: r.headers });
  }

  async json(ruta: string): Promise<unknown> {
    const r = await this.pedir(ruta);
    try {
      return await r.json();
    } catch {
      const e = new ErrorDatos("lectura", `${ruta}: no es JSON`);
      this.alFallar(e);
      throw e;
    }
  }
}
