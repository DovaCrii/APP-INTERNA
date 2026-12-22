// E24b-D: la coordenada no hace oscilar el alto de la barra ni del lienzo (640×400, raíz 24).
import { test, type Page } from "@playwright/test";
import { abrirEstado, aPantalla, expect } from "./util";

const VERTICE = [300000, 6000000, 100];
const alto = (page: Page, id: string) => page.locator(id).evaluate((e) => e.getBoundingClientRect().height);

async function preparar(page: Page, estado: string) {
  await page.setViewportSize({ width: 640, height: 400 });
  const m = await abrirEstado(page, estado);
  await page.evaluate(() => (document.documentElement.style.fontSize = "24px"));
  await page.waitForTimeout(400);
  return m;
}

const alVertice = async (page: Page) => {
  const s = await aPantalla(page, VERTICE);
  await page.mouse.move(s.x, s.y);
};
/** Punto del lienzo sin modelo (esquina superior izquierda). */
const alVacio = async (page: Page) => {
  const r = (await page.locator("#lienzo").boundingBox())!;
  await page.mouse.move(r.x + 4, r.y + 4);
};

for (const estado of ["VINCULADO", "EPSG_DECLARADO"]) {
  test(`${estado}: el lienzo no cambia al entrar y salir del modelo, y la selección libera el alto`, async ({ page }) => {
    const m = await preparar(page, estado);
    const inicial = await alto(page, "#barra-estado");
    const coord = page.locator("#estado-coord");
    await alVertice(page);
    await expect(coord).toContainText(" m (sin validar)");
    const h1 = await alto(page, "#lienzo");
    const estable = async () => expect(Math.abs((await alto(page, "#lienzo")) - h1)).toBeLessThanOrEqual(0.5);
    for (let i = 0; i < 3; i++) {
      await alVacio(page);
      await expect(coord).toContainText("sin dato");
      await estable();
      await alVertice(page);
      await expect(coord).toContainText(" m (sin validar)");
      await estable();
    }
    await alVacio(page);
    await expect(coord).toContainText("sin dato");
    await page.evaluate(() => (window as any).__jej.seleccionar(["FX-L1-S01"]));
    await page.waitForTimeout(300);
    await page.evaluate(() => (window as any).__jej.seleccionar([]));
    await expect.poll(async () => Math.abs((await alto(page, "#barra-estado")) - inicial)).toBeLessThanOrEqual(0.5);
    expect(m.errores).toEqual([]);
  });

  test(`${estado} negativo: sin retención el lienzo cambia al salir del modelo`, async ({ page }) => {
    await preparar(page, estado);
    await page.addStyleTag({ content: "#barra-estado { min-height: var(--h-estado) !important; }" });
    await alVertice(page);
    await expect(page.locator("#estado-coord")).toContainText(" m (sin validar)");
    const h1 = await alto(page, "#lienzo");
    await alVacio(page);
    await expect(page.locator("#estado-coord")).toContainText("sin dato");
    await expect.poll(async () => Math.abs((await alto(page, "#lienzo")) - h1)).toBeGreaterThan(10);
  });
}
