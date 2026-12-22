// E24b U3: gemelas en coordenadas locales (datos por defecto) de cuatro pruebas que ahora corren con georreferencia validada.
import { readFileSync } from "node:fs";
import { test, type Page } from "@playwright/test";
import { abrir, abrirEstado, aPantalla, clicEn, expect, tecla } from "./util";
import { hook, tab } from "./util-v2";

const ESP = JSON.parse(readFileSync(new URL("../../contracts/fixtures/visor_fx/esperado_medicion_fx.json", import.meta.url), "utf-8"));
const CAMPOS = ["e_min_m", "e_max_m", "n_min_m", "n_max_m", "el_min_m", "el_max_m"];
const ORIGEN = [300000, 300000, 6000000, 6000000, 100, 100];

const caja = async (page: Page) => {
  await tab(page, "Corte").click();
  await expect(page.locator("#corte-e_min_m")).toHaveValue(/\d,\d{3}$/);
  return Promise.all(CAMPOS.map(async (k) => Number((await page.locator(`#corte-${k}`).inputValue()).replace(",", "."))));
};

test("gemela de corte-panel: la caja local es la validada menos el origen del marco, y «-10,5» se acepta", async ({ page }) => {
  await abrir(page, "linea=FX-L1&v=1&georef=validada");
  const validada = await caja(page);
  await abrir(page);
  const local = await caja(page);
  local.forEach((v, i) => expect(v, CAMPOS[i]).toBeCloseTo(validada[i] - ORIGEN[i], 3));
  await page.locator("#corte-e_min_m").fill("-10,5");
  await page.locator("#corte-aplicar").click();
  await expect(page.locator("#corte-mensaje")).toHaveText("");
  await expect(page.locator("#corte-e_min_m")).toHaveValue("-10,500");
});

test("gemela de v2-corte: mínimo > máximo se rechaza nombrando «x:», con 0 planos", async ({ page }) => {
  await abrir(page);
  await tab(page, "Corte").click();
  await page.locator("#corte-ajustar").click({ force: true });
  const vals: Record<string, string> = { e_min_m: "10", e_max_m: "5", n_min_m: "0", n_max_m: "1", el_min_m: "0", el_max_m: "1" };
  for (const k of CAMPOS) await page.locator(`#corte-${k}`).fill(vals[k]);
  await page.locator("#corte-aplicar").click();
  await expect(page.locator("#corte-mensaje")).toContainText("x:");
  await expect(page.locator("#corte-mensaje")).not.toContainText("E:");
  expect((await hook<any>(page, "corte")).planos).toBe(0);
});

test("gemela de v2-medicion: el portapapeles es el textarea, en x/y/z locales", async ({ page, context }) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await abrir(page);
  await hook(page, "enfocar", "FX-L1-S01");
  await tecla(page, "M");
  await clicEn(page, ESP.a_m); // aPantalla usa el marco del modelo
  await clicEn(page, ESP.b_m);
  await tab(page, "Medición").click();
  const texto = await page.locator("#med-texto").inputValue();
  expect(texto).toContain("x/y/z locales");
  expect(texto).toContain("L3D=10.000 m");
  expect(texto).toContain("pend=-1.00 %");
  expect(texto).not.toMatch(/\bd?E[ =]/);
  expect(texto).not.toMatch(/\bd?N[ =]/);
  await page.locator("#med-copiar").click();
  await expect(page.locator("#med-estado")).toContainText("Copiadas 1 mediciones");
  expect((await page.evaluate(() => navigator.clipboard.readText())).replace(/\r\n/g, "\n")).toBe(texto);
});

test("gemela de v2-color: clases de la cota en z local", async ({ page }) => {
  await abrir(page);
  await tab(page, "Leyenda").click();
  await page.locator("#sel-atributo").selectOption("cota_eje_m");
  const filas = (await page.locator("#leyenda-clases li").allInnerTexts()).map((t) => t.replace(/\s+/g, " ").trim());
  expect(filas).toEqual(["-0.95 a -0.75 m n = 3", "-0.65 a -0.55 m n = 3", "-0.45 a -0.375 m n = 2", "-0.325 a -0.25 m n = 3", "-0.15 a -0.05 m n = 2", "sin dato n = 5"]);
});

test("ayuda y primer punto del boceto en local: x y z y @x y z", async ({ page }) => {
  await abrir(page);
  await tecla(page, "?");
  const ayuda = page.locator("#ayuda");
  await expect(ayuda).toContainText("dx dy dz");
  await expect(ayuda).toContainText("@x y z");
  await expect(ayuda).not.toContainText("dE dN dZ");
  await expect(ayuda).not.toContainText("E N EL");
  await page.keyboard.press("Escape");
  await tecla(page, "d");
  expect(await hook<string>(page, "aplicarEntrada", "0 0 0")).toBe("El primer punto debe ser absoluto (@x y z) o un clic");
  await expect(page.locator("#boceto-ruta")).toHaveText(/^—/);
  expect(await hook<string>(page, "aplicarEntrada", "@0 0 0")).toBe("");
  await expect(page.locator("#boceto-ruta")).toContainText("1 punto(s)");
});

test("control negativo: con georreferencia validada la ayuda conserva E N EL", async ({ page }) => {
  await abrir(page, "linea=FX-L1&v=1&georef=validada");
  await tecla(page, "?");
  await expect(page.locator("#ayuda")).toContainText("dE dN dZ");
  await expect(page.locator("#ayuda")).toContainText("E N EL");
});

const RECHAZO = "Entrada inválida: en coordenadas locales, un punto absoluto se escribe con @ (@x y z). Las coordenadas E N EL no se convierten.";
const enviar = async (page: Page, texto: string) => {
  await page.locator("#entrada-num").fill(texto);
  await page.locator("#entrada-num").press("Enter");
};
const errores = async (page: Page) => (await page.evaluate(() => (window as any).__jej.mensajes().lista)).filter((m: any) => m.nivel === "error").length;

test("M4 local: E N EL sin @ se rechaza sin agregar ni convertir; @x y z e incrementos funcionan", async ({ page }) => {
  await abrir(page);
  await tecla(page, "d");
  const ruta = page.locator("#boceto-ruta");
  await enviar(page, "1 2 3"); // terna pequeña como primer punto: el rechazo de siempre
  await expect(page.locator("#msg-boceto")).toHaveText("El primer punto debe ser absoluto (@x y z) o un clic");
  await expect(ruta).toHaveText(/^—/);
  const antes = await errores(page);
  await enviar(page, "300000 6000000 100");
  await expect(page.locator("#msg-boceto")).toHaveText(RECHAZO);
  await expect(ruta).toHaveText(/^—/);
  await expect(page.locator("#entrada-num")).toHaveValue("300000 6000000 100");
  expect(await errores(page)).toBe(antes + 1);
  await enviar(page, "@0 0 0");
  await expect(ruta).toContainText("1 punto(s)");
  await enviar(page, "300000 6000000 100");
  await expect(page.locator("#msg-boceto")).toHaveText(RECHAZO);
  await expect(ruta).toContainText("1 punto(s)");
  await enviar(page, "1 2 3");
  await expect(ruta).toContainText("2 punto(s)");
  await enviar(page, "@5 6 7");
  await expect(ruta).toContainText("3 punto(s)");
  await page.locator("#lienzo").focus();
  await page.keyboard.press("Enter");
  const puntos = (await hook<any>(page, "boceto")).elementos[0].puntos as number[][];
  expect(puntos).toHaveLength(3);
  [[0, 0, 0], [1, 2, 3], [5, 6, 7]].forEach((p, i) => p.forEach((v, k) => expect(Math.abs(puntos[i][k] - v)).toBeLessThanOrEqual(0.001)));
});

for (const [nombre, texto, abrirlo] of [
  ["georreferencia validada", "300000 6000000 100", (page: Page) => abrir(page, "linea=FX-L1&v=1&georef=validada")],
  ["VINCULADO", "248641,745 6000689,619 100,25", (page: Page) => abrirEstado(page, "VINCULADO")],
] as const) {
  test(`M4 control negativo: en ${nombre} la terna sin @ sigue siendo absoluta`, async ({ page }) => {
    await abrirlo(page);
    await tecla(page, "d");
    expect(await hook<string>(page, "aplicarEntrada", texto)).toBe("");
    await expect(page.locator("#boceto-ruta")).toContainText("1 punto(s)");
  });
}
