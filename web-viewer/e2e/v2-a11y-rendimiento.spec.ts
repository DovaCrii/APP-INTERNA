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

const IZQ = ["Capas", "Vistas", "Árbol"];
const DER = ["Propiedades", "Medición", "Corte", "Boceto", "Leyenda"];

for (const esquema of ["light", "dark"] as const) {
  test(`T11 axe (${esquema}): 0 violaciones con cada pestaña abierta y con las funciones v2 activas`, async ({ page }) => {
    await page.emulateMedia({ colorScheme: esquema });
    await abrir(page, "linea=FX-L1&v=1&pieza=FX-L1-S05");
    // estado con contenido real en cada panel: vista guardada, medición, corte, coloreo, comparación
    await tab(page, "Vistas").click();
    await page.locator("#vista-nombre").fill("Vista de prueba");
    await page.locator("#vista-guardar").click();
    await hook(page, "enfocar", "FX-L1-S01");
    await tab(page, "Corte").click();
    await page.locator("#corte-ajustar").click(); // la caja de sección vive en la pestaña Corte (inspector, D-4)
    await tab(page, "Leyenda").click();
    await page.locator("#sel-atributo").selectOption("cota_eje_m");
    await tab(page, "Árbol").click();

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
  await tab(page, "Árbol").click();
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

const EN_PAGINA = {
  pestana: (n: string) => `[...document.querySelectorAll('[role="tab"]')].find((e) => e.textContent.trim() === "${n}").click();`,
};

// Protocolo de heap (ficha flaky 2026-12-14, docs/ux/FICHA_FLAKY_E2E_VISOR.md, D-1 (a)): calentamiento fijo y luego K bloques consecutivos
// de `veces` ciclos, cada uno con su heap antes/después (GC doble). El criterio es la MEDIANA de las K variaciones <= 5 %.
// Límite declarado: un escalón único (p. ej. de V8) que cae en un solo bloque no hace fallar la mediana; una fuga por ciclo sí aparece en todos.
const BLOQUES_MEDICION = 3; // FIXTURE: mínimo impar que vuelve robusta la mediana ante un escalón único (ficha flaky 2026-12-14)
const TOLERANCIA_HEAP = 0.05; // criterio aprobado: CONTRATO_FUNCIONAL.md (heap tras 20 ciclos ±5 %)

/** Código inyectado solo en los bloques medidos (nunca en el calentamiento); sirve para los controles negativos. */
type Inyeccion = { porCiclo?: string; alInicioBloque?: (bloque: number) => string };

const mediana = (xs: number[]): number => [...xs].sort((a, b) => a - b)[Math.floor(xs.length / 2)];
const fmt = (xs: number[]): string => xs.map((x) => `${(x * 100).toFixed(2)} %`).join(", ");

/** Mide el heap (tras GC) antes y después de cada bloque de `veces` ciclos; el ciclo corre dentro de la página (sin el estado que inyectan los clics de Playwright). */
async function variacionHeap(page: Page, ciclo: string, veces: number, calentar: number, inyeccion: Inyeccion = {}): Promise<{ bloques: { antes: number; despues: number; variacion: number }[]; mediana: number }> {
  const correr = (codigo: string, k: number) => page.evaluate(`(async () => { for (let i = 0; i < ${k}; i++) { ${codigo} } })()`);
  await correr(ciclo, calentar);
  expect(await infoRender(page)).toEqual(BASE_RENDER);
  const bloques: { antes: number; despues: number; variacion: number }[] = [];
  for (let b = 1; b <= BLOQUES_MEDICION; b++) {
    const antes = await heap(page);
    if (inyeccion.alInicioBloque) await page.evaluate(inyeccion.alInicioBloque(b));
    await correr(`${ciclo}\n${inyeccion.porCiclo ?? ""}`, veces);
    expect(await infoRender(page), `bloque ${b}`).toEqual(BASE_RENDER); // ni geometrías ni texturas acumuladas
    const despues = await heap(page);
    bloques.push({ antes, despues, variacion: (despues - antes) / antes });
  }
  return { bloques, mediana: mediana(bloques.map((x) => x.variacion)) };
}

const registrar = (nombre: string, r: Awaited<ReturnType<typeof variacionHeap>>) =>
  console.log(`D6 ${nombre} bloques=[${fmt(r.bloques.map((x) => x.variacion))}] mediana=${(r.mediana * 100).toFixed(2)} % heap=[${r.bloques.map((x) => `${x.antes}->${x.despues}`).join(", ")}]`);

const CICLO_COLOREO_CORTE = `
    ${EN_PAGINA.pestana("Leyenda")}
    for (const v of ["cota_eje_m", "tipo", ""]) { const s = document.getElementById("sel-atributo"); s.value = v; s.dispatchEvent(new Event("change", { bubbles: true })); }
    ${EN_PAGINA.pestana("Corte")}
    document.getElementById("corte-ajustar").click();
    document.getElementById("corte-reset").click();`;

test("D6: 20 ciclos de coloreo (numérico, categórico, apagar) + caja de sección dejan el render en la base y la mediana de 3 bloques de heap dentro de ±5 %", async ({ page }) => {
  await abrir(page);
  // Calentamiento: el heap crece durante las primeras ~200 conmutaciones (cachés de three y de V8) y luego se estabiliza.
  const r = await variacionHeap(page, CICLO_COLOREO_CORTE, 20, 250);
  registrar("coloreo+corte", r);
  expect(Math.abs(r.mediana)).toBeLessThanOrEqual(TOLERANCIA_HEAP);
});

test("D6: 20 conmutaciones de la comparación C1 dejan el render en la base y la mediana de 3 bloques de heap dentro de ±5 % (residuo conocido, ver informe)", async ({ page }) => {
  await abrir(page);
  const ciclo = `
    ${EN_PAGINA.pestana("Leyenda")}
    document.getElementById("btn-comparar").click();
    for (let k = 0; k < 50 && !document.getElementById("cmp-encabezado"); k++) await new Promise((r) => setTimeout(r, 20));
    document.getElementById("btn-comparar").click();`;
  const r = await variacionHeap(page, ciclo, 20, 60);
  registrar("comparación", r);
  expect(Math.abs(r.mediana)).toBeLessThanOrEqual(TOLERANCIA_HEAP);
});

const OBJETOS_FUGA_POR_CICLO = 1000; // FIXTURE: calibrado para que cada bloque de 20 ciclos crezca >= 1 MB (control negativo)
const OBJETOS_ESCALON = 9000; // FIXTURE: asignación única de ≈400 KB, mayor que el escalón observado en CI (≈260 KB, ficha flaky 2026-12-14); el porcentaje sobre el heap depende del entorno

test("D6 negativo: una fuga por ciclo (retiene objetos en cada ciclo) hace fallar la mediana de los bloques", async ({ page }) => {
  await abrir(page);
  const r = await variacionHeap(page, CICLO_COLOREO_CORTE, 20, 250, {
    porCiclo: `(window.__fugaCiclo ??= []).push(...Array.from({ length: ${OBJETOS_FUGA_POR_CICLO} }, (_, i) => ({ i, t: "fuga-" + i, v: [i, i + 1] })));`,
  });
  registrar("negativo fuga por ciclo", r);
  for (const [i, b] of r.bloques.entries()) {
    expect(b.despues - b.antes, `bloque ${i + 1}: crecimiento en bytes`).toBeGreaterThan(1_000_000);
    expect(b.variacion, `bloque ${i + 1}`).toBeGreaterThanOrEqual(0.06);
  }
  expect(r.mediana).toBeGreaterThan(TOLERANCIA_HEAP); // con la aserción real de los D6 esto sería una falla
});

test("D6 tolerancia documentada: un escalón único de ≈400 KB en un solo bloque pasa (límite declarado del protocolo de mediana)", async ({ page }) => {
  await abrir(page);
  const r = await variacionHeap(page, CICLO_COLOREO_CORTE, 20, 250, {
    alInicioBloque: (b) => (b === 2 ? `window.__escalon = Array.from({ length: ${OBJETOS_ESCALON} }, (_, i) => ({ i, v: i }));` : "0"),
  });
  registrar("escalón único en bloque 2", r);
  // Observado en 60 corridas: el escalón cae entero en el bloque 2 la mayoría de las veces, pero a veces el residuo se reparte entre los bloques 2 y 3
  // (reparto aprox. mitad y mitad) o aparece entre la medición «después» del bloque 2 y la «antes» del bloque 3 (mitad + 0). [S] V8 contabiliza parte del residuo con retraso.
  // Por eso se afirma sobre el crecimiento acumulado desde el inicio del bloque 2 hasta el final del 3 y que el bloque 1 queda limpio, no sobre el bloque 2 solo.
  const [b1, b2, b3] = r.bloques;
  expect(b1.variacion, "el bloque 1 no contiene el escalón").toBeLessThan(0.01);
  // FIXTURE: ≈260 KB medidos en el runner de CI, margen ≈40 %
  expect(b3.despues - b2.antes, "el escalón inyectado llegó al heap (≥150 KB)").toBeGreaterThan(150_000);
  expect(Math.abs(r.mediana)).toBeLessThanOrEqual(TOLERANCIA_HEAP); // la mediana lo tolera: eso es lo que se acepta y se documenta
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
  await tab(page, "Corte").click();
  await hook(page, "enfocar", "FX-L1-S01");
  await page.locator("#corte-ajustar").click({ force: true }); // sin selección el botón es aria-disabled; el clic solo deja el mensaje
  const conCorte = await infoRender(page);
  expect(conCorte.geometries).toBeLessThanOrEqual(BASE_RENDER.geometries + 1); // la caja es 1 línea de overlay (solo si hay selección)
});
