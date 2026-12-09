import { abrir, estado, expect } from "./util";
import { test } from "@playwright/test";

test("F-3.1-carga A3: abre FX-L1 v1 sin errores de consola y con 18 elementos", async ({ page }) => {
  const m = await abrir(page);
  expect(m.errores).toEqual([]);
  await expect(page.locator("#carga")).toBeHidden();
  const e = await estado(page);
  expect(e.elementos).toBe(18);
  expect(e.version).toBe(1);
  await expect(page.locator("#titulo")).toContainText("FIXTURE");
  // El canvas dibujó algo distinto del fondo liso
  const png = await page.locator("#lienzo").screenshot();
  expect(png.length).toBeGreaterThan(5000);
});

test("F-3.1-url: el estado vive en la URL (?v=2&vista=valvula)", async ({ page }) => {
  await abrir(page, "linea=FX-L1&v=2&vista=valvula");
  const e = await estado(page);
  expect(e.version).toBe(2);
  expect(page.url()).toContain("vista=valvula");
});

test("0 CDN: ninguna petición sale del origen local", async ({ page }) => {
  const externas: string[] = [];
  page.on("request", (r) => {
    if (!r.url().startsWith("http://127.0.0.1:5174") && !r.url().startsWith("data:") && !r.url().startsWith("blob:")) externas.push(r.url());
  });
  await abrir(page);
  expect(externas).toEqual([]);
});
