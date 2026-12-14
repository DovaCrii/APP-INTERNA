import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { test } from "@playwright/test";
import { abrir, clicEn, expect, tecla } from "./util";

const ESP = JSON.parse(readFileSync(resolve(import.meta.dirname, "../../contracts/fixtures/visor_fx/esperado_medicion_fx.json"), "utf-8"));

test("F-2.2-medir A5: snap a vértices (tie-in y tie-out del tramo S01) da L3d, Lh, ΔE, ΔN, ΔZ y pendiente exactos", async ({ page }) => {
  await abrir(page);
  await page.evaluate(() => (window as any).__jej.enfocar("FX-L1-S01"));
  await tecla(page, "M");
  expect((await page.evaluate(() => (window as any).__jej.estado())).modo).toBe("medir");
  await clicEn(page, ESP.a_m);
  await clicEn(page, ESP.b_m); // B se recalcula tras el re-layout del lienzo provocado por el clic en A
  const m = await page.evaluate(() => (window as any).__jej.ultimaMedicion());
  const tolM = ESP.tolerancia_snap_vertice_mm / 1000;
  expect(m).not.toBeNull();
  for (const k of ["L3d_m", "Lh_m", "dE_m", "dN_m", "dZ_m"]) expect(Math.abs(m[k] - ESP[k]), k).toBeLessThanOrEqual(tolM);
  expect(Math.abs(m.pend_pct - ESP.pend_pct)).toBeLessThanOrEqual(0.01);
  for (let i = 0; i < 3; i++) {
    expect(Math.abs(m.a[i] - ESP.a_m[i])).toBeLessThanOrEqual(tolM);
    expect(Math.abs(m.b[i] - ESP.b_m[i])).toBeLessThanOrEqual(tolM);
  }
  await expect(page.locator("#resultado-medicion tr", { hasText: "Distancia 3D" }).locator("td")).toHaveText(["10,000", "m"]); // D-9: valor y unidad en columnas propias
  await expect(page.locator("#resultado-medicion tr", { hasText: "Pendiente" }).locator("td")).toHaveText(["\u22121,00", "%"]);
});

test("F-2.2-medir: Esc limpia la medición y M vuelve a navegación", async ({ page }) => {
  await abrir(page);
  await page.evaluate(() => (window as any).__jej.enfocar("FX-L1-S01"));
  await tecla(page, "M");
  await clicEn(page, ESP.a_m);
  await clicEn(page, ESP.b_m); // B se recalcula tras el re-layout del lienzo provocado por el clic en A
  await page.keyboard.press("Escape");
  expect(await page.evaluate(() => (window as any).__jej.ultimaMedicion())).toBeNull();
  await page.keyboard.press("m");
  expect((await page.evaluate(() => (window as any).__jej.estado())).modo).toBe("nav");
});
