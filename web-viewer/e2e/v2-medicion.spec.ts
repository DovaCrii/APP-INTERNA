// Encargo 9 T5: mediciones múltiples M1..Mn con rótulo en el lienzo, borrado individual y copia en formato técnico.
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { test } from "@playwright/test";
import { abrir, aPantalla, expect, tecla } from "./util";
import { hook } from "./util-v2";

const ESP = JSON.parse(readFileSync(resolve(import.meta.dirname, "../../contracts/fixtures/visor_fx/esperado_medicion_fx.json"), "utf-8"));

async function dosPuntos(page: any, p: number[], q: number[]) {
  const a = await aPantalla(page, p);
  const b = await aPantalla(page, q);
  await page.mouse.click(a.x, a.y);
  await page.mouse.click(b.x, b.y);
}

test("T5: dos mediciones quedan en la lista como M1 y M2, con rótulo en el lienzo y la última destacada", async ({ page }) => {
  await abrir(page);
  await hook(page, "enfocar", "FX-L1-S01");
  await tecla(page, "M");
  await dosPuntos(page, ESP.a_m, ESP.b_m);
  await dosPuntos(page, ESP.b_m, ESP.a_m);
  const r = await hook<any>(page, "mediciones");
  expect(r.lista).toHaveLength(2);
  await expect(page.locator("#lista-mediciones tbody tr")).toHaveCount(2);
  expect(await page.locator("#lista-mediciones tbody tr td:first-child").allInnerTexts()).toEqual(["M1", "M2"]);
  await expect(page.locator("#rotulos .rotulo-med")).toHaveCount(2);
  await expect(page.locator('#rotulos [data-rotulo="1"]')).toHaveText("M1 · 10.000 m");
  await expect(page.locator('#rotulos [data-rotulo="2"]')).toHaveText("M2 · 10.000 m");
  await expect(page.locator("#medicion h3").first()).toContainText("M2");
  // M2 es la inversa de M1
  expect(Math.abs(r.lista[1].dZ_m + r.lista[0].dZ_m)).toBeLessThan(1e-9);
});

test("T5: borrar M1 deja M1 (la que era M2) y quita su rótulo; «Borrar todas» vacía lista, rótulos y texto", async ({ page }) => {
  await abrir(page);
  await hook(page, "enfocar", "FX-L1-S01");
  await tecla(page, "M");
  await dosPuntos(page, ESP.a_m, ESP.b_m);
  await dosPuntos(page, ESP.b_m, ESP.a_m);
  await page.locator('[data-borrar-med="1"]').click();
  const r = await hook<any>(page, "mediciones");
  expect(r.lista).toHaveLength(1);
  expect(r.lista[0].dZ_m).toBeCloseTo(-ESP.dZ_m, 9); // sobrevive la inversa
  await expect(page.locator("#rotulos .rotulo-med")).toHaveCount(1);
  await page.locator("#med-borrar-todas").click();
  expect((await hook<any>(page, "mediciones")).lista).toHaveLength(0);
  await expect(page.locator("#rotulos .rotulo-med")).toHaveCount(0);
  await expect(page.locator("#medicion")).toContainText("Sin medición");
});

test("T5: el texto técnico es el que sale en el textarea y en el portapapeles (E/N/EL en m, pendiente en %)", async ({ page, context }) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await abrir(page);
  await hook(page, "enfocar", "FX-L1-S01");
  await tecla(page, "M");
  await dosPuntos(page, ESP.a_m, ESP.b_m);
  const texto = (await hook<any>(page, "mediciones")).texto as string;
  expect(texto).toContain("M1: L3D=10.000 m");
  expect(texto).toContain("pend=-1.00 %");
  expect(await page.locator("#med-texto").inputValue()).toBe(texto);
  await page.locator("#med-copiar").click();
  await expect(page.locator("#med-estado")).toContainText("Copiadas 1 mediciones");
  // el portapapeles de Windows convierte los saltos de línea en CRLF
  expect((await page.evaluate(() => navigator.clipboard.readText())).replace(/\r\n/g, "\n")).toBe(texto);
});

test("T5 negativo: sin permiso de portapapeles el mensaje lo dice y el texto sigue disponible para copiar a mano", async ({ page }) => {
  await abrir(page);
  await page.evaluate(() => Object.defineProperty(navigator, "clipboard", { value: undefined, configurable: true }));
  await hook(page, "enfocar", "FX-L1-S01");
  await tecla(page, "M");
  await dosPuntos(page, ESP.a_m, ESP.b_m);
  await page.locator("#med-copiar").click();
  await expect(page.locator("#med-estado")).toContainText("No se pudo copiar");
  expect(await page.locator("#med-texto").inputValue()).toContain("M1:");
});

test("T5: el color de la línea de medición sale del token --escena-medicion (no de un literal)", async ({ page }) => {
  await abrir(page);
  expect(await hook<string>(page, "colorToken", "escena-medicion")).toBe("ff8a00");
  await page.evaluate(() => document.documentElement.style.setProperty("--escena-medicion", "#123456"));
  expect(await hook<string>(page, "colorToken", "escena-medicion")).toBe("123456");
});
