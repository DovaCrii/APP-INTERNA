// Paquetes FIXTURE del visor de datos, fabricados en memoria y servidos con `page.route` (sin entorno geo).
import { createHash } from "node:crypto";
import type { Page, Route } from "@playwright/test";

const PASO = 2 ** -17;
export const ORIGEN = [500_000, 6_300_000, 500] as const; // FIXTURE: coordenadas inventadas
/** Puntos aislados sobre el plano, en metros locales: se pueden elegir sin ambigüedad. */
export const A = [8.123456, 8.25, 6.5] as const;
export const B = [20.000125, 8.25, 6.5] as const;

export interface Opciones {
  /** «escalon»: escena para medir el relieve (plano z=1, grada de 1 m y rampa a 45°), toda gris. */
  escena?: "escalon";
  /** Cambios al manifiesto antes de servirlo. */
  manifiesto?: (m: Record<string, any>) => void;
  /** Respuesta propia para una ruta; devolver false deja la normal. */
  responder?: (ruta: string, route: Route) => Promise<boolean>;
}

type Punto = [number, number, number, number, number, number, number]; // x y z (m locales), r g b, intensidad

function registros(puntos: Punto[]): Buffer {
  const b = Buffer.alloc(puntos.length * 20);
  puntos.forEach(([x, y, z, r, g, az, i], k) => {
    const o = k * 20;
    [x, y, z].forEach((v, e) => b.writeInt32LE(Math.round(v / PASO), o + e * 4));
    [r, g, az].forEach((v, e) => b.writeUInt16LE(v, o + 12 + e * 2));
    b.writeUInt16LE(i, o + 18);
  });
  return b;
}

function plano(z: number, paso: number, color: [number, number, number], lado = 32): Punto[] {
  const r: Punto[] = [];
  for (let x = paso / 2; x < lado; x += paso) for (let y = paso / 2; y < lado; y += paso) r.push([x, y, z, ...color, 100 + Math.round(x)]);
  return r;
}

/** Metros locales: plano z=1 (32 × 32), sobre él una grada a z=2 en 12<x<20 y una rampa a 45° en 24<x<30. */
function escalon(): Punto[] {
  const gris: [number, number, number] = [45_000, 45_000, 45_000];
  const r = plano(1, 0.125, gris);
  for (let x = 12.0625; x < 20; x += 0.125) for (let y = 0.0625; y < 32; y += 0.125) r.push([x, y, 2, ...gris, 100]);
  for (let x = 24.0625; x < 30; x += 0.0625) for (let y = 0.0625; y < 32; y += 0.125) r.push([x, y, 1 + (x - 24), ...gris, 100]);
  return r;
}

/** Octree de dos niveles: raíz (rala) y un hijo (octante 0, denso). Plano rojo abajo y verde arriba. */
function nube(escena?: "escalon"): Record<string, Buffer> {
  const raiz: Punto[] = escena
    ? escalon()
    : [...plano(1, 0.5, [65535, 0, 0]), ...plano(2, 0.25, [0, 65535, 0]), [...A, 0, 0, 65535, 60_000], [...B, 0, 0, 65535, 60_000]];
  const hijo = escena ? [] : plano(2.001, 0.125, [0, 65535, 0], 16);
  const datos = [registros(raiz), registros(hijo)].filter((d) => d.length);
  const jerarquia = Buffer.alloc(22 * datos.length);
  let desde = 0;
  datos.forEach((d, i) => {
    const o = i * 22;
    jerarquia.writeUInt8(i ? 1 : 0, o);
    jerarquia.writeUInt8(!i && datos.length > 1 ? 1 : 0, o + 1);
    jerarquia.writeUInt32LE(d.length / 20, o + 2);
    jerarquia.writeBigInt64LE(BigInt(desde), o + 6);
    jerarquia.writeBigInt64LE(BigInt(d.length), o + 14);
    desde += d.length;
  });
  const meta = {
    version: "2.0",
    encoding: "DEFAULT",
    spacing: 0.5,
    scale: [PASO, PASO, PASO],
    offset: ORIGEN,
    boundingBox: { min: ORIGEN, max: ORIGEN.map((v) => v + 32) },
    hierarchy: { firstChunkSize: jerarquia.length },
    attributes: [
      { name: "position", size: 12, type: "int32" },
      { name: "rgb", size: 6, type: "uint16", max: [65535, 65535, 65535] },
      { name: "intensity", size: 2, type: "uint16", min: [100], max: [60_000] },
    ],
  };
  return { "metadata.json": Buffer.from(JSON.stringify(meta)), "hierarchy.bin": jerarquia, "octree.bin": Buffer.concat(datos) };
}

/** GLB Y-up en metros con un prisma por elemento. */
function glb(cajas: Array<[number, number, number, number]>): Buffer {
  const pos: number[] = [];
  const ids: number[] = [];
  const ind: number[] = [];
  cajas.forEach(([x, y, lado, alto], n) => {
    const base = pos.length / 3;
    for (const z of [0, alto]) for (const [dx, dy] of [[0, 0], [lado, 0], [lado, lado], [0, lado]]) {
      pos.push(x + dx, z, -(y + dy)); // Z-up → Y-up
      ids.push(n);
    }
    for (const c of [[0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7], [0, 1, 5], [0, 5, 4], [1, 2, 6], [1, 6, 5], [2, 3, 7], [2, 7, 6], [3, 0, 4], [3, 4, 7]])
      ind.push(...c.map((i) => base + i));
  });
  const trozos = [Buffer.from(new Float32Array(pos).buffer), Buffer.from(new Float32Array(ids).buffer), Buffer.from(new Uint32Array(ind).buffer)];
  const eje = (e: number) => pos.filter((_, i) => i % 3 === e);
  let desde = 0;
  const doc = {
    asset: { version: "2.0" },
    scene: 0,
    scenes: [{ nodes: [0] }],
    nodes: [{ mesh: 0 }],
    meshes: [{ primitives: [{ attributes: { POSITION: 0, _FEATURE_ID_0: 1 }, indices: 2, material: 0 }] }],
    materials: [{ pbrMetallicRoughness: { baseColorFactor: [0.2, 0.25, 0.3, 1], metallicFactor: 0 }, doubleSided: true }],
    accessors: [
      { bufferView: 0, componentType: 5126, count: ids.length, type: "VEC3", min: [0, 1, 2].map((e) => Math.min(...eje(e))), max: [0, 1, 2].map((e) => Math.max(...eje(e))) },
      { bufferView: 1, componentType: 5126, count: ids.length, type: "SCALAR" },
      { bufferView: 2, componentType: 5125, count: ind.length, type: "SCALAR" },
    ],
    bufferViews: trozos.map((t) => {
      const v = { buffer: 0, byteOffset: desde, byteLength: t.length };
      desde += t.length;
      return v;
    }),
    buffers: [{ byteLength: desde }],
  };
  let texto = Buffer.from(JSON.stringify(doc));
  texto = Buffer.concat([texto, Buffer.alloc((4 - (texto.length % 4)) % 4, 32)]);
  const bin = Buffer.concat(trozos);
  const cab = Buffer.alloc(12);
  cab.write("glTF");
  cab.writeUInt32LE(2, 4);
  cab.writeUInt32LE(12 + 8 + texto.length + 8 + bin.length, 8);
  const trozo = (tipo: string, d: Buffer) => {
    const h = Buffer.alloc(8);
    h.writeUInt32LE(d.length, 0);
    h.write(tipo, 4);
    return Buffer.concat([h, d]);
  };
  return Buffer.concat([cab, trozo("JSON", texto), trozo("BIN\0", bin)]);
}

export const GUIDS = ["FIXTURE000000000000001", "FIXTURE000000000000002"];
export const NOMBRE_HTML = '<img src=x onerror="window.__inyectado=1">';

function modeloIfc(): Record<string, Buffer> {
  const json = (d: unknown) => Buffer.from(JSON.stringify(d));
  const caja = [6, 2, 2, 6, 0, 0, 0, 2, 0, 0, 0, 2];
  const esquema = "jej.viewer-ifc-elements/1";
  const bloque = (n: number) => ({
    schema: esquema,
    clase: "PROPIEDADES",
    indice_adim: n,
    elementos: [{ numero: n, global_id: GUIDS[n], conjuntos: [{ nombre: "Pset_FIXTURE", propiedades: [{ nombre: "Marca", valor: `valor ${n}`, unidad: null }, { nombre: "Largo", valor: 4, unidad: null }, { nombre: "Vacio", valor: null, unidad: null }] }] }],
  });
  return {
    "tileset.json": json({
      asset: { version: "1.1" },
      geometricError: 12,
      root: { boundingVolume: { box: caja }, geometricError: 12, refine: "ADD", children: [{ boundingVolume: { box: [0, 0, 0, 6, 0, 0, 0, 2, 0, 0, 0, 2] }, geometricError: 0, transform: [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 6, 2, 2, 1], content: { uri: "teselas/0.glb" } }] },
    }),
    // relativo al centro de la tesela (6, 2, 2): dos prismas de 2 m de lado y 4 m de alto
    "teselas/0.glb": glbRelativo(),
    "elementos.json": json({
      schema: esquema,
      clase: "INDICE",
      elementos: [
        { numero: 0, global_id: GUIDS[0], clase_ifc: "IfcColumn", nombre: "Columna C-01" },
        { numero: 1, global_id: GUIDS[1], clase_ifc: "IfcBeam", nombre: NOMBRE_HTML },
      ],
    }),
    "propiedades/0.json": json(bloque(0)),
    "propiedades/1.json": json(bloque(1)),
  };
}

function glbRelativo(): Buffer {
  // prismas en (0..2) y (10..12) en X: se restan los 6, 2, 2 del centro en coordenadas del modelo
  const b = glb([[-6, -2, 2, 4], [4, -2, 2, 4]]);
  const largo = b.readUInt32LE(12);
  const binario = 20 + largo + 8;
  const n = 16;
  for (let i = 0; i < n; i++) b.writeFloatLE(b.readFloatLE(binario + i * 12 + 4) - 2, binario + i * 12 + 4); // altura (Y del GLB)
  const doc = JSON.parse(b.subarray(20, 20 + largo).toString());
  doc.accessors[0].min[1] -= 2;
  doc.accessors[0].max[1] -= 2;
  const texto = JSON.stringify(doc).padEnd(largo, " ");
  if (texto.length === largo) b.write(texto, 20);
  return b;
}

/** Manifiesto y archivos de un paquete FIXTURE, sin servirlos. */
export function armarPaquete(tipo: "NUBE" | "IFC", escena?: "escalon"): { m: Record<string, any>; archivos: Record<string, Buffer> } {
  const archivos = tipo === "NUBE" ? nube(escena) : modeloIfc();
  const m: Record<string, any> = {
    schema: "jej.viewer-package/1",
    id: "FX-PAQ-E2E",
    es_fixture: true,
    tipo,
    unidad: "m",
    origen_local_m: tipo === "NUBE" ? [...ORIGEN] : [0, 0, 0],
    caja_local_m: tipo === "NUBE" ? { min: [0, 0, 0], max: [32, 32, 8] } : { min: [0, 0, 0], max: [12, 2, 4] },
    origen: { nombre: tipo === "NUBE" ? "patio_fx.laz" : "nave_fx.ifc", formato: tipo === "NUBE" ? "LAZ" : "IFC", sha256: "0".repeat(64), trae_crs: true },
    parametros: tipo === "IFC" ? [{ nombre: "tolerancia_lineal", valor: 0.001, unidad: "m", fuente: "FIXTURE" }] : [],
    entrada: tipo === "NUBE" ? "metadata.json" : "tileset.json",
    archivos: Object.entries(archivos).map(([ruta, d]) => ({ ruta, tamano_bytes: d.length, sha256: createHash("sha256").update(d).digest("hex") })),
    que_no_demuestra: ["No demuestra exactitud absoluta ni georreferencia."],
  };
  if (tipo === "NUBE")
    m.nube = { resolucion: { paso_guardado_m: PASO, error_guardado_max_mm: 0.0038 }, atributos: ["color", "intensidad"], puntos_publicados_adim: archivos["octree.bin"].length / 20, puntos_invalidos_adim: 0 };
  else
    m.ifc = { elementos_con_geometria_adim: 4, elementos_publicados_adim: 2, bloque_adim: 1, omitidos: [{ global_id: "FIXTURE000000000000003", codigo: "GEOMETRIA_FALLIDA", detalle: "IfcSlab" }, { global_id: "FIXTURE000000000000004", codigo: "HUECO" }, { global_id: "FIXTURE000000000000005", codigo: "SIN_TRIANGULOS", detalle: "IfcGrid" }] };
  return { m, archivos };
}

export async function servirPaquete(page: Page, tipo: "NUBE" | "IFC", opciones: Opciones = {}): Promise<void> {
  const { m, archivos } = armarPaquete(tipo, opciones.escena);
  opciones.manifiesto?.(m);
  archivos["paquete.json"] = Buffer.from(JSON.stringify(m));

  await page.route("**/paquetes/fx/**", async (route) => {
    const ruta = new URL(route.request().url()).pathname.replace("/paquetes/fx/", "");
    if (await opciones.responder?.(ruta, route)) return;
    const d = archivos[ruta];
    if (!d) return route.fulfill({ status: 404, body: "no existe" });
    const rango = /^bytes=(\d+)-(\d+)$/.exec(route.request().headers()["range"] ?? "");
    if (!rango) return route.fulfill({ status: 200, body: d });
    const [desde, hasta] = [Number(rango[1]), Number(rango[2])];
    return route.fulfill({ status: 206, headers: { "Content-Range": `bytes ${desde}-${hasta}/${d.length}` }, body: d.subarray(desde, hasta + 1) });
  });
}
