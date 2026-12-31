// De dónde salen los datos y cómo se leen. La página no acepta direcciones desde la URL en producción:
// usa `data-base` (mismo origen, terminado en «/»); `?paquete=` existe solo en desarrollo.
import { REINTENTO_MS } from "./config";

export type Falla = "lectura" | "verificacion" | "no-disponible" | "sesion" | "conexion";

export class ErrorDatos extends Error {
  constructor(
    readonly falla: Falla,
    detalle: string,
  ) {
    super(detalle);
  }
}

/** El tramo recibido no es el pedido (cabecera o largo del cuerpo): se reintenta una vez sin caché. */
class ErrorRango extends ErrorDatos {
  constructor(detalle: string) {
    super("lectura", `rango distinto del pedido: ${detalle}`);
  }
}

/** Espera `ms`; se corta si `senal` aborta. */
function esperar(ms: number, senal: AbortSignal): Promise<void> {
  return new Promise((listo, cortada) => {
    if (senal.aborted) return cortada(senal.reason);
    const cortar = () => (clearTimeout(reloj), cortada(senal.reason));
    const reloj = setTimeout(() => (senal.removeEventListener("abort", cortar), listo()), ms);
    senal.addEventListener("abort", cortar, { once: true });
  });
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

/** Bytes que debe traer el cuerpo (sin dato: paquete.json, que no declara tamaño); lanza si la respuesta no sirve. */
function comprobarCabeceras(r: Response, rango: string | null, total: number | undefined): number | undefined {
  if (!r.ok) throw new ErrorDatos(clasificar(r.status), `HTTP ${r.status}`);
  if (!rango) {
    if (r.status !== 200) throw new ErrorDatos("lectura", `respuesta no pedida (HTTP ${r.status})`);
    return total;
  }
  if (r.status !== 206) throw new ErrorDatos("lectura", `rango ignorado (HTTP ${r.status})`);
  const m = /^bytes (\d+)-(\d+)\/(\d+)$/.exec(r.headers.get("Content-Range") ?? "");
  if (!m || (total !== undefined && Number(m[3]) !== total)) throw new ErrorDatos("lectura", "tamaño total distinto");
  if (`bytes=${m[1]}-${m[2]}` !== rango) throw new ErrorRango(`pedido ${rango}, Content-Range ${m[0]}`);
  return Number(m[2]) - Number(m[1]) + 1;
}

/** El cuerpo, sin pasar de `limite`: apenas sobra un byte se cancela la descarga y se devuelve lo recibido. */
async function leerHasta(r: Response, limite: number | undefined): Promise<ArrayBuffer> {
  if (limite === undefined || !r.body) return r.arrayBuffer();
  const lector = r.body.getReader();
  const trozos: Uint8Array<ArrayBuffer>[] = [];
  let n = 0;
  while (n <= limite) {
    const { done, value } = await lector.read();
    if (done) break;
    trozos.push(value as Uint8Array<ArrayBuffer>);
    n += value.byteLength;
  }
  if (n > limite) await lector.cancel().catch(() => {});
  return new Blob(trozos).arrayBuffer();
}

/** El archivo leído entero tiene la suma del manifiesto. Sin `crypto.subtle` no se puede saber: se rechaza. */
async function comprobarSuma(cuerpo: ArrayBuffer, sha256: string): Promise<void> {
  const subtle = globalThis.crypto?.subtle;
  if (!subtle) throw new ErrorDatos("verificacion", "no hay cómo comprobar la suma SHA-256");
  const suma = Array.from(new Uint8Array(await subtle.digest("SHA-256", cuerpo)), (b) => b.toString(16).padStart(2, "0")).join("");
  if (suma !== sha256) throw new ErrorDatos("verificacion", "suma SHA-256 distinta de la declarada");
}

/**
 * Lectura vigilada: exige 206 con el total declarado cuando pide un rango, y el tamaño del manifiesto
 * y la suma SHA-256 cuando pide el archivo entero (por rangos no se comprueba la suma). Cualquier falla se avisa una vez por `alFallar`. Las de conexión (red o 5xx)
 * se reintentan con espera creciente; cuando ya no queda ninguna pendiente se avisa por `alRecuperar`.
 */
export class Fuente {
  private tamanos = new Map<string, number>();
  private sumas = new Map<string, string>();
  private detenida = new AbortController();
  private fallando = 0; // pedidos que fallaron por conexión y siguen reintentando
  private avisada = false; // hay un aviso de conexión a la vista
  private agotada = false; // algún pedido se rindió: ya no se quita el aviso
  /** Rangos releídos sin caché (lo muestra `?diagnostico=1`). */
  reintentosRango = 0;

  constructor(
    readonly base: string,
    private alFallar: (e: ErrorDatos) => void,
    private alRecuperar: () => void = () => {},
    private esperas: readonly number[] = REINTENTO_MS,
  ) {}

  declarar(archivos: ReadonlyArray<{ ruta: string; tamano_bytes: number; sha256: string }>): void {
    for (const a of archivos) {
      const url = new URL(a.ruta, this.base).href;
      this.tamanos.set(url, a.tamano_bytes);
      this.sumas.set(url, a.sha256);
    }
  }

  /** La persona pide reintentar tras agotarse las esperas: el aviso y la recuperación vuelven a contar. */
  reintentar(): void {
    this.avisada = this.agotada = false;
  }

  detener(): void {
    this.detenida.abort();
  }

  async pedir(url: string, opciones: RequestInit = {}): Promise<Response> {
    const absoluta = new URL(url, this.base).href;
    let fallando = false;
    try {
      for (let intento = 0; ; intento++) {
        try {
          const r = await this.leer(absoluta, opciones);
          if (fallando) this.fallando--;
          fallando = false;
          this.recuperar();
          return r;
        } catch (e) {
          if (opciones.signal?.aborted) throw e; // cancelado por quien lo pidió
          const error = e instanceof ErrorDatos ? e : new ErrorDatos("conexion", String(e));
          // tras una sesión vencida, lo que cae por haber detenido la lectura no tapa ese aviso
          if (this.detenida.signal.aborted && error.falla !== "sesion") throw error;
          const espera = error.falla === "conexion" ? this.esperas[intento] : undefined;
          if (error.falla === "sesion") this.detener();
          if (error.falla !== "conexion" || !this.avisada) this.alFallar(error);
          if (error.falla === "conexion") this.avisada = true;
          if (espera === undefined) {
            if (error.falla === "conexion") this.agotada = true;
            throw error;
          }
          if (!fallando) this.fallando++;
          fallando = true;
          const senales = [this.detenida.signal, ...(opciones.signal ? [opciones.signal] : [])];
          await esperar(espera, AbortSignal.any(senales)).catch(() => {
            throw opciones.signal?.aborted ? opciones.signal.reason : error;
          });
        }
      }
    } finally {
      if (fallando) this.fallando--;
    }
  }

  private recuperar(): void {
    if (!this.avisada || this.fallando || this.agotada) return;
    this.avisada = false;
    this.alRecuperar();
  }

  /** Un rango distinto del pedido se relee una sola vez, sin caché y sin avisar; si se repite, falla. */
  private async leer(url: string, opciones: RequestInit): Promise<Response> {
    try {
      return await this.leerUna(url, opciones);
    } catch (e) {
      if (!(e instanceof ErrorRango) || opciones.signal?.aborted) throw e;
      this.reintentosRango++;
      console.warn(`Datos del paquete: ${e.message}. Se relee sin caché.`); // sin nombres ni rutas
      return this.leerUna(url, { ...opciones, cache: "no-store" });
    }
  }

  private async leerUna(url: string, opciones: RequestInit): Promise<Response> {
    if (!url.startsWith(this.base)) throw new ErrorDatos("lectura", "dirección fuera del paquete");
    // quien pide puede pasar un objeto, un `Headers` o pares, con cualquier mayúscula
    const rango = new Headers(opciones.headers).get("Range");
    const senales = [this.detenida.signal, ...(opciones.signal ? [opciones.signal] : [])];
    const r = await fetch(url, { ...opciones, signal: AbortSignal.any(senales), credentials: "same-origin", redirect: "error" });
    // estado y cabeceras se comprueban antes de tocar el cuerpo: lo que no sirve se cancela sin descargarlo
    let largo: number | undefined;
    try {
      largo = comprobarCabeceras(r, rango, this.tamanos.get(url));
    } catch (e) {
      await r.body?.cancel().catch(() => {});
      throw e;
    }
    const cuerpo = await leerHasta(r, largo);
    if (largo !== undefined && cuerpo.byteLength !== largo) {
      // si sobran bytes la descarga se corta: el total recibido es «al menos» ese
      const recibido = `${cuerpo.byteLength > largo ? "al menos " : ""}${cuerpo.byteLength} bytes`;
      if (rango) throw new ErrorRango(`pedido ${rango}, cuerpo de ${recibido} y se esperaban ${largo}`);
      throw new ErrorDatos("lectura", "tamaño distinto del declarado");
    }
    const suma = this.sumas.get(url);
    if (!rango && suma !== undefined) await comprobarSuma(cuerpo, suma);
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
