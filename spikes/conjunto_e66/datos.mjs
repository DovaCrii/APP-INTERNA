// Datos 100 % sintéticos (FIXTURE) del spike T-D0: octree Potree 2 e IFC en 3D Tiles, en memoria.
export const PASO = 2 ** -17;
export const ORIGEN = [500_000, 6_300_000, 500]; // coordenadas inventadas
export const LADO = 32; // m, cubo de cada nube
/** Puntos conocidos (m locales), aislados sobre la escena y en la grilla de guardado. */
export const CONOCIDOS = [[8.123456, 8.25, 6.5], [20.000125, 8.25, 6.5]].map((p) => p.map((v) => Math.round(v / PASO) * PASO));
/** IFC: dos prismas de 2 × 2 × 4 m (m locales del paquete). */
export const CAJAS_IFC = [[0, 0], [10, 0]];
const LADO_IFC = 2;
const ALTO_IFC = 4;
export const VERTICES_IFC = CAJAS_IFC.flatMap(([x, y]) =>
  [0, ALTO_IFC].flatMap((z) => [[x, y, z], [x + LADO_IFC, y, z], [x + LADO_IFC, y + LADO_IFC, z], [x, y + LADO_IFC, z]]));

// Punto: [x, y, z, gris, azul]
function escalon() {
  const r = [];
  for (let x = 0.0625; x < LADO; x += 0.125) for (let y = 0.0625; y < LADO; y += 0.125) r.push([x, y, 1, 45_000, 0]);
  for (let x = 12.0625; x < 20; x += 0.125) for (let y = 0.0625; y < LADO; y += 0.125) r.push([x, y, 2, 45_000, 0]);
  for (let x = 24.0625; x < 30; x += 0.0625) for (let y = 0.0625; y < LADO; y += 0.125) r.push([x, y, 1 + (x - 24), 45_000, 0]);
  return r;
}

function ondulada(n) {
  let s = 42;
  const azar = () => (s = (s * 48271) % 2147483647) / 2147483647;
  const r = new Array(n);
  for (let i = 0; i < n; i++) {
    const x = azar() * LADO, y = azar() * LADO;
    r[i] = [x, y, 4 + 2 * Math.sin(x / 3) * Math.cos(y / 4) + azar() * 0.02, 30_000 + Math.floor(azar() * 30_000), 0];
  }
  return r;
}

/** Octree aditivo: cada nodo toma hasta `cupo` puntos salteados y reparte el resto (octante = 4x + 2y + z). */
function octree(puntos, cupo) {
  const armar = (ps, min, lado, nivel) => {
    const salto = ps.length > cupo && nivel < 8 ? ps.length / cupo : 1;
    const propios = [], resto = [];
    let proximo = 0;
    ps.forEach((p, i) => (i >= proximo ? (propios.push(p), (proximo += salto)) : resto.push(p)));
    const hijos = [];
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

function registros(ps) {
  const b = Buffer.alloc(ps.length * 20);
  ps.forEach(([x, y, z, gris, azul], k) => {
    const o = k * 20;
    b.writeInt32LE(Math.round(x / PASO), o);
    b.writeInt32LE(Math.round(y / PASO), o + 4);
    b.writeInt32LE(Math.round(z / PASO), o + 8);
    b.writeUInt16LE(azul ? 0 : gris, o + 12);
    b.writeUInt16LE(azul ? 0 : gris, o + 14);
    b.writeUInt16LE(azul ? 65535 : gris, o + 16);
    b.writeUInt16LE(100, o + 18);
  });
  return b;
}

const nubes = new Map();
/** `clase`: «escalon» (con los puntos conocidos) o «gNNN» (superficie ondulada de NNN puntos). */
export function nube(clase) {
  if (nubes.has(clase)) return nubes.get(clase);
  const grande = clase.startsWith("g");
  const n = grande ? Number(clase.slice(1)) : 0;
  const puntos = grande ? ondulada(n) : escalon();
  const raiz = octree(puntos, grande ? 20_000 : 8_000);
  if (!grande) for (const c of CONOCIDOS) raiz.propios.push([...c, 0, 1]);
  const cola = [raiz];
  for (let i = 0; i < cola.length; i++) cola.push(...cola[i].hijos.map((h) => h.nodo));
  const datos = cola.map((n_) => registros(n_.propios));
  const jerarquia = Buffer.alloc(22 * cola.length);
  let desde = 0;
  cola.forEach((n_, i) => {
    const o = i * 22;
    jerarquia.writeUInt8(n_.hijos.length ? 0 : 1, o);
    jerarquia.writeUInt8(n_.hijos.reduce((m, h) => m | (1 << h.o), 0), o + 1);
    jerarquia.writeUInt32LE(n_.propios.length, o + 2);
    jerarquia.writeBigInt64LE(BigInt(desde), o + 6);
    jerarquia.writeBigInt64LE(BigInt(datos[i].length), o + 14);
    desde += datos[i].length;
  });
  const r = { octree: Buffer.concat(datos), jerarquia, nodos: cola.length, puntos: desde / 20 };
  nubes.set(clase, r);
  return r;
}

/** Una tesela por prisma, con vértices relativos a su centro. */
const centroIfc = (n) => [CAJAS_IFC[n][0] + LADO_IFC / 2, CAJAS_IFC[n][1] + LADO_IFC / 2, ALTO_IFC / 2];

function glb(n) {
  const pos = [], ids = [], ind = [];
  const centro = centroIfc(n);
  {
    const base = 0;
    for (const [x, y, z] of VERTICES_IFC.slice(n * 8, n * 8 + 8)) {
      pos.push(x - centro[0], z - centro[2], -(y - centro[1])); // Z-up → Y-up
      ids.push(n);
    }
    for (const c of [[0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7], [0, 1, 5], [0, 5, 4], [1, 2, 6], [1, 6, 5], [2, 3, 7], [2, 7, 6], [3, 0, 4], [3, 4, 7]])
      ind.push(...c.map((i) => base + i));
  }
  const trozos = [new Float32Array(pos), new Float32Array(ids), new Uint32Array(ind)].map((a) => Buffer.from(a.buffer));
  const eje = (e) => pos.filter((_, i) => i % 3 === e);
  let desde = 0;
  const doc = {
    asset: { version: "2.0" }, scene: 0, scenes: [{ nodes: [0] }], nodes: [{ mesh: 0 }],
    meshes: [{ primitives: [{ attributes: { POSITION: 0, _FEATURE_ID_0: 1 }, indices: 2, material: 0 }] }],
    materials: [{ pbrMetallicRoughness: { baseColorFactor: [0.6, 0.15, 0.1, 1], metallicFactor: 0 }, doubleSided: true }],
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
  const trozo = (tipo, d) => {
    const h = Buffer.alloc(8);
    h.writeUInt32LE(d.length, 0);
    h.write(tipo, 4);
    return Buffer.concat([h, d]);
  };
  const cab = Buffer.alloc(12);
  cab.write("glTF");
  cab.writeUInt32LE(2, 4);
  cab.writeUInt32LE(12 + 8 + texto.length + 8 + bin.length, 8);
  return Buffer.concat([cab, trozo("JSON", texto), trozo("BIN\0", bin)]);
}

/** Archivo del paquete `clase` con su origen desplazado `d` metros enteros. Devuelve un Buffer o null. */
export function archivo(clase, d, ruta) {
  const origen = ORIGEN.map((v, i) => v + d[i]);
  const json = (x) => Buffer.from(JSON.stringify(x));
  const ifc = clase === "ifc";
  if (ruta === "paquete.json") {
    const m = {
      schema: "jej.viewer-package/1", id: "FX-SPIKE-E66", es_fixture: true, tipo: ifc ? "IFC" : "NUBE", unidad: "m",
      origen_local_m: origen,
      caja_local_m: ifc ? { min: [0, 0, 0], max: [12, 2, 4] } : { min: [0, 0, 0], max: [LADO, LADO, 8] },
      origen: { nombre: "fx", formato: ifc ? "IFC" : "LAZ", sha256: "0".repeat(64), trae_crs: true },
      parametros: [], entrada: ifc ? "tileset.json" : "metadata.json",
      archivos: [{ ruta: ifc ? "tileset.json" : "metadata.json", tamano_bytes: 1, sha256: "" }], que_no_demuestra: ["FIXTURE"],
    };
    if (ifc) m.ifc = { elementos_con_geometria_adim: 2, elementos_publicados_adim: 2, bloque_adim: 1, omitidos: [] };
    else m.nube = { resolucion: { paso_guardado_m: PASO, error_guardado_max_mm: 0.0038 }, atributos: ["color", "intensidad"], puntos_publicados_adim: nube(clase).puntos, puntos_invalidos_adim: 0 };
    return json(m);
  }
  if (ifc) {
    const tesela = /^teselas\/([01])\.glb$/.exec(ruta);
    if (tesela) return glb(Number(tesela[1]));
    if (ruta !== "tileset.json") return null;
    const caja = [6, 1, 2, 6, 0, 0, 0, 1, 0, 0, 0, 2];
    return json({
      asset: { version: "1.1" }, geometricError: 12,
      root: {
        boundingVolume: { box: caja }, geometricError: 12, refine: "ADD",
        children: CAJAS_IFC.map((_, n) => ({
          boundingVolume: { box: [0, 0, 0, 1, 0, 0, 0, 1, 0, 0, 0, 2] }, geometricError: 0,
          transform: [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, ...centroIfc(n), 1], content: { uri: `teselas/${n}.glb` },
        })),
      },
    });
  }
  const n = nube(clase);
  if (ruta === "octree.bin") return n.octree;
  if (ruta === "hierarchy.bin") return n.jerarquia;
  if (ruta !== "metadata.json") return null;
  return json({
    version: "2.0", encoding: "DEFAULT", spacing: 0.25, scale: [PASO, PASO, PASO], offset: origen,
    boundingBox: { min: origen, max: origen.map((v) => v + LADO) }, hierarchy: { firstChunkSize: n.jerarquia.length },
    attributes: [
      { name: "position", size: 12, type: "int32" },
      { name: "rgb", size: 6, type: "uint16", max: [65535, 65535, 65535] },
      { name: "intensity", size: 2, type: "uint16", min: [100], max: [60_000] },
    ],
  });
}
