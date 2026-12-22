import { parsearEsCL } from "../src/ui/formato";
import { test } from "@playwright/test";
import { abrir, aPantalla, expect } from "./util";

test("F-3.2-estado A6: EPSG y datum 'sin dato' y advertencia de georreferencia NO validada", async ({ page }) => {
  await abrir(page);
  await expect(page.locator("#estado-epsg")).toHaveText("EPSG: sin dato");
  await expect(page.locator("#estado-datum")).toHaveText("Datum vertical: sin dato");
  await expect(page.locator("#estado-georef")).toContainText("Sin declarar");
  await expect(page.locator("#estado-georef-lugar")).toHaveAttribute("role", "status");
  await expect(page.locator("#estado-modelo")).toContainText("FIXTURE");
});

test("F-3.2-estado A6: con georreferencia validada (control) la advertencia desaparece", async ({ page }) => {
  await abrir(page, "linea=FX-L1&v=1&georef=validada");
  await expect(page.locator("#estado-georef")).toContainText("Georreferencia validada");
  await expect(page.locator("#estado-georef")).not.toContainText("NO validada");
  await expect(page.locator("#estado-epsg")).toHaveText("EPSG: 987654"); // FIXTURE: el EPSG del marco FX-MARCO-6
});

test("F-2.2-coordenadas A6: E/N/EL sobre un vértice conocido a ±1 mm", async ({ page }) => {
  await abrir(page, "linea=FX-L1&v=1&georef=validada");
  const p = await aPantalla(page, [300000.0, 6000000.0, 100.0]);
  await page.mouse.move(p.x - 3, p.y + 2);
  await page.mouse.move(p.x, p.y);
  await expect(page.locator("#estado-coord")).toContainText("E 300.000,000", { timeout: 5000 }); // es-CL (T-t4)
  const t = await page.locator("#estado-coord").innerText();
  const n = (t.match(/[-\u2212]?[\d.]+,\d+/g) ?? []).map((x) => parsearEsCL(x) as number);
  expect(n).toHaveLength(3);
  expect(Math.abs(n[0] - 300000.0)).toBeLessThanOrEqual(0.001);
  expect(Math.abs(n[1] - 6000000.0)).toBeLessThanOrEqual(0.001);
  expect(Math.abs(n[2] - 100.0)).toBeLessThanOrEqual(0.001);
});
