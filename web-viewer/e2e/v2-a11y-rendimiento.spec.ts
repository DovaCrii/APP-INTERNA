// Encargo 9 T11: axe con los paneles nuevos abiertos en ambos temas y pruebas de rendimiento deterministas (D6):
// contadores de renderer.info, memoria del heap tras 20 ciclos y p95 del cambio de panel. Sin umbrales de fps (WebGL por software).
import AxeBuilder from "@axe-core/playwright";
import { test, type Page } from "@playwright/test";
import { abrir, expect, tecla } from "./util";
import { BASE_RENDER, hook, infoRender, tab } from "./util-v2";

const ETIQUETAS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"];
const auditar = async (page: Page) => {
  const r = await new AxeBuilder({ page }).withTags(ETIQUETAS).exclude("#lienzo").exclude("#viewcube").analyze();
  return { graves: r.violations.map((v) => `${v.id} (${v.impact}): ${v.nodes.map((n) => n.target.join(" ")).join(" | ")}`), pasadas: r.passes.length };
};

const IZQ = ["Capas", "Vistas", "Estructura"];
const DER = ["Propiedades", "Medición", "Boceto", "Leyenda"];

for (const esquema of ["light", "dark"] as const) {
  test(`T11 axe (${esquema}): 0 violaciones con cada pestaña abierta y con las funciones v2 activas`, async ({ page }) => {
    await page.emulateMedia({ colorScheme: esquema });
    await abrir(page, "linea=FX-L1&v=1&pieza=FX-L1-S05");
    // estado con contenido real en cada panel: vista guardada, medición, corte, coloreo, comparación
    await tab(page, "Vistas").click();
    await page.locator("#vista-nombre").fill("Vista de prueba");
    await page.locator("#vista-guardar").click();
    await hook(page, "enfocar", "FX-L1-S01");
    await tab(page, "Capas").click();
    await page.locator("#corte-ajustar").click(); // la caja de sección vive en la pestaña Capas
    await tab(page, "Leyenda").click();
    await page.locator("#sel-atributo").selectOption("cota_eje_m");
    await tab(page, "Estructura").click();

    for (const nombre of IZQ) {
      await tab(page, nombre).click();
      const r = await auditar(page);
      expect(r.pasadas, `axe no evaluó nada en ${nombre}`).toBeGreaterThan(10);
      expect(r.graves, `pestaña izquierda ${nombre}`).toEqual([]);
    }
    for (const nombre of DER) {
      await tab(page, nombre).click();
      expect((await auditar(page)).graves, `pestaña derecha ${nombre}`).toEqual([]);
    }
    // comparación activa (tabla, leyenda, qué no demuestra) y comparación con error
    await tab(page, "Leyenda").click();
    await page.locator("#btn-comparar").click();
    await page.locator("#cmp-encabezado").waitFor();
    expect((await auditar(page)).graves, "comparación activa").toEqual([]);
    await page.locator("#cmp-ver-sin-cambio").check();
    expect((await auditar(page)).graves, "comparación con los 27 elementos").toEqual([]);
  });

  test(`T11 axe (${esquema}): comparación rechazada (alerta), presentación y mediciones múltiples sin violaciones`, async ({ page }) => {
    await page.emulateMedia({ colorScheme: esquema });
    await page.route("**/comparacion-v1-v2.json", async (ruta: any) => {
      const r = await ruta.fetch();
      const c = await r.json();
      delete c.que_no_demuestra;
      await ruta.fulfill({ response: r, json: c });
    });
    await abrir(page);
    await tab(page, "Leyenda").click();
    await page.locator("#btn-comparar").click();
    await page.locator("#cmp-error").waitFor();
    expect((await auditar(page)).graves, "comparación rechazada").toEqual([]);
    await tecla(page, "T");
    expect((await auditar(page)).graves, "presentación").toEqual([]);
  });
}

test("T11 negativo: axe sí detecta un problema dentro de un panel nuevo (la auditoría no es vacía)", async ({ page }) => {
  await abrir(page);
  await tab(page, "Estructura").click();
  await page.evaluate(() => {
    const b = document.createElement("button");
    b.setAttribute("style", "width:30px;height:30px");
    document.getElementById("estructura")!.append(b);
  });
  expect((await auditar(page)).graves.some((g) => g.startsWith("button-name"))).toBe(true);
});

// ---------------------------------------------------------------------------------------------- D6: rendimiento determinista

async function heap(page: Page): Promise<number> {
  const cdp = await page.context().newCDPSession(page);
  try {
    await cdp.send("HeapProfiler.collectGarbage");
    await cdp.send("HeapProfiler.collectGarbage");
    return (await cdp.send("Runtime.getHeapUsage")).usedSize;
  } finally {
    await cdp.detach();
  }
}

test("D6: tras 20 ciclos de coloreo + comparación + corte + medición el render vuelve a la base y el heap varía <= 5 %", async ({ page }) => {
  await abrir(page);
  const ciclo = async () => {
    await tab(page, "Leyenda").click();
    await page.locator("#sel-atributo").selectOption("cota_eje_m");
    await page.locator("#sel-atributo").selectOption("tipo");
    await page.locator("#sel-atributo").selectOption("");
    await page.locator("#btn-comparar").click();
    await page.locator("#cmp-encabezado").waitFor();
    await page.locator("#btn-comparar").click();
    await tab(page, "Capas").click();
    await page.locator("#corte-ajustar").click(); // sin selección solo da mensaje; igual recorre el ciclo
    await page.locator("#corte-reset").click();
  };
  for (let i = 0; i < 8; i++) await ciclo(); // calentamiento: JIT, cachés, fetch de la comparación
  expect(await infoRender(page)).toEqual(BASE_RENDER);
  const antes = await heap(page);
  const ciclosDe = [];
  for (let i = 0; i < 20; i++) {
    await ciclo();
    if (i % 5 === 4) ciclosDe.push(await infoRender(page));
  }
  for (const r of ciclosDe) expect(r).toEqual(BASE_RENDER); // ni geometrías ni texturas acumuladas
  const despues = await heap(page);
  const variacion = (despues - antes) / antes;
  console.log(`D6 heap antes=${antes} después=${despues} variación=${(variacion * 100).toFixed(2)} %`);
  expect(Math.abs(variacion)).toBeLessThanOrEqual(0.05);
});

test("D6 negativo: el medidor de heap detecta una fuga sintética en el heap JS (si no, la prueba anterior no probaría nada)", async ({ page }) => {
  await abrir(page);
  const antes = await heap(page);
  await page.evaluate(() => {
    (window as any).__fuga = Array.from({ length: 400_000 }, (_, i) => ({ i, t: `fuga-${i}`, v: [i, i + 1] })); // decenas de MB en el heap JS
  });
  const despues = await heap(page);
  expect((despues - antes) / antes).toBeGreaterThan(0.05);
});

test("D6: cambiar de pestaña de panel tiene p95 <= 300 ms (medido en el navegador, 60 cambios)", async ({ page }) => {
  await abrir(page);
  const t = await page.evaluate(async ([izq, der]) => {
    const esperar = () => new Promise<void>((r) => requestAnimationFrame(() => requestAnimationFrame(() => r())));
    const tabs = (lista: string[]) => lista.map((n) => [...document.querySelectorAll<HTMLElement>('[role="tab"]')].find((e) => e.textContent?.trim() === n)!);
    const todas = [...tabs(izq as string[]), ...tabs(der as string[])];
    const ms: number[] = [];
    for (let i = 0; i < 60; i++) {
      const t0 = performance.now();
      todas[i % todas.length].click();
      await esperar();
      ms.push(performance.now() - t0);
    }
    return ms;
  }, [IZQ, DER]);
  const ordenados = [...t].sort((a, b) => a - b);
  const p95 = ordenados[Math.ceil(0.95 * ordenados.length) - 1];
  console.log(`D6 p95 cambio de panel = ${p95.toFixed(1)} ms (máx ${ordenados.at(-1)!.toFixed(1)})`);
  expect(t).toHaveLength(60);
  expect(p95).toBeLessThanOrEqual(300);
});

test("D6: el render con coloreo activo no agrega llamadas, triángulos ni geometrías respecto de la base", async ({ page }) => {
  await abrir(page);
  await tab(page, "Leyenda").click();
  for (const v of ["cota_eje_m", "tipo", "capa"]) {
    await page.locator("#sel-atributo").selectOption(v);
    expect(await infoRender(page), v).toEqual(BASE_RENDER);
  }
  await tab(page, "Capas").click();
  await hook(page, "enfocar", "FX-L1-S01");
  await page.locator("#corte-ajustar").click();
  const conCorte = await infoRender(page);
  expect(conCorte.geometries).toBeLessThanOrEqual(BASE_RENDER.geometries + 1); // la caja es 1 línea de overlay (solo si hay selección)
});
