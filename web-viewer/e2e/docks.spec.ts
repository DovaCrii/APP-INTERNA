// Visor v3 T8: docks con pestañas (Árbol·Capas·Vistas | Propiedades·Medición·Boceto | Leyenda·Resultados), menú «⋯» (Mover a / Ancho) y rendimiento del cambio de panel.
import { test, type Page } from "@playwright/test";
import { abrir, expect } from "./util";

const nombres = (page: Page, lista: string) => page.locator(`${lista} [role=tab]`).allInnerTexts();

test("T8/D-12: pestañas de cada dock según la ficha (Mensajes (n): 1 = la advertencia de georreferencia sin leer)", async ({ page }) => {
  await abrir(page);
  expect(await nombres(page, "#tabs-izq")).toEqual(["Árbol", "Capas", "Vistas"]);
  expect(await nombres(page, "#tabs-der")).toEqual(["Propiedades", "Medición", "Corte", "Boceto"]);
  expect(await nombres(page, "#tabs-inf")).toEqual(["Tabla", "Leyenda", "Resultados", "Mensajes (1)"]);
  for (const id of ["#tabs-izq", "#tabs-der", "#tabs-inf"]) await expect(page.locator(id)).toHaveAttribute("role", "tablist");
});

test("T8: Resultados dice que el motor hidráulico no está integrado", async ({ page }) => {
  await abrir(page);
  await page.locator("#tabs-inf").getByRole("tab", { name: "Resultados" }).click();
  await expect(page.locator("#dock-inf-cuerpo")).toBeVisible(); // la pestaña abre el dock plegado
  await expect(page.locator("#resultados-vacio")).toContainText("Sin resultados: el motor hidráulico no está integrado al visor");
});

test("T8: menú «⋯» mover el panel activo a otro dock y volver; Restablecer diseño lo devuelve", async ({ page }) => {
  await abrir(page);
  await page.locator("#menu-izq").click();
  await expect(page.locator("#menu-izq")).toHaveAttribute("aria-expanded", "true");
  const menu = page.getByRole("menu", { name: "Opciones del panel izquierdo" });
  await expect(menu).toBeVisible();
  expect(await menu.getByRole("menuitem").allInnerTexts()).toEqual(["Derecha", "Abajo"]); // no se ofrece el dock actual
  await menu.getByRole("menuitemradio", { name: "Normal" }).waitFor();
  await menu.getByRole("menuitem", { name: "Derecha" }).click();
  expect(await nombres(page, "#tabs-izq")).toEqual(["Árbol", "Vistas"]);
  expect(await nombres(page, "#tabs-der")).toEqual(["Propiedades", "Medición", "Corte", "Boceto", "Capas"]);
  await expect(page.locator("#tab-capas")).toBeFocused();
  await expect(page.locator("#capas")).toBeVisible();
  await expect(page.locator("#panel-der #capas")).toHaveCount(1);
  // Capas ya no contiene el corte (D-4): solo capas e «Ignorar fondo en snap»
  await expect(page.locator("#capas #corte-activo")).toHaveCount(0);
  await expect(page.locator("#capas #ignorar-fondo")).toHaveCount(1);
  await page.evaluate(() => (window as any).__jej.ejecutar("restablecer-diseno"));
  expect(await nombres(page, "#tabs-izq")).toEqual(["Árbol", "Capas", "Vistas"]);
  expect(await nombres(page, "#tabs-der")).toEqual(["Propiedades", "Medición", "Corte", "Boceto"]);
});

test("T8: menú «⋯» por teclado: flechas, Esc devuelve el foco al botón; ítems con aria-checked en Ancho", async ({ page }) => {
  await abrir(page);
  await page.locator("#menu-der").focus();
  await page.keyboard.press("Enter");
  const primero = page.getByRole("menu").getByRole("menuitem").first();
  await expect(primero).toBeFocused();
  await page.keyboard.press("ArrowDown");
  await page.keyboard.press("ArrowUp");
  await expect(primero).toBeFocused();
  await page.keyboard.press("End");
  await expect(page.getByRole("menuitemradio", { name: "Ancho" })).toBeFocused();
  await expect(page.getByRole("menuitemradio", { name: "Normal" })).toHaveAttribute("aria-checked", "true"); // 320 = defecto
  await page.keyboard.press("Escape");
  await expect(page.getByRole("menu")).toHaveCount(0);
  await expect(page.locator("#menu-der")).toBeFocused();
  await expect(page.locator("#menu-der")).toHaveAttribute("aria-expanded", "false");
});

test("T8: Ancho (Estrecho/Normal/Ancho) cambia el ancho del dock sin arrastrar y respeta los límites", async ({ page }) => {
  await abrir(page);
  const ancho = () => page.locator("#panel-der").evaluate((e) => Math.round(e.getBoundingClientRect().width));
  const aria = () => page.locator("#div-der").getAttribute("aria-valuenow");
  expect(await ancho()).toBe(320);
  await page.locator("#menu-der").click();
  await page.getByRole("menuitemradio", { name: "Estrecho" }).click();
  expect(await ancho()).toBe(260);
  expect(await aria()).toBe("260");
  await page.locator("#menu-der").click();
  await expect(page.getByRole("menuitemradio", { name: "Estrecho" })).toHaveAttribute("aria-checked", "true");
  await page.getByRole("menuitemradio", { name: "Ancho" }).click();
  expect(await ancho()).toBe(440);
  await page.locator("#menu-der").click();
  await page.getByRole("menuitemradio", { name: "Normal" }).click();
  expect(await ancho()).toBe(320);
  // el dock inferior no ofrece «Ancho»
  await page.locator("#menu-inf").click();
  await expect(page.getByRole("menuitemradio")).toHaveCount(0);
  await page.keyboard.press("Escape");
});

test("T8: Medir y Boceto siguen eligiendo su pestaña aunque el panel se haya movido de dock", async ({ page }) => {
  await abrir(page);
  await page.locator("#menu-der").click();
  await page.getByRole("menu").getByRole("menuitem", { name: "Izquierda" }).click(); // Propiedades pasa a la izquierda
  expect(await nombres(page, "#tabs-izq")).toContain("Propiedades");
  await page.keyboard.press("Escape");
  await page.evaluate(() => (window as any).__jej.ejecutar("boceto"));
  await expect(page.locator("#boceto")).toBeVisible();
  await expect(page.locator("#sel-snap")).toBeVisible();
});

async function pxCambioPanel(page: Page, esperaExtraMs = 0): Promise<number[]> {
  return page.evaluate(async (extra) => {
    const pestanas = [...document.querySelectorAll<HTMLElement>('#tabs-izq [role="tab"], #tabs-der [role="tab"]')];
    const tiempos: number[] = [];
    for (let i = 0; i < 20; i++) {
      const t = pestanas[i % pestanas.length];
      const t0 = performance.now();
      t.click();
      if (extra) await new Promise((r) => setTimeout(r, extra));
      await new Promise<void>((r) => requestAnimationFrame(() => requestAnimationFrame(() => r())));
      tiempos.push(performance.now() - t0);
      if (document.getElementById(t.getAttribute("aria-controls")!)!.hidden) throw new Error("el panel no se mostró");
    }
    return tiempos;
  }, esperaExtraMs);
}
const p95 = (v: number[]) => [...v].sort((a, b) => a - b)[Math.ceil(v.length * 0.95) - 1];

test("T8: 20 cambios de panel con p95 ≤ 300 ms, mismo canvas y misma escena (no se reconstruye nada)", async ({ page }) => {
  await abrir(page);
  await page.evaluate(() => {
    const c = document.getElementById("lienzo")!;
    (c as any).__marca = "mismo";
    (window as any).__escenaAntes = (window as any).__jej.sceneId?.() ?? (window as any).__jej.rendererInfo();
  });
  const t = await pxCambioPanel(page);
  test.info().annotations.push({ type: "p95-cambio-panel", description: `${p95(t).toFixed(1)} ms (n=${t.length}, máx ${Math.max(...t).toFixed(1)} ms)` });
  expect(t).toHaveLength(20);
  expect(p95(t)).toBeLessThanOrEqual(300);
  expect(await page.evaluate(() => (document.getElementById("lienzo") as any).__marca)).toBe("mismo");
  expect(await page.evaluate(() => document.querySelectorAll("canvas#lienzo").length)).toBe(1);
  const despues = await page.evaluate(() => (window as any).__jej.sceneId?.() ?? (window as any).__jej.rendererInfo());
  expect(despues).toEqual(await page.evaluate(() => (window as any).__escenaAntes));
});

test("T8 negativo: con 400 ms de espera inyectada el mismo medidor supera los 300 ms (el umbral sí detecta lentitud)", async ({ page }) => {
  await abrir(page);
  const t = await pxCambioPanel(page, 400);
  expect(p95(t)).toBeGreaterThan(300);
});
