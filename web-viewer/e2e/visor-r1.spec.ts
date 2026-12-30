// E48, ficha R1: pérdida de GPU, tope de puntos, calidad adaptable y diagnóstico. Paquetes FIXTURE.
import { expect, test, type Page } from "@playwright/test";
import { A, B, servirPaquete, type Opciones } from "./util-paquete";

const PERDIDA = "Se interrumpió la vista 3D. Recuperándola…";
const SIN_RECUPERAR = "No se pudo recuperar la vista 3D.";

async function abrir(page: Page, tipo: "NUBE" | "IFC" = "NUBE", opciones: Opciones = {}, consulta = ""): Promise<void> {
  await servirPaquete(page, tipo, opciones);
  await page.goto(`/visor.html?paquete=fx${consulta}`);
}
async function listo(page: Page): Promise<void> {
  await expect(page.locator("#visor")).toHaveAttribute("data-cargando", "false");
  await expect(page.locator("#estado")).toBeHidden();
}
async function pixel(page: Page, local: readonly number[]): Promise<[number, number]> {
  return page.evaluate((p) => {
    const v = (window as any).__visorDatos;
    const c = v.m.caja_local_m;
    const w = v.nav.pos.clone().set(...p.map((x: number, i: number) => x * 1000 - ((c.min[i] + c.max[i]) / 2) * 1000));
    w.project(v.esc.camara);
    const r = v.esc.canvas.getBoundingClientRect();
    return [r.left + ((w.x + 1) / 2) * r.width, r.top + ((1 - w.y) / 2) * r.height] as [number, number];
  }, [...local]);
}
/** Pierde el contexto y espera el evento. La extensión queda guardada: con el contexto perdido no se puede pedir. */
const perder = (page: Page) =>
  page.evaluate(async () => {
    const w = window as any;
    const canvas = document.querySelector<HTMLCanvasElement>("#lienzo")!;
    w.__gl ??= canvas.getContext("webgl2")!.getExtension("WEBGL_lose_context");
    const perdido = new Promise((ok) => canvas.addEventListener("webglcontextlost", ok, { once: true }));
    w.__gl.loseContext();
    await perdido;
  });
/** `restoreContext` no se puede llamar dentro del mismo evento de pérdida. */
async function volver(page: Page): Promise<void> {
  await page.evaluate(() => {
    (window as any).__gl.restoreContext();
  });
}
const estado = (page: Page) => page.locator("#estado");
const medidas = (page: Page) => page.evaluate(() => (window as any).__visorDatos.mediciones.lista.length);
const pestanaOculta = (page: Page, oculta: boolean) =>
  page.evaluate((o) => {
    Object.defineProperty(document, "visibilityState", { configurable: true, get: () => (o ? "hidden" : "visible") });
    document.dispatchEvent(new Event("visibilitychange"));
  }, oculta);

async function unaMedidaYMedia(page: Page): Promise<void> {
  await page.getByRole("button", { name: "Planta" }).click();
  await listo(page);
  await page.getByRole("button", { name: "Medir" }).first().click();
  for (const p of [A, B, A]) await page.mouse.click(...(await pixel(page, p)));
}

test("GPU: al volver se recupera, conserva las medidas terminadas y Medir queda apagado", async ({ page }) => {
  await abrir(page);
  await listo(page);
  await unaMedidaYMedia(page);
  expect(await medidas(page)).toBe(1);
  await expect(page.getByText("Haga clic en el segundo punto")).toBeVisible();
  const medir = page.locator("#btn-medir");

  await perder(page);
  await expect(estado(page).getByRole("status")).toHaveText(PERDIDA);
  await expect(estado(page).getByRole("button")).toHaveCount(0);
  await expect(medir).toBeDisabled();
  await expect(medir).toHaveAttribute("aria-pressed", "false");
  await expect(page.getByText("Haga clic en el segundo punto")).toHaveCount(0);
  await page.locator("#lienzo").press("m");
  await expect(medir).toHaveAttribute("aria-pressed", "false");

  await volver(page);
  await expect(estado(page)).toBeHidden();
  await expect(page.getByText("Vista 3D recuperada.")).toBeVisible();
  await expect(medir).toBeEnabled();
  await expect(medir).toHaveAttribute("aria-pressed", "false");
  expect(await medidas(page)).toBe(1);
  await expect(page.getByText("Vista 3D recuperada.")).toHaveCount(0, { timeout: 6000 });
});

test("GPU: sin volver en 10 s visibles ofrece salidas; el plazo se detiene oculta y si vuelve tarde se recupera", async ({ page }) => {
  await page.clock.install();
  await abrir(page);
  await listo(page);
  await unaMedidaYMedia(page);
  await perder(page);
  await pestanaOculta(page, true);
  await page.clock.fastForward(60_000);
  await expect(estado(page).getByRole("status")).toHaveText(PERDIDA);
  await pestanaOculta(page, false);
  await page.clock.fastForward(8000);
  await expect(estado(page).getByRole("status")).toHaveText(PERDIDA);
  await page.clock.fastForward(3000);
  const alerta = estado(page).getByRole("alert");
  await expect(alerta).toContainText(SIN_RECUPERAR);
  await expect(alerta).toContainText("Al continuar se borran las medidas. Cópielas antes.");
  for (const n of ["Reintentar", "Volver", "Copiar medidas"]) await expect(alerta.getByRole("button", { name: n, exact: true })).toBeVisible();

  await volver(page);
  await expect(estado(page)).toBeHidden();
  expect(await medidas(page)).toBe(1);
});

test("GPU: perder durante la carga no lo tapa «Abriendo…» ni la llegada de datos", async ({ page }) => {
  let soltar!: () => void;
  const espera = new Promise<void>((ok) => (soltar = ok));
  await abrir(page, "NUBE", {
    responder: async (ruta) => {
      if (ruta === "octree.bin") await espera;
      return false;
    },
  });
  await expect(estado(page)).toContainText("Abriendo");
  await expect(page.locator("#btn-medir")).toBeVisible();
  await perder(page);
  soltar();
  await expect(page.locator("#visor")).toHaveAttribute("data-cargando", "false");
  await expect(estado(page).getByRole("status")).toHaveText(PERDIDA);
  await volver(page);
  await expect(estado(page)).toBeHidden();
});

test("GPU: un error que bloquea manda sobre la pérdida y sobre la recuperación", async ({ page }) => {
  let vencida = false;
  await abrir(page, "NUBE", {
    responder: async (ruta, route) => {
      if (!vencida || ruta !== "octree.bin") return false;
      await route.fulfill({ status: 401, body: "" });
      return true;
    },
  });
  await expect(page.locator("#btn-medir")).toBeVisible();
  await listo(page);
  await perder(page);
  vencida = true;
  await volver(page);
  // tras la pérdida se vuelven a pedir datos solo si hace falta: la sesión vencida se provoca pidiendo de nuevo
  await page.evaluate(() => {
    const v = (window as any).__visorDatos;
    void v.fuente.pedir(new URL("octree.bin", v.fuente.base).href, { headers: { Range: "bytes=0-19" } }).catch(() => {});
  });
  await expect(estado(page)).toContainText("Su sesión venció.");
  await perder(page);
  await expect(estado(page)).toContainText("Su sesión venció.");
  await volver(page);
  await expect(estado(page)).toContainText("Su sesión venció.");
});

const puntos = (page: Page) => page.evaluate(() => (window as any).__visorDatos.mod.puntosCargados as number);
const renders = (page: Page) => page.evaluate(() => (window as any).__visorDatos.esc.renders as number);
async function enReposo(page: Page, ms = 500): Promise<number> {
  const antes = await renders(page);
  await page.waitForTimeout(ms);
  return (await renders(page)) - antes;
}
const fijarTope = (page: Page, n: number) => page.evaluate((x) => (window as any).__visorDatos.mod.fijarTope(x), n);
const factor = (page: Page) => page.evaluate(() => (window as any).__visorDatos.mod.factorDetalle as number);
const REDUCIDO = "Detalle reducido: acérquese para medir.";
const RAIZ_FIXTURE = 20_482; // puntos del nodo raíz del paquete de prueba; el hijo suma 16.384

async function medirAB(page: Page): Promise<number[][]> {
  await page.getByRole("button", { name: "Planta" }).click();
  await listo(page);
  await page.getByRole("button", { name: "Medir" }).first().click();
  for (const p of [A, B]) await page.mouse.click(...(await pixel(page, p)));
  return page.evaluate(() => {
    const m = (window as any).__visorDatos.mediciones.lista[0];
    return [m.a, m.b];
  });
}

for (const proyeccion of ["perspectiva", "paralela"] as const)
  test(`tope (${proyeccion}): en reposo no se supera, no queda dibujando y un punto mide igual`, async ({ page }) => {
    await abrir(page);
    await listo(page);
    if (proyeccion === "paralela") {
      await page.getByRole("button", { name: "Paralela" }).click();
      await page.getByRole("button", { name: "Encuadrar" }).click();
    }
    const total = RAIZ_FIXTURE + 16_384;
    await expect.poll(() => puntos(page)).toBe(total);
    await fijarTope(page, 25_000);
    await expect.poll(() => puntos(page)).toBe(RAIZ_FIXTURE);
    await expect.poll(() => enReposo(page)).toBe(0);
    expect(await enReposo(page, 2000)).toBe(0);
    expect(await puntos(page)).toBe(RAIZ_FIXTURE);
    expect(await factor(page)).toBeGreaterThan(1);
    await page.locator("#riel").getByRole("button", { name: "Nube" }).click();
    await expect(page.getByText("Puntos a la vista: 20.482 de 36.866")).toBeVisible();
    const [a, b] = await medirAB(page);
    await expect(page.locator("#guia").getByText(REDUCIDO)).toBeVisible();
    for (const [real, leido] of [[A, a], [B, b]] as const) for (let i = 0; i < 3; i++) expect(Math.abs(leido[i] - real[i]) * 1000).toBeLessThanOrEqual(0.01);
  });

test("tope: el nodo raíz solo ya lo excede; se detiene en 64× sin dibujar en bucle", async ({ page }) => {
  await abrir(page);
  await listo(page);
  await fijarTope(page, 1000);
  await expect.poll(() => factor(page)).toBeCloseTo(64);
  await expect.poll(() => enReposo(page)).toBe(0);
  expect(await enReposo(page, 2000)).toBe(0);
  expect(await puntos(page)).toBe(RAIZ_FIXTURE);
});

test("tope: al acercarse aparece más detalle", async ({ page }) => {
  await abrir(page);
  await listo(page);
  await fijarTope(page, 40_000);
  const zoom = (f: number) => page.evaluate((x) => { const v = (window as any).__visorDatos; v.nav.zoom(x, v.nav.pos.clone().set(0, 0, 0)); }, f);
  await zoom(1000);
  await expect.poll(() => puntos(page)).toBe(RAIZ_FIXTURE);
  await zoom(0.001);
  await page.getByRole("button", { name: "Encuadrar" }).click();
  await expect.poll(() => puntos(page)).toBe(RAIZ_FIXTURE + 16_384);
});

test("tope, control negativo: bajo el tope de fábrica el factor es 1 y no hay texto", async ({ page }) => {
  await abrir(page);
  await listo(page);
  await medirAB(page);
  expect(await factor(page)).toBe(1);
  await expect(page.getByText(REDUCIDO)).toHaveCount(0);
});

const densidad = (page: Page) => page.evaluate(() => (window as any).__visorDatos.esc.renderer.getPixelRatio() as number);
const AVISO_CALIDAD = "Calidad reducida para mover mejor la vista.";
const AVISO_RELIEVE = "Relieve solo al detenerse, para mover mejor la vista.";

test.describe("calidad con pantalla densa", () => {
  test.use({ deviceScaleFactor: 2 });
  test("al bajar avisa, cambia densidad y tope; «Usar calidad completa» restaura", async ({ page }) => {
    await abrir(page);
    await listo(page);
    expect(await densidad(page)).toBe(1.5);
    await expect(page.getByText(AVISO_CALIDAD)).toHaveCount(0);
    await page.evaluate(() => (window as any).__visorDatos.calidad.bajar());
    // primera baja con relieve (ADR 0051): ni tope ni densidad, solo «relieve al detenerse»
    await expect(page.getByText(AVISO_RELIEVE)).toBeVisible();
    expect(await densidad(page)).toBe(1.5);
    expect(await page.evaluate(() => (window as any).__visorDatos.mod.topePuntos)).toBe(1_000_000);
    await page.evaluate(() => (window as any).__visorDatos.calidad.bajar());
    await expect(page.getByText(AVISO_CALIDAD)).toBeVisible();
    expect(await densidad(page)).toBe(1);
    expect(await page.evaluate(() => (window as any).__visorDatos.mod.topePuntos)).toBe(500_000);
    await page.getByRole("button", { name: "Usar calidad completa" }).click();
    await expect(page.getByText(AVISO_CALIDAD)).toHaveCount(0);
    expect(await densidad(page)).toBe(1.5);
    expect(await page.evaluate(() => (window as any).__visorDatos.mod.topePuntos)).toBe(1_000_000);
  });

  test("la segunda pérdida de GPU baja un nivel; la primera no", async ({ page }) => {
    await abrir(page);
    await listo(page);
    for (let i = 1; i <= 2; i++) {
      await perder(page);
      await expect(estado(page).getByRole("status")).toHaveText(PERDIDA);
      await volver(page);
      await expect(estado(page)).toBeHidden();
      if (i === 1) await expect(page.getByText(AVISO_RELIEVE)).toHaveCount(0);
    }
    await expect(page.getByText(AVISO_RELIEVE)).toBeVisible();
    expect(await densidad(page)).toBe(1.5);
  });
});

test("diagnóstico: sin el parámetro no aparece", async ({ page }) => {
  await abrir(page);
  await listo(page);
  await page.locator("#riel").getByRole("button", { name: "Datos" }).click();
  await expect(page.getByRole("button", { name: "Medir rendimiento" })).toHaveCount(0);
});

test("diagnóstico: entrega el texto, fija el nivel, solo pide el paquete y no identifica a nadie", async ({ page }) => {
  await abrir(page, "NUBE", {}, "&diagnostico=1");
  await listo(page);
  await page.locator("#riel").getByRole("button", { name: "Datos" }).click();
  await page.getByLabel("Tope de puntos").selectOption({ label: "0,5 millones" });
  const pedidos: string[] = [];
  page.on("request", (r) => pedidos.push(new URL(r.url()).pathname));
  await page.getByRole("button", { name: "Medir rendimiento" }).click();
  await expect.poll(() => page.evaluate(() => (window as any).__visorDatos.calidad.fija)).toBe(true);
  const salida = page.getByRole("textbox", { name: "Resultado de la prueba" });
  await expect(salida).toHaveValue(/Pérdidas de GPU: 0/, { timeout: 40_000 });
  const texto = await salida.inputValue();
  for (const linea of ["GPU: ", "Navegador: ", "Lienzo: ", "Densidad de píxeles: ", "Tope de puntos: 500.000", "Puntos a la vista: ", "Primer dato: ", "Carga completa: ", "Mediana entre cuadros: ", "p95 entre cuadros: "])
    expect(texto).toContain(linea);
  expect(texto).not.toMatch(/patio_fx|FIXTURE|FX-|500\.000,|6\.300\.000|X \d/);
  expect(pedidos.filter((r) => !r.startsWith("/paquetes/fx/"))).toEqual([]);
  expect(await page.evaluate(() => (window as any).__visorDatos.calidad.fija)).toBe(false);
  expect(await page.evaluate(() => (window as any).__visorDatos.mod.topePuntos)).toBe(1_000_000);
});

const salidaDiagnostico = (page: Page) => page.getByRole("textbox", { name: "Resultado de la prueba" });
const calidadFija = (page: Page) => page.evaluate(() => (window as any).__visorDatos.calidad.fija as boolean);

async function empezarPrueba(page: Page): Promise<void> {
  await page.locator("#riel").getByRole("button", { name: "Datos" }).click();
  await page.getByLabel("Tope de puntos").selectOption({ label: "2 millones" });
  await page.getByRole("button", { name: "Medir rendimiento" }).click();
  await expect.poll(() => calidadFija(page)).toBe(true);
}
/** La corrida anulada dice por qué, no entrega texto y deja todo como estaba. */
async function anulada(page: Page, motivo: string): Promise<void> {
  await expect(page.getByText(`Prueba anulada: ${motivo}`)).toBeVisible();
  await expect(salidaDiagnostico(page)).toHaveValue("");
  await expect(page.getByRole("button", { name: "Medir rendimiento" })).toBeEnabled();
  expect(await calidadFija(page)).toBe(false);
}
const CAMBIO_CALIDAD = "cambió el nivel de calidad durante la corrida.";

test("diagnóstico: «Usar calidad completa» durante la corrida la anula", async ({ page }) => {
  await abrir(page, "NUBE", {}, "&diagnostico=1");
  await listo(page);
  await page.evaluate(() => (window as any).__visorDatos.calidad.bajar());
  await empezarPrueba(page);
  await page.getByRole("button", { name: "Usar calidad completa" }).click();
  await anulada(page, CAMBIO_CALIDAD);
  expect(await page.evaluate(() => (window as any).__visorDatos.mod.topePuntos)).toBe(1_000_000);
});

test("diagnóstico: la segunda pérdida de GPU durante la corrida la anula", async ({ page }) => {
  await abrir(page, "NUBE", {}, "&diagnostico=1");
  await listo(page);
  await perder(page);
  await volver(page);
  await expect(estado(page)).toBeHidden();
  await empezarPrueba(page);
  await perder(page);
  await volver(page);
  await anulada(page, CAMBIO_CALIDAD);
  // la primera bajada con relieve es «reposo» (ADR 0051 punto 4): no recorta puntos todavía
  expect(await page.evaluate(() => (window as any).__visorDatos.calidad.nivel)).toBe("reposo");
  expect(await page.evaluate(() => (window as any).__visorDatos.mod.topePuntos)).toBe(1_000_000);
});

test("diagnóstico: ocultar la pestaña anula la corrida", async ({ page }) => {
  await abrir(page, "NUBE", {}, "&diagnostico=1");
  await listo(page);
  await empezarPrueba(page);
  await pestanaOculta(page, true);
  await anulada(page, "la pestaña se ocultó.");
});

test("diagnóstico: si la carga no termina en el plazo, la corrida se anula y libera la calidad", async ({ page }) => {
  await page.clock.install();
  await abrir(page, "NUBE", { responder: (ruta) => (ruta === "octree.bin" ? new Promise<boolean>(() => {}) : Promise.resolve(false)) }, "&diagnostico=1");
  await expect(page.locator("#btn-medir")).toBeVisible();
  await empezarPrueba(page);
  await page.clock.fastForward(59_000);
  expect(await calidadFija(page)).toBe(true);
  await page.clock.fastForward(2000);
  await anulada(page, "el archivo no terminó de cargar a tiempo.");
});
