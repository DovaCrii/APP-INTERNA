// Visor v3 R-3 (ficha 7d): la insignia «Georreferencia NO validada» es un botón (aria-haspopup="dialog", aria-expanded) que abre un popover no modal anclado.
import AxeBuilder from "@axe-core/playwright";
import { test, type Locator, type Page } from "@playwright/test";
import { abrir, expect } from "./util";

const valor = (pop: Locator, etiqueta: string) => pop.locator(`.cajetin:not(.permisos) dt:text-is("${etiqueta}") + dd`);
const totalMensajes = async (page: Page) => page.evaluate(() => (window as any).__jej.mensajes().lista.length);

test("R-3: el botón abre el popover con título, valores del estado, texto y botones; Esc cierra y devuelve el foco", async ({ page }) => {
  await abrir(page);
  const b = page.locator("#estado-georef");
  expect(await b.evaluate((e) => e.tagName)).toBe("BUTTON");
  await expect(b).toHaveAttribute("aria-haspopup", "dialog");
  await expect(b).toHaveAttribute("aria-expanded", "false");
  await b.click();
  await expect(b).toHaveAttribute("aria-expanded", "true");
  const pop = page.getByRole("dialog", { name: "Sin declarar" });
  await expect(pop).toBeVisible();
  await expect(pop.getByText("Georreferencia NO validada", { exact: true })).toBeVisible();
  await expect(pop.locator(".cajetin:not(.permisos) dt")).toHaveText(["Marco", "Caso", "EPSG horizontal", "Datum vertical", "Unidad", "Declaró", "Declarado el"]);
  await expect(valor(pop, "EPSG horizontal")).toHaveText("sin dato");
  await expect(valor(pop, "Datum vertical")).toHaveText("sin dato");
  await expect(pop.getByRole("button", { name: "Ver mensajes" })).toBeVisible();
  await expect(pop.getByRole("button", { name: "Cerrar" })).toBeVisible();
  // no modal: el resto de la página sigue operable (no hay aria-modal ni inertización)
  expect(await pop.getAttribute("aria-modal")).toBeNull();
  await page.keyboard.press("Escape");
  await expect(pop).toHaveCount(0);
  await expect(b).toHaveAttribute("aria-expanded", "false");
  await expect(b).toBeFocused();
});

test("R-3: abre con Enter y con Espacio; «Cerrar» devuelve el foco; «Ver mensajes» abre el panel", async ({ page }) => {
  await abrir(page);
  const b = page.locator("#estado-georef");
  for (const k of ["Enter", "Space"]) {
    await b.focus();
    await page.keyboard.press(k);
    await expect(page.locator("#popover-georef")).toBeVisible();
    await page.getByRole("button", { name: "Cerrar", exact: true }).click();
    await expect(page.locator("#popover-georef")).toHaveCount(0);
    await expect(b).toBeFocused();
  }
  await b.click();
  await page.getByRole("button", { name: "Ver mensajes" }).click();
  await expect(page.locator("#popover-georef")).toHaveCount(0);
  await expect(page.locator("#mensajes")).toBeVisible();
});

test("R-3: el total de Mensajes no cambia tras 3 clics (el aviso se registra una vez por carga)", async ({ page }) => {
  await abrir(page);
  const antes = await totalMensajes(page);
  expect(antes).toBeGreaterThan(0);
  for (let i = 0; i < 3; i++) {
    await page.locator("#estado-georef").click();
    await page.locator("#estado-georef").click(); // abre y cierra
  }
  expect(await totalMensajes(page)).toBe(antes);
  // el aviso de georreferencia está una sola vez
  expect(await page.evaluate(() => (window as any).__jej.mensajes().lista.filter((m: any) => m.origen === "Georreferencia").length)).toBe(1);
});

test("R-3: axe sin hallazgos serious o critical con el popover abierto", async ({ page }) => {
  await abrir(page);
  await page.locator("#estado-georef").click();
  const r = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"]).exclude("#lienzo").exclude("#viewcube").analyze();
  const graves = r.violations.filter((v) => v.impact === "serious" || v.impact === "critical");
  expect(graves.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(" | ")}`)).toEqual([]);
});

test("R-3 negativo: con georreferencia validada el popover no lleva la frase de aviso", async ({ page }) => {
  await abrir(page, "linea=FX-L1&v=1&georef=validada");
  const b = page.locator("#estado-georef");
  expect(await b.evaluate((e) => e.tagName)).toBe("BUTTON");
  await b.click();
  const pop = page.getByRole("dialog", { name: "Georreferencia validada" });
  await expect(pop).toBeVisible();
  await expect(pop).not.toContainText("NO validada");
  await expect(valor(pop, "EPSG horizontal")).toHaveText("987654");
  await expect(valor(pop, "Datum vertical")).toHaveText("FIXTURE: datum vertical sintético");
});
