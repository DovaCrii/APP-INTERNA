// E42: la lectura vigilada decide con el estado y las cabeceras antes de leer, y no lee más de lo pedido.
import { afterEach, describe, expect, it, vi } from "vitest";
import { ErrorDatos, Fuente } from "../src/visor-datos/fuente";

const BASE = "https://interno.example/datos/";
const TOTAL = 100;

interface Flujo {
  respuesta: Response;
  cancelado: () => boolean;
  entregados: () => number;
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
  return { respuesta: new Response(cuerpo, { status: estado, headers: cabeceras }), cancelado: () => cancelado, entregados: () => entregados };
}

function armar(f: Flujo) {
  vi.stubGlobal("fetch", vi.fn(async () => f.respuesta));
  const fallas: ErrorDatos[] = [];
  const fuente = new Fuente(BASE, (e) => fallas.push(e));
  fuente.declarar([{ ruta: "octree.bin", tamano_bytes: TOTAL }]);
  return { fuente, fallas };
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
