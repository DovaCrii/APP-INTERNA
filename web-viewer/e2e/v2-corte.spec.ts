// Encargo 9 T4: caja de sección (clippingPlanes) con picking/snap filtrados (D7) y controles negativos.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { test } from "@playwright/test";
import { abrir, aPantalla, clicEn, estado, expect, tecla } from "./util";
import { hook, tab } from "./util-v2";

const ESP = JSON.parse(readFileSync(resolve(import.meta.dirname, "../../contracts/fixtures/visor_fx/esperado_medicion_fx.json"), "utf-8"));
const CLAVES = ["e_min_m", "e_max_m", "n_min_m", "n_max_m", "el_min_m", "el_max_m"];
const campo = (page: any, k: string) => page.locator(`#corte-${k}`);

async function pickear6(page: any): Promise<number> {
  const casos: Array<[string, string[]]> = [
    ["FX-L1-S02", ["FX-L1-S02"]], ["FX-L1-S05", ["FX-L1-S05"]], ["FX-L1-S10", ["FX-L1-S10"]],
    ["FX-L1-S11", ["FX-L1-S11"]], ["FX-L1-TERRENO", ["FX-L1-TERRENO"]],
    ["FX-L1-V1.ACTUADOR", ["FX-L1-V1.ACTUADOR", "FX-L1-V1.CUERPO"]],
  ];
  let n = 0;
  for (const [id, esperado] of casos) {
    await hook(page, "enfocar", id);
    const s = await aPantalla(page, (await hook<number[]>(page, "centroElemento", id)));
    await page.mouse.click(s.x, s.y);
    if ((await estado(page)).seleccion.slice().sort().join() === esperado.slice().sort().join()) n++;
  }
  return n;
}

/** Clic de usuario sobre el lienzo (ficha flaky 2026-12-14, T4): antes de pulsar comprueba que en (x,y) el elemento superior sea `#lienzo`; si no, falla diciendo qué lo tapa. */
async function clicEnLienzo(page: any, s: { x: number; y: number }) {
  const encima = () =>
    page.evaluate(([x, y]: number[]) => {
      const e = document.elementFromPoint(x, y);
      return e ? `${e.tagName.toLowerCase()}${e.id ? "#" + e.id : ""}${e.className && typeof e.className === "string" ? "." + e.className.trim().split(/\s+/).join(".") : ""}` : "(nada)";
    }, [s.x, s.y]);
  await expect
    .poll(async () => (await encima()).includes("#lienzo"), {
      message: `en (${s.x.toFixed(0)}, ${s.y.toFixed(0)}) el clic no llega al lienzo`,
    })
    .toBe(true)
    .catch(async (e: Error) => {
      throw new Error(`${e.message}; elemento encima del lienzo: ${await encima()}`);
    });
  await page.mouse.click(s.x, s.y);
}

async function medirS01(page: any) {
  await hook(page, "enfocar", "FX-L1-S01");
  await tecla(page, "M");
  await clicEn(page, ESP.a_m);
  await clicEn(page, ESP.b_m); // B se recalcula tras el re-layout del lienzo provocado por el clic en A
  return hook<any>(page, "ultimaMedicion");
}

test("T4: corte apagado por defecto = 0 planos en todas las capas", async ({ page }) => {
  await abrir(page);
  await tab(page, "Medición").click().catch(() => {});
  const c = await hook<any>(page, "corte");
  expect(c.activo).toBe(false);
  expect(c.planos).toBe(0);
  expect(c.planosClip.every((n: number) => n === 0)).toBe(true);
});

test("T4: «Ajustar a selección» activa 6 planos en cada capa, rellena E/N/EL en m y dibuja la caja", async ({ page }) => {
  await abrir(page, "linea=FX-L1&v=1&pieza=FX-L1-S01&georef=validada");
  await tab(page, "Corte").click();
  await tab(page, "Leyenda").click().catch(() => {});
  await page.locator("#corte-ajustar").click();
  const c = await hook<any>(page, "corte");
  expect(c.activo).toBe(true);
  expect(c.planos).toBe(6);
  expect(c.planosClip.every((n: number) => n === 6)).toBe(true);
  for (const k of CLAVES) expect(await campo(page, k).inputValue()).toMatch(/^-?\d+,\d{3}$/);
  await expect(page.locator("#corte-resumen")).toContainText("6 planos");
  // la caja contiene al tramo S01 (a_m y b_m del oráculo, redondeo hacia afuera al mm)
  const e = [await campo(page, "e_min_m").inputValue(), await campo(page, "e_max_m").inputValue()].map((v) => Number(v.replace(",", ".")));
  expect(Math.min(ESP.a_m[0], ESP.b_m[0])).toBeGreaterThanOrEqual(e[0] - 1e-9);
  expect(Math.max(ESP.a_m[0], ESP.b_m[0])).toBeLessThanOrEqual(e[1] + 1e-9);
});

test("T4 D7: con el corte activo el picking y el snap ignoran lo que queda fuera; con el corte apagado todo vuelve", async ({ page }) => {
  await abrir(page, "linea=FX-L1&v=1&pieza=FX-L1-S01");
  await tab(page, "Corte").click();
  await page.locator("#corte-ajustar").click();
  await expect.poll(async () => (await hook<any>(page, "corte")).planos).toBe(6);
  // dentro: S01 sigue pickeable
  await tecla(page, "Escape"); // con el foco en #lienzo, como lo haría un usuario
  expect((await estado(page)).seleccion).toEqual([]);
  await hook(page, "enfocar", "FX-L1-S01");
  const dentro = await aPantalla(page, await hook<number[]>(page, "centroElemento", "FX-L1-S01"));
  await clicEnLienzo(page, dentro);
  expect((await estado(page)).seleccion).toEqual(["FX-L1-S01"]);
  // fuera: S05 (no está en la caja) no se selecciona
  await hook(page, "enfocar", "FX-L1-S05");
  const fuera = await aPantalla(page, await hook<number[]>(page, "centroElemento", "FX-L1-S05"));
  await clicEnLienzo(page, fuera);
  expect((await estado(page)).seleccion).toEqual([]);
  // snap/medición: un clic sobre la zona recortada no crea medición
  await tecla(page, "M");
  await clicEnLienzo(page, fuera);
  await clicEnLienzo(page, { x: fuera.x + 20, y: fuera.y });
  expect((await hook<any>(page, "mediciones")).lista).toHaveLength(0);
  await tecla(page, "M");
  // apagar: vuelve a pickearse S05 (medir llevó el inspector a Medición: se vuelve a la pestaña Corte)
  await tab(page, "Corte").click();
  await page.locator("#corte-activo").uncheck();
  expect((await hook<any>(page, "corte")).planos).toBe(0);
  await hook(page, "enfocar", "FX-L1-S05");
  const s5 = await aPantalla(page, await hook<number[]>(page, "centroElemento", "FX-L1-S05"));
  await clicEnLienzo(page, s5);
  expect((await estado(page)).seleccion).toEqual(["FX-L1-S05"]);
});

test("T4 negativo: mínimo > máximo se rechaza con mensaje, 0 planos activos y el modelo completo", async ({ page }) => {
  await abrir(page, "linea=FX-L1&v=1&georef=validada");
  await tab(page, "Corte").click();
  await page.locator("#corte-ajustar").click({ force: true }); // sin selección el botón es aria-disabled (como en la cinta): el clic solo explica el motivo
  const vals: Record<string, string> = { e_min_m: "10", e_max_m: "5", n_min_m: "0", n_max_m: "1", el_min_m: "0", el_max_m: "1" };
  for (const k of CLAVES) await campo(page, k).fill(vals[k]);
  await page.locator("#corte-aplicar").click();
  const c = await hook<any>(page, "corte");
  expect(c.activo).toBe(false);
  expect(c.planos).toBe(0);
  expect(c.planosClip.every((n: number) => n === 0)).toBe(true);
  await expect(page.locator("#corte-mensaje")).toContainText("rechazada");
  await expect(page.locator("#corte-mensaje")).toContainText("E:");
  // valor no numérico también se rechaza
  await campo(page, "e_min_m").fill("abc");
  await page.locator("#corte-aplicar").click();
  expect((await hook<any>(page, "corte")).planos).toBe(0);
  await expect(page.locator("#corte-mensaje")).toContainText("rechazada");
  expect(await pickear6(page)).toBe(6);
});

test("T4: Restablecer apaga el corte; con el corte apagado picking 6/6 y medición S01 dentro de ±0,05 mm como en la línea base", async ({ page }) => {
  await abrir(page, "linea=FX-L1&v=1&pieza=FX-L1-S01");
  await tab(page, "Corte").click();
  await page.locator("#corte-ajustar").click();
  expect((await hook<any>(page, "corte")).planos).toBe(6);
  await page.locator("#corte-reset").click();
  const c = await hook<any>(page, "corte");
  expect(c.activo).toBe(false);
  expect(c.planos).toBe(0);
  expect(c.planosClip.every((n: number) => n === 0)).toBe(true);
  expect(await pickear6(page)).toBe(6);
  const m = await medirS01(page);
  expect(m).not.toBeNull();
  const tolM = 0.05 / 1000;
  for (const k of ["L3d_m", "Lh_m", "dE_m", "dN_m", "dZ_m"]) expect(Math.abs(m[k] - ESP[k]), k).toBeLessThanOrEqual(tolM);
});

test("T4: cambiar de versión y volver (modelo en caché) no deja planos huérfanos en los materiales", async ({ page }) => {
  await abrir(page, "linea=FX-L1&v=1&pieza=FX-L1-S01");
  await tab(page, "Corte").click();
  await page.locator("#corte-ajustar").click();
  await hook(page, "cargarVersion", 2);
  await page.waitForFunction(() => (window as any).__jej.estado().version === 2);
  const c = await hook<any>(page, "corte");
  // el corte del modelo v1 no queda pegado a los materiales de v1 en caché
  await hook(page, "cargarVersion", 1);
  await page.waitForFunction(() => (window as any).__jej.estado().version === 1);
  const c1 = await hook<any>(page, "corte");
  expect(c1.planosClip.every((n: number) => n === c1.planos || n === 0)).toBe(true);
  expect(typeof c.activo).toBe("boolean");
});
