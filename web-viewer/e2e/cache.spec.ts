import { test } from "@playwright/test";
import { abrir, estado, expect } from "./util";

const cargar = (page: any, n: number) => page.evaluate((v: number) => (window as any).__jej.cargarVersion(v), n);
const peticiones = (page: any): Promise<string[]> => page.evaluate(() => (window as any).__jej.peticionesGlb());
const cache = (page: any): Promise<string[]> => page.evaluate(() => (window as any).__jej.cache());

test("F-2.1-cache A10: v1→v2→v1 sin red en la segunda carga de v1; un 4.º modelo descarta el menos reciente", async ({ page }) => {
  await abrir(page);
  expect(await peticiones(page)).toHaveLength(1);
  await cargar(page, 2);
  expect(await peticiones(page)).toHaveLength(2);
  await cargar(page, 1); // v1 sigue en caché: no hay petición nueva
  expect(await peticiones(page)).toHaveLength(2);
  expect((await estado(page)).version).toBe(1);
  await cargar(page, 3);
  expect(await peticiones(page)).toHaveLength(3);
  expect(await cache(page)).toEqual(["FX-L1:v2", "FX-L1:v1", "FX-L1:v3"]);
  await cargar(page, 4); // 4.º modelo: se descarta el menos reciente (v2)
  expect(await cache(page)).toEqual(["FX-L1:v1", "FX-L1:v3", "FX-L1:v4"]);
  await cargar(page, 1); // v1 aún en caché
  expect(await peticiones(page)).toHaveLength(4);
  await cargar(page, 2); // v2 fue descartada: vuelve a pedirse
  expect(await peticiones(page)).toHaveLength(5);
  expect((await peticiones(page))[4]).toContain("/v2/modelo.glb");
});

test("F-2.1-versiones: los botones cambian de versión, actualizan el título y la URL", async ({ page }) => {
  await abrir(page);
  await page.locator('#versiones button[data-v="2"]').click();
  await page.waitForFunction(() => (window as any).__jej.estado().version === 2);
  await expect(page.locator("#titulo")).toContainText("v2");
  expect(page.url()).toContain("v=2");
  // v2 tiene SP3 y no SP1 (fixture corregido por Opus)
  await page.goto("/?linea=FX-L1&v=2&pieza=FX-L1-SP3");
  await page.waitForFunction(() => (window as any).__jej?.listo === true);
  expect((await estado(page)).seleccion).toEqual(["FX-L1-SP3"]);
});
