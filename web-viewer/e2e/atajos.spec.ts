// Visor v3 T12 (D5): los atajos de una tecla solo valen con el foco en el lienzo; Esc cancela desde cualquier lugar.
import { test } from "@playwright/test";
import { abrir, expect } from "./util";

const xray = (page: import("@playwright/test").Page) => page.locator('#barra-cad [data-cmd="xray"]');

test("T12: con el foco en el lienzo «x» activa Rayos X (control positivo)", async ({ page }) => {
  await abrir(page);
  await page.locator("#lienzo").focus();
  await page.keyboard.press("x");
  await expect(xray(page)).toHaveAttribute("aria-pressed", "true");
});

test("T12 negativo: «x» con el foco fuera del lienzo no activa Rayos X (botón de la cinta, pestaña, tabla, cuerpo)", async ({ page }) => {
  await abrir(page);
  for (const destino of ['#barra-cad [data-cmd="zoom-ext"]', "#cinta-tab-modelo", "#tab-capas", "#menu-der", "#estado-copiar"]) {
    await page.locator(destino).focus();
    await page.keyboard.press("x");
    await expect(xray(page), destino).toHaveAttribute("aria-pressed", "false");
  }
  await page.locator("#dock-inf-alternar").click();
  await page.locator("#tabla-filtro").focus();
  await page.keyboard.type("xx"); // escribir en un campo nunca dispara atajos
  await expect(xray(page)).toHaveAttribute("aria-pressed", "false");
  await page.evaluate(() => (document.activeElement as HTMLElement).blur());
  await page.keyboard.press("x"); // foco en el cuerpo
  await expect(xray(page)).toHaveAttribute("aria-pressed", "false");
});

test("T12: las demás teclas de una letra tampoco actúan fuera del lienzo (M, D, T, H, P)", async ({ page }) => {
  await abrir(page);
  await page.locator("#cinta-tab-vista").focus();
  for (const k of ["m", "d", "t", "h", "p"]) await page.keyboard.press(k);
  await expect(page.locator("#estado-modo")).toHaveText("Navegación");
  await expect(page.locator("#panel-der")).toBeVisible(); // «h» no activó el modo lienzo
});

test("T12: Esc sigue cancelando fuera del lienzo (sale de la presentación)", async ({ page }) => {
  await abrir(page);
  await page.locator("#lienzo").focus();
  await page.keyboard.press("t");
  await expect(page.locator("#estado-modo")).toContainText("presentación");
  await page.evaluate(() => (document.activeElement as HTMLElement).blur());
  await page.keyboard.press("Escape");
  await expect(page.locator("#estado-modo")).not.toContainText("presentación");
});

test("T12: la ayuda dice que los atajos valen con el foco en el lienzo", async ({ page }) => {
  await abrir(page);
  await page.locator("#lienzo").focus();
  await page.keyboard.press("?");
  await expect(page.locator("#ayuda")).toContainText("con el foco en el lienzo");
});
