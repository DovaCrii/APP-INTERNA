// Visor v3 T10: tabla de elementos (orden con aria-sort, filtro «n de N», sincronía fila ↔ 3D, estado vacío).
import { test } from "@playwright/test";
import { abrir, expect } from "./util";

const ids = (page: import("@playwright/test").Page) => page.locator("#tabla-elementos tbody tr[data-id]").evaluateAll((r) => r.map((x) => (x as HTMLElement).dataset.id));

test("T10: la tabla muestra los 18 elementos y «18 de 18»; es la pestaña inicial del dock inferior", async ({ page }) => {
  await abrir(page);
  await page.locator("#dock-inf-alternar").click();
  await expect(page.locator("#tabla")).toBeVisible();
  await expect(page.locator("#tabla-conteo")).toHaveText("18 de 18");
  expect(await ids(page)).toHaveLength(18);
  expect(await page.locator("#tabla-elementos thead th").allInnerTexts()).toEqual(["jej_id", "Tipo", "Capa", "Descripción"]);
});

test("T10: ordenar con aria-sort en un solo encabezado; el ciclo vuelve al orden original", async ({ page }) => {
  await abrir(page);
  await page.locator("#dock-inf-alternar").click();
  const original = await ids(page);
  const th = (c: string) => page.locator(`#tabla-elementos th:has(button[data-orden="${c}"])`);
  await page.locator('button[data-orden="jej_id"]').click();
  await expect(th("jej_id")).toHaveAttribute("aria-sort", "ascending");
  const asc = await ids(page);
  expect(asc).toEqual([...original].sort((a, b) => a!.localeCompare(b!, "es-CL", { numeric: true, sensitivity: "base" })));
  await page.locator('button[data-orden="jej_id"]').click();
  await expect(th("jej_id")).toHaveAttribute("aria-sort", "descending");
  expect(await ids(page)).toEqual([...asc].reverse());
  await page.locator('button[data-orden="tipo"]').click(); // otra columna: la anterior vuelve a «none»
  await expect(th("jej_id")).toHaveAttribute("aria-sort", "none");
  await expect(th("tipo")).toHaveAttribute("aria-sort", "ascending");
  await page.locator('button[data-orden="tipo"]').click();
  await page.locator('button[data-orden="tipo"]').click();
  await expect(th("tipo")).toHaveAttribute("aria-sort", "none");
  expect(await ids(page)).toEqual(original);
});

test("T10: el filtro cuenta «n de N»; sin resultados dice «0 de 18» y permite quitar el filtro", async ({ page }) => {
  await abrir(page);
  await page.locator("#dock-inf-alternar").click();
  await page.locator("#tabla-filtro").fill("valvula");
  const n = (await ids(page)).length;
  expect(n).toBeGreaterThan(0);
  expect(n).toBeLessThan(18);
  await expect(page.locator("#tabla-conteo")).toHaveText(`${n} de 18`);
  await page.locator("#tabla-filtro").fill("zzz-no-existe");
  await expect(page.locator("#tabla-conteo")).toHaveText("0 de 18");
  await expect(page.locator(".tabla-vacia")).toContainText("Ningún elemento coincide con «zzz-no-existe» (0 de 18)");
  await page.locator("#tabla-limpiar").click();
  await expect(page.locator("#tabla-conteo")).toHaveText("18 de 18");
  await expect(page.locator("#tabla-filtro")).toBeFocused();
});

test("T10: elegir una fila selecciona la pieza en 3D y seleccionar en 3D marca la fila (aria-current)", async ({ page }) => {
  await abrir(page);
  await page.locator("#dock-inf-alternar").click();
  const objetivo = (await ids(page)).find((i) => i!.includes("S01"))!;
  await page.locator(`button[data-elegir="${objetivo}"]`).click();
  await expect(page.locator("#prop-id")).toHaveText(objetivo);
  await expect(page.locator(`#tabla-elementos tr[data-id="${objetivo}"]`)).toHaveAttribute("aria-current", "true");
  expect(await page.locator("#tabla-elementos tr[aria-current=true]").count()).toBe(1);
  // desde el 3D (hook de la app) otra pieza pasa a ser la marcada
  const otro = (await ids(page)).find((i) => i!.includes("S02"))!;
  await page.evaluate((id) => (window as any).__jej.seleccionar([id]), otro);
  await expect(page.locator(`#tabla-elementos tr[data-id="${otro}"]`)).toHaveAttribute("aria-current", "true");
  await expect(page.locator(`#tabla-elementos tr[data-id="${objetivo}"]`)).not.toHaveAttribute("aria-current", "true");
});

test("T10: «Tabla» en la cinta (Modelo) abre el dock inferior en esa pestaña", async ({ page }) => {
  await abrir(page);
  await page.locator("#cinta-tab-modelo").click();
  await page.locator('#barra-cad [data-cmd="abrir-tabla"]').click();
  await expect(page.locator("#tabla")).toBeVisible();
  await expect(page.locator("#tab-tabla")).toHaveAttribute("aria-selected", "true");
});
