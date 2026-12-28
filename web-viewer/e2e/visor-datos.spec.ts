// E42-T8: página del visor de datos con paquetes FIXTURE.
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import { A, B, GUIDS, NOMBRE_HTML, servirPaquete, type Opciones } from "./util-paquete";

async function abrir(page: Page, tipo: "NUBE" | "IFC", opciones: Opciones = {}): Promise<void> {
  await servirPaquete(page, tipo, opciones);
  await page.goto("/visor.html?paquete=fx");
}
async function listo(page: Page): Promise<void> {
  await expect(page.locator("#visor")).toHaveAttribute("data-cargando", "false");
  await expect(page.locator("#estado")).toBeHidden();
}
/** Píxel de página donde se ve un punto dado en metros locales. */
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
const enReposo = async (page: Page, ms = 500) => {
  const antes = await page.evaluate(() => (window as any).__visorDatos.esc.renders);
  await page.waitForTimeout(ms);
  return (await page.evaluate(() => (window as any).__visorDatos.esc.renders)) - antes;
};
const color = (page: Page, local: readonly number[]) =>
  pixel(page, local).then(([x, y]) =>
    page.evaluate(([px, py]) => {
      const v = (window as any).__visorDatos;
      const gl = v.esc.renderer.getContext();
      v.esc.renderAhora();
      const r = v.esc.canvas.getBoundingClientRect();
      const k = gl.drawingBufferWidth / r.width;
      const b = new Uint8Array(4);
      gl.readPixels(Math.round((px - r.left) * k), Math.round(gl.drawingBufferHeight - (py - r.top) * k), 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, b);
      return [...b.slice(0, 3)];
    }, [x, y]),
  );

async function medir(page: Page): Promise<number[][]> {
  await page.getByRole("button", { name: "Planta" }).click();
  await listo(page);
  await page.getByRole("button", { name: "Medir" }).first().click();
  for (const p of [A, B]) await page.mouse.click(...(await pixel(page, p)));
  return page.evaluate(() => {
    const m = (window as any).__visorDatos.mediciones.lista[0];
    return [m.a, m.b];
  });
}

test("nube: carga, detalle en ambas proyecciones y reposo sin dibujos", async ({ page }) => {
  const errores: string[] = [];
  page.on("pageerror", (e) => errores.push(e.message));
  await abrir(page, "NUBE");
  await listo(page);
  const puntos = () => page.evaluate(() => (window as any).__visorDatos.mod.puntosCargados);
  const total = await page.evaluate(() => (window as any).__visorDatos.m.nube.puntos_publicados_adim);
  await expect.poll(puntos).toBe(total);
  await page.getByRole("button", { name: "Perspectiva/Paralela" }).click();
  await page.getByRole("button", { name: "Encuadrar" }).click();
  await listo(page);
  await expect.poll(puntos).toBe(total); // en paralela también baja el nivel hijo
  // `data-cargando` puede leerse antes del cuadro que aplica el cambio de vista: primero se espera el reposo
  await expect.poll(() => enReposo(page)).toBe(0);
  expect(await enReposo(page, 2000)).toBe(0); // y se mantiene: no hay un bucle de dibujo
  expect(errores).toEqual([]);
});

test("nube: el plano de arriba tapa al de abajo (profundidad) en las dos proyecciones", async ({ page }) => {
  await abrir(page, "NUBE");
  await listo(page);
  await page.getByRole("button", { name: "Planta" }).click();
  for (let i = 0; i < 2; i++) {
    await listo(page);
    const [r, g] = await color(page, [24, 24, 2]);
    expect(g).toBeGreaterThan(200);
    expect(r).toBeLessThan(60);
    await page.getByRole("button", { name: "Perspectiva/Paralela" }).click();
  }
});

test("nube: medir elige puntos reales a 0,01 mm o menos", async ({ page }) => {
  await abrir(page, "NUBE");
  await listo(page);
  const [a, b] = await medir(page);
  for (const [real, leido] of [[A, a], [B, b]] as const)
    for (let i = 0; i < 3; i++) expect(Math.abs(leido[i] - real[i]) * 1000).toBeLessThanOrEqual(0.01);
  await expect(page.locator(".rotulo")).toContainText("M1 11,877 m");
});

test("control negativo: con el origen corrido 2 mm la medición ya no coincide", async ({ page }) => {
  await abrir(page, "NUBE", { manifiesto: (m) => (m.origen_local_m[0] += 0.002) });
  await listo(page);
  const [a] = await medir(page);
  expect(Math.abs(a[0] - A[0]) * 1000).toBeGreaterThan(0.01);
});

test("nube: la caja de corte no deja elegir lo cortado", async ({ page }) => {
  await abrir(page, "NUBE");
  await listo(page);
  await page.getByRole("button", { name: "Planta" }).click();
  await page.getByRole("button", { name: "Cortar" }).click();
  await page.getByLabel("Z máximo").fill("5,000");
  await page.getByRole("button", { name: "Aplicar" }).click();
  await listo(page);
  const [x, y] = await pixel(page, A);
  await page.mouse.click(x, y);
  await expect(page.locator("#coordenadas")).toContainText("Z 2,00");
  await page.getByLabel("Z mínimo").fill("9,000");
  await page.getByRole("button", { name: "Aplicar" }).click();
  await expect(page.getByRole("alert")).toContainText("mínimo");
});

for (const [nombre, responder, texto] of [
  ["200 en vez de 206", async (ruta: string, route: any) => ruta === "octree.bin" && (await route.fulfill({ status: 200, body: Buffer.alloc(10) }), true), "No se pudo leer la nube correctamente"],
  ["otro tamaño total", async (ruta: string, route: any) => ruta === "octree.bin" && (await route.fulfill({ status: 206, headers: { "Content-Range": "bytes 0-9/999" }, body: Buffer.alloc(10) }), true), "No se pudo leer la nube correctamente"],
  ["sesión vencida", async (ruta: string, route: any) => ruta === "octree.bin" && (await route.fulfill({ status: 401 }), true), "Su sesión venció."],
  ["sin acceso", async (ruta: string, route: any) => ruta === "paquete.json" && (await route.fulfill({ status: 404 }), true), "Este archivo no está disponible."],
  ["falla de verificación", async (ruta: string, route: any) => ruta === "paquete.json" && (await route.fulfill({ status: 409 }), true), "no pasó la verificación"],
] as const) {
  test(`estado: ${nombre}`, async ({ page }) => {
    await abrir(page, "NUBE", { responder });
    await expect(page.getByRole("alert")).toContainText(texto);
  });
}

test("estado: escala de metadata.json distinta de 2^-17", async ({ page }) => {
  await abrir(page, "NUBE", { manifiesto: (m) => (m.nube.resolucion.paso_guardado_m = 0.001) });
  await expect(page.getByRole("alert")).toContainText("No se pudo leer");
});

test("data-base de otro origen o carpeta con «..»: no se descarga nada", async ({ page }) => {
  const pedidos: string[] = [];
  page.on("request", (r) => r.url().includes("paquete.json") && pedidos.push(r.url()));
  await page.goto("/visor.html?paquete=../x");
  await expect(page.getByRole("alert")).toContainText("no está disponible");
  expect(pedidos).toEqual([]);
});

test("IFC: clic y buscador llevan al mismo elemento, con propiedades por bloque", async ({ page }) => {
  const bloques: string[] = [];
  page.on("request", (r) => r.url().includes("/propiedades/") && bloques.push(r.url().split("/").pop()!));
  await abrir(page, "IFC");
  await listo(page);
  await page.getByRole("button", { name: "Planta" }).click();
  await listo(page);
  await page.mouse.click(...(await pixel(page, [1, 1, 4])));
  await expect(page.locator("#sec-0")).toContainText(GUIDS[0]);
  await expect(page.locator("#sec-0")).toContainText("valor 0");
  await expect(page.locator("#sec-0")).toContainText("4 (unidad no declarada)");
  await expect(page.locator("#sec-0")).toContainText("sin dato");
  // el resalte cubre toda la cara, sin manchas del color original (profundidad)
  const tonos = new Set<string>();
  for (const dx of [0.3, 0.7, 1.1, 1.5, 1.7]) for (const dy of [0.3, 0.9, 1.5]) tonos.add((await color(page, [dx, dy, 4])).join(","));
  expect([...tonos]).toHaveLength(1);
  expect(Number([...tonos][0].split(",")[0])).toBeGreaterThan(200);
  await page.getByLabel("Buscar elemento").fill("ifcbeam");
  await page.getByLabel("Buscar elemento").press("Enter");
  await expect(page.locator("#sec-0")).toContainText(GUIDS[1]);
  await expect(page.locator("#sec-0 h2")).toHaveText(NOMBRE_HTML);
  expect(await page.evaluate(() => (window as any).__inyectado)).toBeUndefined();
  await page.getByLabel("Buscar elemento").fill(GUIDS[0]);
  await page.getByRole("button", { name: /Columna C-01/ }).click();
  await expect(page.locator("#sec-0")).toContainText("valor 0");
  expect(bloques).toEqual(["0.json", "1.json"]);
  await page.getByRole("button", { name: "1 elementos no se pudieron mostrar" }).click();
  await expect(page.locator("#sec-3")).toContainText("IfcSlab");
  await expect(page.locator("#sec-3")).toContainText("Desviación pedida: hasta 1 mm.");
});

for (const tipo of ["NUBE", "IFC"] as const) {
  test(`accesibilidad y disposición a 1280 px (${tipo})`, async ({ page }) => {
    await abrir(page, tipo);
    await listo(page);
    for (const nombre of [tipo === "IFC" ? "Elemento" : "Vista", "Medir", "Corte", "Información"]) {
      await page.getByRole("tab", { name: nombre }).click();
      expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
    }
    const escena = await page.locator("main").boundingBox();
    expect((escena!.width * escena!.height) / (1280 * 800)).toBeGreaterThanOrEqual(0.62);
  });
}

test("360 px: escena amplia, barra inferior, hoja hasta la mitad y axe limpio", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 720 });
  await abrir(page, "NUBE");
  await listo(page);
  expect((await page.locator("main").boundingBox())!.height / 720).toBeGreaterThanOrEqual(0.62);
  await expect(page.getByRole("button", { name: "Planta" })).toBeHidden();
  await page.getByRole("button", { name: "Georreferencia: pendiente" }).click();
  expect((await page.locator("#panel").boundingBox())!.height).toBeLessThanOrEqual(360);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(360);
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
});

test("zoom 200 % (640 × 400 px de CSS): sin desplazamiento lateral, escena visible y axe limpio", async ({ page }) => {
  await page.setViewportSize({ width: 640, height: 400 });
  await abrir(page, "NUBE");
  await listo(page);
  expect(await page.evaluate(() => [document.documentElement.scrollWidth, document.documentElement.scrollHeight])).toEqual([640, 400]);
  expect((await page.locator("main").boundingBox())!.height).toBeGreaterThanOrEqual(200);
  await page.getByRole("button", { name: "Panel" }).click();
  await expect(page.getByRole("tab", { name: "Información" })).toBeVisible();
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
});

test("teclado: medir, cancelar, pestañas y proyección con el foco en la escena", async ({ page }) => {
  await abrir(page, "NUBE");
  await listo(page);
  await page.locator("#lienzo").focus();
  await page.keyboard.press("m");
  await expect(page.locator("#btn-medir")).toHaveAttribute("aria-pressed", "true");
  await page.keyboard.press("p");
  expect(await page.evaluate(() => (window as any).__visorDatos.nav.esOrtografica)).toBe(true);
  await page.getByRole("tab", { name: "Medir" }).focus();
  await page.keyboard.press("ArrowRight");
  await expect(page.getByRole("tab", { name: "Corte" })).toHaveAttribute("aria-selected", "true");
});
