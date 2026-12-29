import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { expect, test, type Page } from "@playwright/test";

const spike = <T>(page: Page, f: string): Promise<T> => page.evaluate(`window.spike.${f}()`) as Promise<T>;
interface Estado {
  nodos: number; puntos: number; dibujados: number; pendientes: number;
  primerosMs: number; ms: number; mbGeometria: number; mbHeap: number;
}

/** Espera a que no queden descargas y a que el conteo deje de cambiar. */
async function asentar(page: Page): Promise<Estado> {
  let previo = -1;
  let iguales = 0;
  await expect
    .poll(async () => {
      const e = await spike<Estado>(page, "estado");
      iguales = e.pendientes === 0 && e.puntos === previo && e.puntos > 0 ? iguales + 1 : 0;
      previo = e.puntos;
      return iguales;
    }, { timeout: 240_000, intervals: [500] })
    .toBeGreaterThanOrEqual(4);
  return spike<Estado>(page, "estado");
}

for (const [nube, n, maxMm] of [
  ["nube_2000000_b17", 2_000_000, 0.01],
  ["nube_2000000", 2_000_000, 1.8], // 1 mm: el convertidor trunca hasta un paso por eje (informativo)
] as const) {
  test(`${nube}: carga completa, conteo, punto conocido y rangos`, async ({ page }) => {
    const estados = new Set<number>();
    const externas: string[] = [];
    page.on("response", (r) => { if (r.url().endsWith("octree.bin")) estados.add(r.status()); });
    page.on("request", (r) => { if (!r.url().startsWith("http://127.0.0.1:5197") && !r.url().startsWith("data:")) externas.push(r.url()); });
    await page.goto(`/?nube=${nube}`);
    const e = await asentar(page);
    const error = await spike<number>(page, "errorConocidoMm");
    const pintados = await spike<number>(page, "pixelesPintados");
    console.log(JSON.stringify({ nube, ...e, errorConocidoMm: error, pixelesPintados: pintados }));
    expect(e.puntos).toBe(n);
    expect(error).toBeLessThanOrEqual(maxMm);
    expect(pintados).toBeGreaterThan(1000);
    expect([...estados]).toEqual([206]);
    expect(externas).toEqual([]);
    expect(await page.evaluate("window.spike.errores")).toEqual([]);
  });
}

test("E57 (dos estaciones): punto común en el octree", async ({ page }) => {
  await page.goto("/?nube=e57_b17&conocido=500040.123,6300050.456,503.789");
  const e = await asentar(page);
  const error = await spike<number>(page, "errorConocidoMm");
  console.log(JSON.stringify({ nube: "e57_b17", ...e, errorConocidoMm: error }));
  expect(e.puntos).toBe(400_000);
  expect(error).toBeLessThanOrEqual(0.01);
});

/** Simula un servidor o intermediario que ignora Range y responde 200 con el archivo completo. */
async function ignorarRango(page: Page): Promise<void> {
  const cuerpo = readFileSync(resolve(import.meta.dirname, "files/potree/e57_b17/octree.bin"));
  await page.route("**/octree.bin", (r) => r.fulfill({ status: 200, contentType: "application/octet-stream", body: cuerpo }));
}

test("control negativo: sin guarda, un 200 dibuja datos falsos sin ningún error", async ({ page }) => {
  await ignorarRango(page);
  await page.goto("/?nube=e57_b17&raiz&guarda=0");
  const e = await asentar(page);
  console.log(JSON.stringify({ sinGuarda: e.puntos, nodos: e.nodos }));
  expect(e.nodos).toBe(1);
  expect(e.puntos).toBe(400_000); // la raíz "contiene" el archivo entero
  expect(await page.evaluate("window.spike.errores")).toEqual([]);
});

test("control negativo: con guarda, un 200 es error y no se dibuja nada", async ({ page }) => {
  await ignorarRango(page);
  await page.goto("/?nube=e57_b17&raiz");
  await expect.poll(() => page.evaluate("window.spike.errores.length"), { timeout: 60_000 }).toBeGreaterThan(0);
  expect((await spike<Estado>(page, "estado")).puntos).toBe(0);
});

test("control negativo: BROTLI lo rechaza el lector", async ({ page }) => {
  await page.goto("/?nube=brotli");
  await expect.poll(() => page.evaluate("window.spike.errores.join(' ')"), { timeout: 60_000 }).toContain("BROTLI");
  expect((await spike<Estado>(page, "estado")).puntos).toBe(0);
});
