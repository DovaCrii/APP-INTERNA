import { test } from "@playwright/test";
import { abrir, aPantalla, estado, expect, tecla } from "./util";

test("F-2.5-capas A9: apagar la capa soporte quita el picking y cambia los píxeles; Rayos X baja la opacidad", async ({ page }) => {
  await abrir(page);
  await tecla(page, "2"); // frontal: el soporte bajo el tubo queda visible
  await page.evaluate(() => (window as any).__jej.enfocar("FX-L1-SP1"));
  const c = await page.evaluate(() => (window as any).__jej.centroElemento("FX-L1-SP1"));
  const s = await aPantalla(page, c);
  const clip = { x: Math.max(0, s.x - 80), y: Math.max(0, s.y - 80), width: 160, height: 160 };
  await page.mouse.click(s.x, s.y);
  expect((await estado(page)).seleccion).toEqual(["FX-L1-SP1"]);
  await page.keyboard.press("Escape");
  const antes = await page.screenshot({ clip });
  await page.locator('#capas input[data-capa="soporte"]').uncheck();
  expect(await page.evaluate(() => (window as any).__jej.capasVisibles())).not.toContain("soporte");
  await page.mouse.click(s.x, s.y);
  expect((await estado(page)).seleccion).toEqual([]);
  const despues = await page.screenshot({ clip });
  expect(antes.equals(despues)).toBe(false);
  await page.locator('#capas input[data-capa="soporte"]').check();
  await page.mouse.click(s.x, s.y);
  expect((await estado(page)).seleccion).toEqual(["FX-L1-SP1"]);
});

test("F-2.3-rayosx A9: X cambia la opacidad de todas las capas y vuelve", async ({ page }) => {
  await abrir(page);
  const op = () => page.evaluate(() => (window as any).__jej.opacidades()) as Promise<Record<string, number>>;
  expect(Object.values(await op()).every((v) => v === 1)).toBe(true);
  await tecla(page, "x");
  const xr = await op();
  expect(Object.keys(xr)).toHaveLength(5);
  expect(Object.values(xr).every((v) => v <= 0.3 + 1e-9)).toBe(true);
  expect((await estado(page)).xray).toBe(true);
  await tecla(page, "x");
  expect(Object.values(await op()).every((v) => v === 1)).toBe(true);
});

test("F-2.2-paneles: H oculta y muestra los paneles; ? abre la ayuda", async ({ page }) => {
  await abrir(page);
  await tecla(page, "h");
  await expect(page.locator("#panel-izq")).toBeHidden();
  await expect(page.locator("#panel-der")).toBeHidden();
  await tecla(page, "h");
  await expect(page.locator("#panel-izq")).toBeVisible();
  await tecla(page, "?");
  await expect(page.locator("#ayuda")).toBeVisible();
  await expect(page.locator("#ayuda")).toContainText("zoom hacia el cursor");
  await page.keyboard.press("Escape");
  await expect(page.locator("#ayuda")).toBeHidden();
});
