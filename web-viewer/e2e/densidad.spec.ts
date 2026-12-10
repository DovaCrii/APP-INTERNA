// Visor v3 T13: densidad compacta (control 28, fila 24) y cómoda (36 / 32), persistencia, pointer:coarse y filas visibles a 1920×1080.
import { test, type Page } from "@playwright/test";
import { abrir, expect } from "./util";

const alto = (page: Page, sel: string) => page.locator(sel).first().evaluate((e) => Math.round(e.getBoundingClientRect().height));
const token = (page: Page, n: string) => page.evaluate((k) => getComputedStyle(document.documentElement).getPropertyValue(k).trim(), n);
const px = (page: Page, rem: string) => page.evaluate((r) => { const d = document.createElement("div"); d.style.height = r; document.body.append(d); const h = d.getBoundingClientRect().height; d.remove(); return Math.round(h); }, rem);

test("T13: compacta por defecto: control 28, fila 24, cabecera 24, banda 40", async ({ page }) => {
  await abrir(page);
  await expect(page.locator("#densidad")).toHaveText("Densidad: compacta");
  expect(await px(page, await token(page, "--control-h"))).toBe(28);
  expect(await px(page, await token(page, "--h-fila"))).toBe(24);
  expect(await px(page, await token(page, "--h-banda"))).toBe(40);
  expect(await alto(page, "#barra-cad button[data-cmd]")).toBe(28);
  expect(await alto(page, "#cinta-banda")).toBe(40);
});

test("T13: cómoda: control 36, fila 32, banda 56; la altura de los botones y de las filas cambia, la letra no", async ({ page }) => {
  await abrir(page);
  const letra = () => page.locator('#barra-cad [data-cmd="zoom-ext"] .cinta-etiqueta').evaluate((e) => getComputedStyle(e).fontSize);
  const antes = await letra();
  await page.locator("#densidad").click();
  await expect(page.locator("#densidad")).toHaveText("Densidad: cómoda");
  await expect(page.locator("html")).toHaveAttribute("data-densidad", "comoda");
  expect(await px(page, await token(page, "--control-h"))).toBe(36);
  expect(await px(page, await token(page, "--h-fila"))).toBe(32);
  expect(await alto(page, "#barra-cad button[data-cmd]")).toBe(36);
  expect(await alto(page, "#cinta-banda")).toBe(56);
  expect(await letra()).toBe(antes);
  await page.locator("#dock-inf-alternar").click();
  expect(await alto(page, "#tabla-elementos tbody tr[data-id]")).toBe(32);
});

test("D-7: en cómoda la cabecera del dock inferior (plegado) contiene sus botones: alto ≥ el del botón + 2 px", async ({ page }) => {
  await abrir(page);
  const medir = () =>
    page.evaluate(() => {
      const cab = document.getElementById("dock-inf-cab")!.getBoundingClientRect().height;
      const b = Math.max(...[...document.querySelectorAll<HTMLElement>("#dock-inf-cab button")].map((x) => x.getBoundingClientRect().height));
      return { cab, b };
    });
  await page.locator("#densidad").click();
  const k = await medir();
  expect(Math.round(k.b)).toBeGreaterThanOrEqual(36); // los botones de la cabecera usan el control cómodo
  expect(k.cab, `cabecera ${k.cab} vs botón ${k.b}`).toBeGreaterThanOrEqual(k.b + 2);
});

test("D-7 negativo: con el token antiguo (1.75rem) en cómoda la cabecera recorta a sus botones", async ({ page }) => {
  await abrir(page);
  await page.locator("#densidad").click();
  await page.addStyleTag({ content: 'html[data-densidad="comoda"] { --h-dock-inf-plegado: 1.75rem !important; }' });
  const r = await page.evaluate(() => ({ cab: document.getElementById("dock-inf-cab")!.getBoundingClientRect().height, b: Math.max(...[...document.querySelectorAll<HTMLElement>("#dock-inf-cab button")].map((x) => x.getBoundingClientRect().height)) }));
  expect(r.cab).toBeLessThan(r.b + 2);
});

test("T13: la elección persiste al recargar y «compacta» quita el atributo", async ({ page }) => {
  await abrir(page);
  await page.locator("#densidad").click();
  await page.reload();
  await page.waitForFunction(() => (window as any).__jej?.listo === true);
  await expect(page.locator("html")).toHaveAttribute("data-densidad", "comoda");
  await page.locator("#densidad").click();
  await expect(page.locator("html")).not.toHaveAttribute("data-densidad", /.*/);
});

test("T13: al cambiar de densidad el lienzo se redimensiona sin perder la escena", async ({ page }) => {
  await abrir(page);
  const lienzo = () => page.locator("#lienzo").evaluate((c) => ({ w: c.clientWidth, h: c.clientHeight, ancho: (c as HTMLCanvasElement).width }));
  const a = await lienzo();
  await page.locator("#densidad").click();
  await page.waitForTimeout(300);
  const b = await lienzo();
  expect(b.h).toBeLessThan(a.h); // la banda crece 16 px
  expect(b.w).toBe(a.w);
  expect(await page.evaluate(() => (window as any).__jej.rendererInfo().triangles)).toBeGreaterThan(0);
});

test("T13: a 1920×1080 compacta el árbol muestra al menos 25 filas visibles", async ({ page }) => {
  await abrir(page);
  await page.setViewportSize({ width: 1920, height: 1080 });
  await page.locator("#tab-estructura").click();
  const n = await page.locator("#estructura-arbol [role=treeitem]").evaluateAll((filas) => {
    const cont = document.getElementById("panel-izq")!.getBoundingClientRect();
    return filas.filter((f) => { const r = f.getBoundingClientRect(); return r.height > 0 && r.top >= cont.top && r.bottom <= cont.bottom; }).length;
  });
  test.info().annotations.push({ type: "filas-visibles-arbol-1920x1080", description: String(n) });
  expect(n).toBeGreaterThanOrEqual(25);
});

test.describe("T13: pointer:coarse", () => {
  test.use({ hasTouch: true, isMobile: true });
  test("con puntero grueso el control y la fila miden 44 px (si la emulación activa pointer:coarse)", async ({ page }) => {
    await page.goto("/?linea=FX-L1&v=1");
    test.skip(!(await page.evaluate(() => matchMedia("(pointer: coarse)").matches)), "la emulación no activa pointer:coarse en este Chrome: queda sin verificar");
    await page.waitForFunction(() => (window as any).__jej?.listo === true, undefined, { timeout: 30_000 });
    expect(await px(page, await token(page, "--control-h"))).toBe(44);
    expect(await px(page, await token(page, "--h-fila"))).toBe(44);
  });
});
