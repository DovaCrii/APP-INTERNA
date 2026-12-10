// Encargo 9 T2: árbol de estructura por jej_id con búsqueda y sincronía con el picking.
import { test } from "@playwright/test";
import { abrir, aPantalla, estado, expect } from "./util";
import { tab } from "./util-v2";

const filas = (page: any) => page.locator('#estructura-arbol [role="treeitem"]');
const hojas = (page: any) => page.locator('#estructura-arbol [role="treeitem"][data-tipo="elemento"]');

test("T2: la estructura lista las 18 hojas (jej_id) bajo 5 capas y 2 grupos", async ({ page }) => {
  await abrir(page);
  await tab(page, "Estructura").click();
  await expect(hojas(page)).toHaveCount(18);
  await expect(page.locator('#estructura-arbol [data-tipo="capa"]')).toHaveCount(5);
  await expect(page.locator('#estructura-arbol [data-tipo="grupo"]')).toHaveCount(2);
  await expect(page.locator("#estructura-estado")).toContainText("18 elementos");
  const ids = await hojas(page).evaluateAll((l: Element[]) => l.map((x: Element) => x.getAttribute("data-nodo")));
  expect(new Set(ids).size).toBe(18);
  const viewer = await page.evaluate(() => (window as any).__jej.estado().elementos);
  expect(ids).toHaveLength(viewer);
  await expect(page.locator("#estructura-arbol")).toHaveAttribute("role", "tree");
  await expect(page.locator('[data-nodo="FX-L1-V1.CUERPO"]')).toHaveAttribute("aria-level", "3");
});

test("T2: la búsqueda filtra por jej_id; «zzz» da 0 filas y el texto lo dice; vaciar la búsqueda restaura", async ({ page }) => {
  await abrir(page);
  await tab(page, "Estructura").click();
  await page.locator("#estructura-buscar").fill("S05");
  await expect(hojas(page)).toHaveCount(1);
  await expect(hojas(page)).toHaveAttribute("data-nodo", "FX-L1-S05");
  await page.locator("#estructura-buscar").fill("zzz");
  await expect(filas(page)).toHaveCount(0);
  await expect(page.locator("#estructura-estado")).toContainText("Sin coincidencias");
  await expect(page.locator("#estructura-estado")).toContainText("0 filas");
  await page.locator("#estructura-buscar").fill("");
  await expect(hojas(page)).toHaveCount(18);
});

test("T2: sincronía con el picking: clic en 3D marca la fila; clic en la fila selecciona en 3D (grupo completo)", async ({ page }) => {
  await abrir(page);
  await tab(page, "Estructura").click();
  // 3D → árbol
  await page.evaluate(() => (window as any).__jej.enfocar("FX-L1-S05"));
  const c = await page.evaluate(() => (window as any).__jej.centroElemento("FX-L1-S05"));
  const s = await aPantalla(page, c);
  await page.mouse.click(s.x, s.y);
  expect((await estado(page)).seleccion).toEqual(["FX-L1-S05"]);
  await expect(page.locator('[data-nodo="FX-L1-S05"]')).toHaveAttribute("aria-selected", "true");
  await expect(page.locator('#estructura-arbol [aria-selected="true"]')).toHaveCount(1);
  // árbol → 3D
  await page.locator('[data-nodo="FX-L1-V1.ACTUADOR"]').click();
  expect((await estado(page)).seleccion.sort()).toEqual(["FX-L1-V1.ACTUADOR", "FX-L1-V1.CUERPO"]);
  await expect(page.locator('#estructura-arbol [aria-selected="true"]')).toHaveCount(2);
  // Esc en el lienzo limpia la selección y la fila
  await page.locator("#lienzo").focus();
  await page.keyboard.press("Escape");
  await expect(page.locator('#estructura-arbol [aria-selected="true"]')).toHaveCount(0);
});

test("T2: teclado del árbol: flechas recorren, ←/→ colapsan y expanden, Enter selecciona", async ({ page }) => {
  await abrir(page);
  await tab(page, "Estructura").click();
  const primera = page.locator('[data-nodo="capa:hdpe"]');
  await primera.focus();
  await page.keyboard.press("ArrowDown");
  await expect(page.locator('[data-nodo="FX-L1-N04.CODO"]')).toBeFocused();
  await page.keyboard.press("ArrowLeft"); // de una hoja sube a su capa
  await expect(primera).toBeFocused();
  await page.keyboard.press("ArrowLeft"); // colapsa
  await expect(primera).toHaveAttribute("aria-expanded", "false");
  await expect(hojas(page)).toHaveCount(5);
  await page.keyboard.press("ArrowRight"); // expande
  await expect(primera).toHaveAttribute("aria-expanded", "true");
  await page.keyboard.press("ArrowDown");
  await page.keyboard.press("Enter");
  expect((await estado(page)).seleccion).toEqual(["FX-L1-N04.CODO"]);
});

test("T2 negativo: jej_id duplicado muestra un error visible (role=alert) y ninguna fila", async ({ page }) => {
  await abrir(page);
  await tab(page, "Estructura").click();
  const r = await page.evaluate(() => {
    const e = (id: string) => ({ jej_id: id, capa: "hdpe", grupo: null, tipo: "TUBO", desc: "" });
    return (window as any).__jej.mostrarEstructura([e("DUP-1"), e("OK-2"), e("DUP-1")]);
  });
  expect(r.ok).toBe(false);
  await expect(page.locator("#estructura-error")).toBeVisible();
  await expect(page.locator("#estructura-error")).toHaveAttribute("role", "alert");
  await expect(page.locator("#estructura-error")).toContainText("jej_id duplicado: DUP-1");
  await expect(filas(page)).toHaveCount(0);
  // control: con ids únicos el mismo panel sí construye filas
  const ok = await page.evaluate(() => {
    const e = (id: string) => ({ jej_id: id, capa: "hdpe", grupo: null, tipo: "TUBO", desc: "" });
    return (window as any).__jej.mostrarEstructura([e("A-1"), e("OK-2")]);
  });
  expect(ok.ok).toBe(true);
  await expect(hojas(page)).toHaveCount(2);
  await expect(page.locator("#estructura-error")).toBeHidden();
});
