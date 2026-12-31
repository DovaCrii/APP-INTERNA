// Nubes FIXTURE de varios niveles (octree Potree 2), fabricadas en memoria a partir del spike E66 T-D0 y servidas
// con `page.route`. El paquete de `util-paquete` tiene solo raíz e hijo y no muestra el reparto de detalle.
import { createHash } from "node:crypto";
import { expect, type Page, type Route } from "@playwright/test";

const PASO = 2 ** -17;
export const ORIGEN_NUBE = [500_000, 6_300_000, 500] as const; // FIXTURE: coordenadas inventadas
export const LADO = 32; // m, cubo de cada nube

type Punto = [number, number, number, number, number]; // x y z (m locales), gris, azul
/** Puntos conocidos (m locales), aislados sobre la escena y en la grilla de guardado. */
export const CONOCIDOS = [[8.123456, 8.25, 6.5], [20.000125, 8.25, 6.5]].map((p) => p.map((v) => Math.round(v / PASO) * PASO));

function escalon(): Punto[] {
  const r: Punto[] = [];
  for (let x = 0.0625; x < LADO; x += 0.125) for (let y = 0.0625; y < LADO; y += 0.125) r.push([x, y, 1, 45_000, 0]);
  for (let x = 12.0625; x < 20; x += 0.125) for (let y = 0.0625; y < LADO; y += 0.125) r.push([x, y, 2, 45_000, 0]);
  for (let x = 24.0625; x < 30; x += 0.0625) for (let y = 0.0625; y < LADO; y += 0.125) r.push([x, y, 1 + (x - 24), 45_000, 0]);
  return r;
}

function ondulada(n: number): Punto[] {
  let s = 42;
  const azar = () => (s = (s * 48271) % 2147483647) / 2147483647;
  const r: Punto[] = new Array(n);
  for (let i = 0; i < n; i++) {
    const x = azar() * LADO;
    const y = azar() * LADO;
    r[i] = [x, y, 4 + 2 * Math.sin(x / 3) * Math.cos(y / 4) + azar() * 0.02, 30_000 + Math.floor(azar() * 30_000), 0];
  }
  return r;
}

interface Nodo {
  propios: Punto[];
  hijos: Array<{ o: number; nodo: Nodo }>;
}

/** Octree aditivo: cada nodo toma hasta `cupo` puntos salteados y reparte el resto (octante = 4x + 2y + z). */
function octree(puntos: Punto[], cupo: number): Nodo {
  const armar = (ps: Punto[], min: number[], lado: number, nivel: number): Nodo => {
    const salto = ps.length > cupo && nivel < 8 ? ps.length / cupo : 1;
    const propios: Punto[] = [];
    const resto: Punto[] = [];
    let proximo = 0;
    ps.forEach((p, i) => (i >= proximo ? (propios.push(p), (proximo += salto)) : resto.push(p)));
    const hijos: Nodo["hijos"] = [];
    const medio = lado / 2;
    for (let o = 0; o < 8; o++) {
      const m = [min[0] + (o & 4 ? medio : 0), min[1] + (o & 2 ? medio : 0), min[2] + (o & 1 ? medio : 0)];
      const dentro = resto.filter((p) => ((p[0] >= min[0] + medio ? 4 : 0) | (p[1] >= min[1] + medio ? 2 : 0) | (p[2] >= min[2] + medio ? 1 : 0)) === o);
      if (dentro.length) hijos.push({ o, nodo: armar(dentro, m, medio, nivel + 1) });
    }
    return { propios, hijos };
  };
  return armar(puntos, [0, 0, 0], LADO, 0);
}

function registros(ps: Punto[]): Buffer {
  const b = Buffer.alloc(ps.length * 20);
  ps.forEach(([x, y, z, gris, azul], k) => {
    const o = k * 20;
    [x, y, z].forEach((v, e) => b.writeInt32LE(Math.round(v / PASO), o + e * 4));
    [azul ? 0 : gris, azul ? 0 : gris, azul ? 65535 : gris].forEach((v, e) => b.writeUInt16LE(v, o + 12 + e * 2));
    b.writeUInt16LE(100, o + 18);
  });
  return b;
}

interface Datos {
  octree: Buffer;
  jerarquia: Buffer;
  puntos: number;
}
const hechas = new Map<string, Datos>();

/** `clase`: «escalon» (con los puntos conocidos) o «gNNN» (superficie ondulada de NNN puntos). */
function datos(clase: string): Datos {
  const lista = hechas.get(clase);
  if (lista) return lista;
  const grande = clase.startsWith("g");
  const raiz = octree(grande ? ondulada(Number(clase.slice(1))) : escalon(), grande ? 20_000 : 8_000);
  if (!grande) for (const c of CONOCIDOS) raiz.propios.push([c[0], c[1], c[2], 0, 1]);
  const cola = [raiz];
  for (let i = 0; i < cola.length; i++) cola.push(...cola[i].hijos.map((h) => h.nodo));
  const partes = cola.map((n) => registros(n.propios));
  const jerarquia = Buffer.alloc(22 * cola.length);
  let desde = 0;
  cola.forEach((n, i) => {
    const o = i * 22;
    jerarquia.writeUInt8(n.hijos.length ? 0 : 1, o);
    jerarquia.writeUInt8(n.hijos.reduce((m, h) => m | (1 << h.o), 0), o + 1);
    jerarquia.writeUInt32LE(n.propios.length, o + 2);
    jerarquia.writeBigInt64LE(BigInt(desde), o + 6);
    jerarquia.writeBigInt64LE(BigInt(partes[i].length), o + 14);
    desde += partes[i].length;
  });
  const r = { octree: Buffer.concat(partes), jerarquia, puntos: desde / 20 };
  hechas.set(clase, r);
  return r;
}

export interface OpcionesNube {
  /** Respuesta propia para una ruta; devolver false deja la normal. */
  responder?: (ruta: string, route: Route) => Promise<boolean>;
}

/** Sirve bajo `prefijo` (terminado en «/») la nube `clase` con su origen corrido `d` metros enteros. */
export async function servirNube(page: Page, prefijo: string, clase: string, d: readonly number[] = [0, 0, 0], opciones: OpcionesNube = {}): Promise<void> {
  const n = datos(clase);
  const origen = ORIGEN_NUBE.map((v, i) => v + d[i]);
  const meta = {
    version: "2.0", encoding: "DEFAULT", spacing: 0.25, scale: [PASO, PASO, PASO], offset: origen,
    boundingBox: { min: origen, max: origen.map((v) => v + LADO) },
    hierarchy: { firstChunkSize: n.jerarquia.length },
    attributes: [
      { name: "position", size: 12, type: "int32" },
      { name: "rgb", size: 6, type: "uint16", max: [65535, 65535, 65535] },
      { name: "intensity", size: 2, type: "uint16", min: [100], max: [60_000] },
    ],
  };
  const archivos: Record<string, Buffer> = { "metadata.json": Buffer.from(JSON.stringify(meta)), "hierarchy.bin": n.jerarquia, "octree.bin": n.octree };
  const manifiesto = {
    schema: "jej.viewer-package/1", id: "FX-PAQ-NUBES", es_fixture: true, tipo: "NUBE", unidad: "m",
    origen_local_m: origen,
    caja_local_m: { min: [0, 0, 0], max: [LADO, LADO, 8] },
    origen: { nombre: `${clase}_fx.laz`, formato: "LAZ", sha256: "0".repeat(64), trae_crs: true },
    parametros: [], entrada: "metadata.json",
    archivos: Object.entries(archivos).map(([ruta, b]) => ({ ruta, tamano_bytes: b.length, sha256: createHash("sha256").update(b).digest("hex") })),
    que_no_demuestra: ["FIXTURE"],
    nube: { resolucion: { paso_guardado_m: PASO, error_guardado_max_mm: 0.0038 }, atributos: ["color", "intensidad"], puntos_publicados_adim: n.puntos, puntos_invalidos_adim: 0 },
  };
  archivos["paquete.json"] = Buffer.from(JSON.stringify(manifiesto));
  await page.route(`**${prefijo}**`, async (route) => {
    const ruta = new URL(route.request().url()).pathname.replace(prefijo, "");
    if (await opciones.responder?.(ruta, route)) return;
    const b = archivos[ruta];
    if (!b) return route.fulfill({ status: 404, body: "no existe" });
    const rango = /^bytes=(\d+)-(\d+)$/.exec(route.request().headers()["range"] ?? "");
    if (!rango) return route.fulfill({ status: 200, body: b });
    const [desde, hasta] = [Number(rango[1]), Number(rango[2])];
    return route.fulfill({ status: 206, headers: { "Content-Range": `bytes ${desde}-${hasta}/${b.length}` }, body: b.subarray(desde, hasta + 1) });
  });
}

/** Cuadros dibujados mientras pasan `n` ciclos de animación y al menos `ms` (con SwiftShader un cuadro puede tardar). */
export const dibujados = (page: Page, n: number, ms = 0) =>
  page.evaluate(
    async ([cuadros, espera]) => {
      const esc = (window as any).__visorDatos.esc;
      const [antes, t0] = [esc.renders as number, performance.now()];
      for (let i = 0; i < cuadros || performance.now() - t0 < espera; i++) await new Promise(requestAnimationFrame);
      return (esc.renders as number) - antes;
    },
    [n, ms],
  );

export async function enReposo(page: Page): Promise<void> {
  await expect(page.locator("#visor")).toHaveAttribute("data-cargando", "false", { timeout: 150_000 });
  await expect.poll(() => dibujados(page, 20), { timeout: 90_000 }).toBe(0);
}

/** Estado final válido (ficha): dentro del tope, sin detalle que recuperar, sin rechazos y sin dibujar en bucle. */
export async function estadoValido(page: Page, tope: number): Promise<void> {
  await enReposo(page);
  const e = await page.evaluate(() => {
    const m = (window as any).__visorDatos.mod;
    // con varios archivos, los rechazos de todas las capas
    const rechazadas = m.capas ? m.capas.reduce((n: number, c: any) => n + c.modelo.rechazadas, 0) : m.rechazadas;
    return { suma: m.puntosCargados as number, paso: m.detalle.paso as number, piso: m.detalle.piso as number, rechazadas: rechazadas as number };
  });
  expect(e.suma <= tope || e.paso === 12, JSON.stringify(e)).toBe(true);
  expect(e.paso === e.piso || e.suma >= 0.4 * tope, JSON.stringify(e)).toBe(true);
  expect(e.rechazadas).toBe(0);
  expect(await dibujados(page, 20, 2000)).toBe(0);
}
