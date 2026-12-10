// v3 T5: al cambiar el tamaño del lienzo, el frustum de la cámara ortográfica conserva el aspecto del lienzo (en v2 quedaba con el aspecto anterior).
import { test } from "@playwright/test";
import { abrir, expect, tecla } from "./util";

interface Fr {
  ortografica: boolean;
  frustum: { left: number; right: number; top: number; bottom: number } | null;
  aspectoPersp: number;
  ancho: number;
  alto: number;
}
const frustum = (page: import("@playwright/test").Page): Promise<Fr> => page.evaluate(() => (window as any).__jej.frustum());
const error = (f: Fr) => Math.abs((f.frustum!.right - f.frustum!.left) / (f.frustum!.top - f.frustum!.bottom) - f.ancho / f.alto);

const TAMANOS = [
  { width: 1280, height: 800 },
  { width: 1024, height: 768 },
  { width: 1700, height: 700 },
  { width: 900, height: 900 },
];

test("T5: |(right−left)/(top−bottom) − w/h| < 1e-6 tras cada cambio de tamaño, en ortográfica", async ({ page }) => {
  await abrir(page);
  await tecla(page, "p");
  expect((await frustum(page)).ortografica).toBe(true);
  for (const t of TAMANOS) {
    await page.setViewportSize(t);
    await expect.poll(async () => error(await frustum(page)), { timeout: 5000 }).toBeLessThan(1e-6);
    const f = await frustum(page);
    expect(f.ancho / f.alto, `${t.width}×${t.height}`).toBeGreaterThan(0.3);
    expect(Math.abs(f.aspectoPersp - f.ancho / f.alto), "perspectiva").toBeLessThan(1e-6);
  }
});

test("T5 negativo: con la reaplicación apagada (comportamiento de v2) el mismo detector SÍ mide el desajuste", async ({ page }) => {
  await abrir(page);
  await tecla(page, "p");
  await page.evaluate(() => (window as any).__jej.reaplicarAlRedimensionar(false));
  await page.setViewportSize({ width: 1700, height: 700 });
  await page.waitForTimeout(500);
  const f = await frustum(page);
  expect(error(f)).toBeGreaterThan(0.05); // el aspecto del frustum sigue siendo el del tamaño anterior
  // y al volver a activarlo, la siguiente redimensión lo corrige
  await page.evaluate(() => (window as any).__jej.reaplicarAlRedimensionar(true));
  await page.setViewportSize({ width: 1500, height: 700 });
  await expect.poll(async () => error(await frustum(page)), { timeout: 5000 }).toBeLessThan(1e-6);
});

test("T5: el picking sigue acertando a ±1 mm tras redimensionar con la cámara ortográfica", async ({ page }) => {
  await abrir(page);
  await tecla(page, "p");
  await page.setViewportSize({ width: 1100, height: 700 });
  await page.waitForTimeout(400);
  const c = await page.evaluate(() => (window as any).__jej.centroElemento("FX-L1-S02"));
  await page.evaluate((p) => (window as any).__jej.enfocar("FX-L1-S02") && p, c);
  await page.waitForTimeout(200);
  const centro = await page.evaluate((p) => (window as any).__jej.aPantalla(p[0], p[1], p[2]), c);
  await page.mouse.click(centro.x, centro.y);
  const e = await page.evaluate(() => (window as any).__jej.estado());
  expect(e.seleccion).toContain("FX-L1-S02");
});
