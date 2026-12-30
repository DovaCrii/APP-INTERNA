// E42: la lectura vigilada decide con el estado y las cabeceras antes de leer, y no lee más de lo pedido.
import { createHash } from "node:crypto";
import { afterEach, describe, expect, it, vi } from "vitest";
import { REINTENTO_MS } from "../src/visor-datos/config";
import { ErrorDatos, Fuente } from "../src/visor-datos/fuente";

const BASE = "https://interno.example/datos/";
const TOTAL = 100;
/** FIXTURE: la suma de los 100 bytes de valor 7 que entrega `flujo`. */
const SUMA = createHash("sha256").update(new Uint8Array(TOTAL).fill(7)).digest("hex");

interface Flujo {
  respuesta: Response;
  cancelado: () => boolean;
  entregados: () => number;
  /** La misma respuesta sin consumir, para el reintento. */
  copia: () => Flujo;
}

/** Respuesta con cuerpo en trozos de 10 bytes, que anota cuánto se le pidió y si se canceló. */
function flujo(estado: number, bytes: number, cabeceras: Record<string, string> = {}): Flujo {
  let entregados = 0;
  let cancelado = false;
  const cuerpo = new ReadableStream<Uint8Array>(
    {
      pull(c) {
        const n = Math.min(10, bytes - entregados);
        if (!n) return c.close();
        entregados += n;
        c.enqueue(new Uint8Array(n).fill(7));
      },
      cancel() {
        cancelado = true;
      },
    },
    { highWaterMark: 0 },
  );
  return { respuesta: new Response(cuerpo, { status: estado, headers: cabeceras }), cancelado: () => cancelado, entregados: () => entregados, copia: () => flujo(estado, bytes, cabeceras) };
}

function armar(f: Flujo, ...siguientes: Flujo[]) {
  // cada pedido consume una respuesta; la última se repite para el reintento sin caché
  const cola = [f, ...siguientes];
  let turno = 0;
  const pedir = vi.fn(async (_url: string, _opciones?: RequestInit) => (cola[turno] ? cola[turno++] : cola.at(-1)!.copia()).respuesta);
  vi.stubGlobal("fetch", pedir);
  const fallas: ErrorDatos[] = [];
  const fuente = new Fuente(BASE, (e) => fallas.push(e));
  fuente.declarar([{ ruta: "octree.bin", tamano_bytes: TOTAL, sha256: SUMA }]);
  return { fuente, fallas, pedir };
}

const contenido = (rango: string) => ({ "Content-Range": rango });
const FORMAS: Array<[string, HeadersInit]> = [
  ["objeto", { Range: "bytes=0-19" }],
  ["minúsculas", { range: "bytes=0-19" }],
  ["Headers", new Headers({ Range: "bytes=0-19" })],
  ["pares", [["Range", "bytes=0-19"]]],
];

afterEach(() => vi.unstubAllGlobals());

describe("lectura por rangos", () => {
  it.each(FORMAS)("acepta un 206 correcto con las cabeceras como %s", async (_, headers) => {
    const { fuente, fallas } = armar(flujo(206, 20, contenido(`bytes 0-19/${TOTAL}`)));
    const r = await fuente.pedir("octree.bin", { headers });
    expect((await r.arrayBuffer()).byteLength).toBe(20);
    expect(fallas).toEqual([]);
  });

  it.each(FORMAS)("un 200 al pedir un rango (%s) se rechaza sin leer el cuerpo", async (_, headers) => {
    const f = flujo(200, TOTAL);
    const { fuente, fallas } = armar(f);
    await expect(fuente.pedir("octree.bin", { headers })).rejects.toThrow("rango ignorado");
    expect([f.entregados(), f.cancelado()]).toEqual([0, true]);
    expect(fallas.map((e) => e.falla)).toEqual(["lectura"]);
  });

  it.each([
    ["sin Content-Range", {}, "tamaño total"],
    ["otro total", contenido("bytes 0-19/999"), "tamaño total"],
    ["otro tramo", contenido(`bytes 20-39/${TOTAL}`), "rango distinto"],
  ] as Array<[string, Record<string, string>, string]>)("un 206 %s se rechaza sin leer el cuerpo", async (_, cabeceras, motivo) => {
    const f = flujo(206, 20, cabeceras);
    const { fuente } = armar(f);
    await expect(fuente.pedir("octree.bin", { headers: { Range: "bytes=0-19" } })).rejects.toThrow(motivo);
    expect([f.entregados(), f.cancelado()]).toEqual([0, true]);
  });

  it("416: falla de lectura, sin leer el cuerpo", async () => {
    const f = flujo(416, 30, contenido(`bytes */${TOTAL}`));
    const { fuente, fallas } = armar(f);
    await expect(fuente.pedir("octree.bin", { headers: { Range: "bytes=200-299" } })).rejects.toThrow("HTTP 416");
    expect([f.entregados(), f.cancelado()]).toEqual([0, true]);
    expect(fallas.map((e) => e.falla)).toEqual(["lectura"]);
  });

  it("respuesta truncada: menos bytes que el tramo", async () => {
    const { fuente, fallas } = armar(flujo(206, 10, contenido(`bytes 0-19/${TOTAL}`)));
    await expect(fuente.pedir("octree.bin", { headers: { Range: "bytes=0-19" } })).rejects.toThrow("rango distinto");
    expect(fallas.map((e) => e.falla)).toEqual(["lectura"]);
  });

  it("corta en cuanto llegan más bytes que el tramo", async () => {
    const f = flujo(206, 10_000, contenido(`bytes 0-19/${TOTAL}`));
    const { fuente } = armar(f);
    await expect(fuente.pedir("octree.bin", { headers: { Range: "bytes=0-19" } })).rejects.toThrow("rango distinto");
    expect(f.entregados()).toBeLessThanOrEqual(30);
    expect(f.cancelado()).toBe(true);
  });
});

describe("reintento único de un rango distinto", () => {
  const RANGO = { headers: { Range: "bytes=0-19" } };
  const otro = () => flujo(206, 20, contenido(`bytes 20-39/${TOTAL}`));
  const corto = () => flujo(206, 10, contenido(`bytes 0-19/${TOTAL}`));
  const bueno = () => flujo(206, 20, contenido(`bytes 0-19/${TOTAL}`));

  it.each([["otra cabecera", otro], ["cuerpo corto", corto]])("falla una vez (%s) y se lee bien, sin aviso", async (_, malo) => {
    const aviso = vi.spyOn(console, "warn").mockImplementation(() => {});
    const { fuente, fallas, pedir } = armar(malo(), bueno());
    expect((await (await fuente.pedir("octree.bin", RANGO)).arrayBuffer()).byteLength).toBe(20);
    expect([pedir.mock.calls.length, fallas.length, fuente.reintentosRango]).toEqual([2, 0, 1]);
    expect(pedir.mock.calls.map((c) => c[1]?.cache)).toEqual([undefined, "no-store"]);
    expect(aviso.mock.calls[0][0]).toContain("pedido bytes=0-19");
    aviso.mockRestore();
  });

  it("falla dos veces: bloquea tras exactamente dos pedidos y dice qué llegó", async () => {
    const aviso = vi.spyOn(console, "warn").mockImplementation(() => {});
    const { fuente, fallas, pedir } = armar(otro());
    await expect(fuente.pedir("octree.bin", RANGO)).rejects.toThrow(`Content-Range bytes 20-39/${TOTAL}`);
    expect([pedir.mock.calls.length, fallas.map((e) => e.falla)]).toEqual([2, ["lectura"]]);
    aviso.mockRestore();
  });

  it.each([401, 404, 409])("control negativo: un %i no usa este reintento", async (estado) => {
    const { fuente, pedir } = armar(flujo(estado, 5));
    await expect(fuente.pedir("octree.bin", RANGO)).rejects.toThrow(`HTTP ${estado}`);
    expect([pedir.mock.calls.length, fuente.reintentosRango]).toEqual([1, 0]);
  });
});

describe("lectura del archivo entero", () => {
  it("corta en cuanto supera el tamaño declarado", async () => {
    const f = flujo(200, 10_000);
    const { fuente } = armar(f);
    await expect(fuente.pedir("octree.bin")).rejects.toThrow("tamaño distinto");
    expect(f.entregados()).toBeLessThanOrEqual(TOTAL + 10);
    expect(f.cancelado()).toBe(true);
  });

  it("truncado se rechaza", async () => {
    const { fuente } = armar(flujo(200, 90));
    await expect(fuente.pedir("octree.bin")).rejects.toThrow("tamaño distinto");
  });

  it("un 206 que nadie pidió se rechaza sin leer", async () => {
    const f = flujo(206, TOTAL, contenido(`bytes 0-99/${TOTAL}`));
    const { fuente } = armar(f);
    await expect(fuente.pedir("octree.bin")).rejects.toThrow("HTTP 206");
    expect([f.entregados(), f.cancelado()]).toEqual([0, true]);
  });
});

describe("reintento ante fallas de conexión", () => {
  const RAPIDO = [1, 1, 1];

  function guion(...pasos: Array<number | "red">) {
    let n = 0;
    const pedir = vi.fn(async () => {
      const paso = pasos[Math.min(n++, pasos.length - 1)];
      if (paso === "red") throw new TypeError("Failed to fetch");
      return new Response("{}", { status: paso });
    });
    vi.stubGlobal("fetch", pedir);
    const fallas: string[] = [];
    let recuperada = 0;
    const fuente = new Fuente(BASE, (e) => fallas.push(e.falla), () => recuperada++, RAPIDO);
    return { fuente, pedir, fallas, recuperada: () => recuperada };
  }

  it.each(["red", 500, 503] as const)("reintenta ante %s, avisa una vez y luego quita el aviso", async (paso) => {
    const g = guion(paso, paso, 200);
    expect((await g.fuente.pedir("paquete.json")).status).toBe(200);
    expect(g.pedir).toHaveBeenCalledTimes(3);
    expect(g.fallas).toEqual(["conexion"]);
    expect(g.recuperada()).toBe(1);
  });

  // control negativo: lo que no es de conexión no se reintenta ni «se recupera»
  it.each([401, 404, 409, 416] as const)("control negativo: un %s no se reintenta", async (estado) => {
    const g = guion(estado, 200);
    await expect(g.fuente.pedir("paquete.json")).rejects.toThrow(`HTTP ${estado}`);
    expect(g.pedir).toHaveBeenCalledTimes(1);
    expect(g.recuperada()).toBe(0);
  });

  it("control negativo: agotados los reintentos, el aviso queda aunque otro pedido responda", async () => {
    const g = guion(500, 500, 500, 500, 200);
    await expect(g.fuente.pedir("paquete.json")).rejects.toThrow("HTTP 500");
    expect(g.pedir).toHaveBeenCalledTimes(RAPIDO.length + 1);
    await g.fuente.pedir("paquete.json");
    expect(g.fallas).toEqual(["conexion"]);
    expect(g.recuperada()).toBe(0);
  });

  it("la espera crece y tiene tope", () => {
    expect(REINTENTO_MS.length).toBeGreaterThan(1);
    REINTENTO_MS.slice(1).forEach((ms, i) => expect(ms).toBeGreaterThan(REINTENTO_MS[i]));
  });

  // sesión limitada (encargo 35): el 401 puede llegar mientras hay reintentos en curso
  it("un 401 corta el reintento y ningún aviso de conexión lo tapa", async () => {
    const g = guion(503, 401, 200);
    await expect(g.fuente.pedir("paquete.json")).rejects.toThrow("HTTP 401");
    expect(g.pedir).toHaveBeenCalledTimes(2);
    expect(g.fallas).toEqual(["conexion", "sesion"]);
    expect(g.recuperada()).toBe(0);
  });

  it("un 401 de otro pedido corta al que esperaba reintentar, sin volver a pedir", async () => {
    const g = guion(503, 401, 200);
    const fuente = new Fuente(BASE, (e) => g.fallas.push(e.falla), () => {}, [60_000]);
    const espera = expect(fuente.pedir("paquete.json")).rejects.toThrow("HTTP 503");
    await vi.waitFor(() => expect(g.fallas).toEqual(["conexion"]));
    await expect(fuente.pedir("elementos.json")).rejects.toThrow("HTTP 401");
    await espera;
    expect(g.pedir).toHaveBeenCalledTimes(2);
    expect(g.fallas).toEqual(["conexion", "sesion"]);
  });

  it("cancelar el pedido corta la espera y no vuelve a pedir", async () => {
    const g = guion(500, 200);
    const corte = new AbortController();
    const lenta = new Fuente(BASE, () => {}, () => {}, [60_000]);
    const pedido = lenta.pedir("paquete.json", { signal: corte.signal });
    setTimeout(() => corte.abort(), 5);
    await expect(pedido).rejects.toThrow();
    expect(g.pedir).toHaveBeenCalledTimes(1);
  });
});

describe("suma SHA-256 del archivo entero", () => {
  const otra = (fuente: Fuente) => fuente.declarar([{ ruta: "octree.bin", tamano_bytes: TOTAL, sha256: "0".repeat(64) }]);

  it("la declarada se acepta", async () => {
    const { fuente, fallas } = armar(flujo(200, TOTAL));
    expect((await (await fuente.pedir("octree.bin")).arrayBuffer()).byteLength).toBe(TOTAL);
    expect(fallas).toEqual([]);
  });

  it("otra suma es falla de verificación, sin reintento", async () => {
    const { fuente, fallas, pedir } = armar(flujo(200, TOTAL));
    otra(fuente);
    await expect(fuente.pedir("octree.bin")).rejects.toThrow("suma SHA-256 distinta");
    expect([pedir.mock.calls.length, fallas.map((e) => e.falla)]).toEqual([1, ["verificacion"]]);
  });

  it("sin crypto.subtle falla cerrado", async () => {
    const { fuente, fallas, pedir } = armar(flujo(200, TOTAL));
    vi.stubGlobal("crypto", {});
    await expect(fuente.pedir("octree.bin")).rejects.toThrow("no hay cómo comprobar");
    expect([pedir.mock.calls.length, fallas.map((e) => e.falla)]).toEqual([1, ["verificacion"]]);
  });

  it("límite: por rangos no se comprueba la suma", async () => {
    const { fuente, fallas } = armar(flujo(206, 20, contenido(`bytes 0-19/${TOTAL}`)));
    otra(fuente);
    await fuente.pedir("octree.bin", { headers: { Range: "bytes=0-19" } });
    expect(fallas).toEqual([]);
  });
});
