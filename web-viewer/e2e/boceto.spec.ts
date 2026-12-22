import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import Ajv2020 from "ajv/dist/2020.js";
import addFormats from "ajv-formats";
import { test } from "@playwright/test";
import { abrir, aPantalla, expect, tecla } from "./util";

const RAIZ = resolve(import.meta.dirname, "../..");
const ESP = JSON.parse(readFileSync(resolve(RAIZ, "contracts/fixtures/visor_fx/esperado_boceto_fx.json"), "utf-8"));
const leer = (n: string) => JSON.parse(readFileSync(resolve(RAIZ, "contracts/schemas", n), "utf-8"));

function validador() {
  const ajv = new Ajv2020({ strict: false, allErrors: true });
  addFormats(ajv);
  ajv.addSchema(leer("common-1.schema.json"));
  return ajv.compile(leer("sketch-1.schema.json"));
}

const cursor = (page: any, p: number[]) => page.evaluate((q: number[]) => (window as any).__jej.fijarCursorBoceto(q), p);

async function entrada(page: any, texto: string) {
  await page.locator("#entrada-num").fill(texto);
  await page.locator("#entrada-num").press("Enter");
}

test("F-2.7-boceto A11: ruta de 3 puntos (snap al vértice + «10» + «-1%») valida sketch/1 y coincide con el oráculo", async ({ page }) => {
  await abrir(page, "linea=FX-L1&v=1&georef=validada");
  await tecla(page, "d");
  expect((await page.evaluate(() => (window as any).__jej.estado())).modo).toBe("boceto");
  await expect(page.locator("#boceto")).toContainText("Boceto 3D");
  // 1) clic sobre el vértice N01 (snap)
  const p0 = await aPantalla(page, ESP.puntos[0]);
  await page.mouse.move(p0.x + 2, p0.y + 2);
  await page.mouse.click(p0.x, p0.y);
  await page.waitForTimeout(150);
  await expect(page.locator("#boceto")).toContainText("1 punto(s)");
  // 2) entrada «10» con el cursor hacia +E
  await cursor(page, [300030.0, 6000000.0, 100.0]);
  await page.locator("#lienzo").focus();
  await page.keyboard.press("Tab");
  await entrada(page, "10");
  await expect(page.locator("#boceto")).toContainText("2 punto(s)");
  // 3) entrada «-1%» con el cursor a 10 m al este del último punto
  await cursor(page, [300020.0, 6000000.0, 100.0]);
  await entrada(page, "-1%");
  await expect(page.locator("#boceto")).toContainText("3 punto(s)");
  // Enter en el lienzo cierra la ruta
  await page.locator("#lienzo").focus();
  await page.keyboard.press("Enter");
  await expect(page.locator("#lista-boceto li")).toHaveCount(1);

  const j = await page.evaluate(() => (window as any).__jej.boceto());
  const validar = validador();
  expect(validar(j), JSON.stringify(validar.errors)).toBe(true);
  const r = j.elementos[0];
  expect(r.tipo).toBe("Ruta");
  expect(r.diametro_mm).toBe(ESP.diametro_mm);
  expect(r.puntos).toHaveLength(3);
  for (let i = 0; i < 3; i++) for (let k = 0; k < 3; k++) {
    expect(Math.abs(r.puntos[i][k] - ESP.puntos[i][k]) * 1000, `p${i}[${k}]`).toBeLessThanOrEqual(ESP.tolerancia_punto_mm);
  }
  expect(r.tramos).toHaveLength(2);
  for (let i = 0; i < 2; i++) for (const k of ["L_m", "horiz_m", "dZ_m", "pend_pct"]) {
    expect(Math.abs(r.tramos[i][k] - ESP.tramos[i][k]), `tramo${i}.${k}`).toBeLessThanOrEqual(0.001);
  }
  expect(r.piezas).toHaveLength(r.puntos.length);
  expect(r.snap).toHaveLength(r.puntos.length);
  expect(r.snap[0]).toBe("vértice");
  expect(r.piezas[0]).toBe("FX-L1-S01");
  expect(r.snap[1]).toBe("plano de trabajo");
  expect(j.coordenadas).toBe("UTM [E, N, EL] en m");
  expect(j._jej.estado_georreferencia).toBe("EPSG_VALIDADO");
  expect(j._jej.modelo_version).toBe(1);
  expect(j.modelo).toBe("fx-l1-v1");
});

test("F-2.7-boceto: Backspace deshace el último punto, Esc cancela y Enter con 1 punto no cierra", async ({ page }) => {
  await abrir(page);
  await tecla(page, "d");
  await page.evaluate(() => (window as any).__jej.aplicarEntrada("300000 6000000 100")); // primer punto absoluto
  await expect(page.locator("#boceto")).toContainText("1 punto(s)");
  await page.evaluate(() => (window as any).__jej.fijarCursorBoceto([300010, 6000000, 100]));
  await page.evaluate(() => (window as any).__jej.aplicarEntrada("5"));
  await expect(page.locator("#boceto")).toContainText("2 punto(s)");
  await page.locator("#lienzo").focus();
  await page.keyboard.press("Backspace");
  await expect(page.locator("#boceto")).toContainText("1 punto(s)");
  await page.keyboard.press("Enter");
  await expect(page.locator("#msg-boceto")).toContainText("al menos 2 puntos");
  await page.keyboard.press("Escape");
  await expect(page.locator("#boceto-ruta")).toHaveText(/^—/);
  expect((await page.evaluate(() => (window as any).__jej.boceto())).elementos).toHaveLength(0);
});

test("F-2.7-entrada-numerica: una entrada inválida muestra un mensaje y no agrega puntos", async ({ page }) => {
  await abrir(page);
  await tecla(page, "d");
  await page.locator("#lienzo").focus();
  await page.keyboard.press("Tab");
  await entrada(page, "abc");
  await expect(page.locator("#msg-boceto")).toContainText("Entrada inválida");
  await expect(page.locator("#boceto-ruta")).toHaveText(/^—/);
});

test("F-2.7-persistencia: el boceto se conserva por línea al recargar (localStorage)", async ({ page }) => {
  await abrir(page);
  await tecla(page, "d");
  await page.evaluate(() => (window as any).__jej.aplicarEntrada("300000 6000000 100"));
  await page.evaluate(() => (window as any).__jej.fijarCursorBoceto([300010, 6000000, 100]));
  await page.evaluate(() => (window as any).__jej.aplicarEntrada("5"));
  await page.locator("#lienzo").focus();
  await page.keyboard.press("Enter");
  expect((await page.evaluate(() => (window as any).__jej.boceto())).elementos).toHaveLength(1);
  await page.reload();
  await page.waitForFunction(() => (window as any).__jej?.listo === true);
  expect((await page.evaluate(() => (window as any).__jej.boceto())).elementos).toHaveLength(1);
});

test("F-2.7-restricciones: la restricción E y el plano H se pueden activar con el teclado", async ({ page }) => {
  await abrir(page);
  await tecla(page, "d");
  await page.keyboard.press("e");
  await expect(page.locator('#boceto button[data-bt="rest-E"]')).toHaveAttribute("aria-pressed", "true");
  await page.keyboard.press("h");
  await expect(page.locator('#barra-cad [data-cmd="plano-h"]')).toHaveAttribute("aria-pressed", "true"); // D-14: los planos viven solo en la cinta
  await page.keyboard.press("o");
  await expect(page.locator('#boceto button[data-bt="rest-orto"]')).toHaveAttribute("aria-pressed", "true");
});
