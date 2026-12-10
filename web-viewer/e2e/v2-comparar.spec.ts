// Encargo 9 T6: comparación C1 v1↔v2 con color + símbolo + texto, tabla vinculada y rechazo total de JSON inválido.
import { test } from "@playwright/test";
import { abrir, capturaCanvas, estado, expect } from "./util";
import { BASE_RENDER, hook, infoRender, tab, vertice8 } from "./util-v2";

const URL_C1 = "**/comparacion-v1-v2.json";
const comparar = async (page: any) => {
  await tab(page, "Leyenda").click();
  await page.locator("#btn-comparar").click();
  // la comparación se lee por fetch: esperar a que haya resultado (encabezado o error) antes de inspeccionar
  await page.locator("#cmp-encabezado, #cmp-error").first().waitFor();
};
const tok = (page: any, n: string) => hook<string>(page, "colorToken", n);

test("T6: encabezado con tolerancia y fuente, leyenda con símbolos + − Δ ↔ y conteos del oráculo (1/1/3/1/21)", async ({ page }) => {
  await abrir(page);
  await comparar(page);
  await expect(page.locator("#cmp-encabezado")).toHaveText("A: v1 ↔ B: v2 · tolerancia de posición 10 mm (fuente: FIXTURE)");
  await expect(page.locator("#btn-comparar")).toHaveAttribute("aria-pressed", "true");
  const filas = (await page.locator("#cmp-leyenda li").allInnerTexts()).map((t: string) => t.replace(/\s+/g, " ").trim());
  expect(filas).toEqual(["+ agregado n = 1", "− quitado n = 1", "↔ desplazado n = 3", "Δ modificado n = 1", "= sin cambio n = 21"]);
  await expect(page.locator("#cmp-no-demuestra li")).toHaveCount(1);
  await expect(page.locator("#cmp-no-demuestra")).toContainText("no dice nada sobre lo construido");
  await expect(page.locator("#cmp-lado")).toContainText("lado A");
  // la tolerancia FIXTURE se declara como valor a validar, no como dato de ingeniería
  await expect(page.locator("#leyenda")).toContainText("sintético FIXTURE, pendiente de validar");
});

test("T6: color de cada pieza = token de su categoría; la muestra de la leyenda usa el mismo token", async ({ page }) => {
  await abrir(page);
  await comparar(page);
  const caso: Array<[string, string]> = [
    ["FX-L1-SP1", "cmp-quitado"],
    ["FX-L1-S04", "cmp-desplazado"],
    ["FX-L1-V1.CUERPO", "cmp-modificado"],
    ["FX-L1-V1.ACTUADOR", "cmp-modificado"],
    ["FX-L1-S01", "cmp-sin-cambio"],
  ];
  for (const [id, t] of caso) expect(await hook<number[]>(page, "colorDePieza", id), id).toEqual(vertice8(await tok(page, t)));
  // las 5 categorías tienen un color distinto entre sí
  const hex = await Promise.all(["cmp-agregado", "cmp-quitado", "cmp-desplazado", "cmp-modificado", "cmp-sin-cambio"].map((t) => tok(page, t)));
  expect(new Set(hex).size).toBe(5);
  // geometrías y llamadas de render idénticas a la base (el coloreo no agrega mallas)
  expect(await infoRender(page)).toEqual(BASE_RENDER);
});

test("T6: la tabla enlaza con el 3D: clic en fila selecciona la pieza (válvula = grupo); seleccionar en 3D marca la fila", async ({ page }) => {
  await abrir(page);
  await comparar(page);
  await expect(page.locator("#cmp-tabla tbody tr")).toHaveCount(6); // sin los 21 sin cambio
  await page.locator('[data-fila="FX-L1-V1"]').click();
  expect((await estado(page)).seleccion.sort()).toEqual(["FX-L1-V1.ACTUADOR", "FX-L1-V1.CUERPO"]);
  await expect(page.locator('#cmp-tabla tr[aria-current="true"]')).toHaveCount(1);
  await expect(page.locator('#cmp-tabla tr[aria-current="true"]')).toContainText("FX-L1-V1");
  // SP3 (agregado) no existe en v1: la fila está deshabilitada y lo dice
  await expect(page.locator('[data-fila="FX-L1-SP3"]')).toBeDisabled();
  await expect(page.locator("#cmp-tabla tr", { has: page.locator('[data-fila="FX-L1-SP3"]') })).toContainText("sin pieza 3D");
  await page.locator("#cmp-ver-sin-cambio").check();
  await expect(page.locator("#cmp-tabla tbody tr")).toHaveCount(27);
});

test("T6: «Ver B» carga v2 y ahí el agregado SP3 se colorea con su token; apagar vuelve al color de capa", async ({ page }) => {
  await abrir(page);
  await comparar(page);
  await page.locator('[data-lado="B"]').click();
  await page.waitForFunction(() => (window as any).__jej.estado().version === 2);
  await expect(page.locator("#cmp-lado")).toContainText("lado B");
  expect(await hook<number[]>(page, "colorDePieza", "FX-L1-SP3")).toEqual(vertice8(await tok(page, "cmp-agregado")));
  await page.locator("#btn-comparar").click();
  await expect(page.locator("#btn-comparar")).toHaveAttribute("aria-pressed", "false");
  expect((await hook<any>(page, "coloreo")).activo).toBe(false);
});

test("T6: apagar la comparación devuelve los mismos píxeles que antes de encenderla", async ({ page }) => {
  await abrir(page);
  await tab(page, "Leyenda").click(); // v3 T8: Leyenda en el dock inferior; se abre antes de la línea base (el lienzo cambia de tamaño al abrirlo)
  await page.waitForTimeout(200);
  const antes = await capturaCanvas(page);
  await comparar(page);
  await page.waitForTimeout(200);
  expect((await capturaCanvas(page)).equals(antes)).toBe(false);
  await page.locator("#btn-comparar").click();
  await page.waitForTimeout(200);
  expect((await capturaCanvas(page)).equals(antes)).toBe(true);
  expect(await infoRender(page)).toEqual(BASE_RENDER);
});

async function conMutacion(page: any, mutar: (c: any) => void) {
  await page.route(URL_C1, async (ruta: any) => {
    const r = await ruta.fetch();
    const c = await r.json();
    mutar(c);
    await ruta.fulfill({ response: r, json: c });
  });
}

const NEGATIVOS: Array<[string, (c: any) => void, string]> = [
  ["sin «que_no_demuestra»", (c) => delete c.que_no_demuestra, "que_no_demuestra"],
  ["tolerancia sin fuente", (c) => delete c.tolerancias.c1_tol_pos_mm.fuente, "fuente"],
  ["categoría desconocida en una fila", (c) => (c.resultados[3].categoria = "MOVIDO"), "categoria"],
];
for (const [nombre, mutar, patron] of NEGATIVOS) {
  test(`T6 negativo: ${nombre} → se rechaza entera, error visible y ninguna pieza coloreada`, async ({ page }) => {
    await abrir(page);
    await tab(page, "Leyenda").click(); // v3 T8: dock inferior abierto antes de la línea base
    await page.waitForTimeout(200);
    const antes = await capturaCanvas(page);
    await conMutacion(page, mutar);
    await comparar(page);
    await expect(page.locator("#cmp-error")).toBeVisible();
    await expect(page.locator("#cmp-error")).toHaveAttribute("role", "alert");
    await expect(page.locator("#leyenda")).toContainText(patron);
    await expect(page.locator("#cmp-tabla")).toHaveCount(0);
    expect((await hook<any>(page, "comparacion")).estado).toBe("error");
    expect((await hook<any>(page, "coloreo")).activo).toBe(false);
    await page.waitForTimeout(200);
    expect((await capturaCanvas(page)).equals(antes), "el modelo no cambia de aspecto").toBe(true);
  });
}

test("T6 negativo: respuesta 404 del JSON da error visible sin colorear", async ({ page }) => {
  await abrir(page);
  await page.route(URL_C1, (r: any) => r.fulfill({ status: 404, body: "" }));
  await comparar(page);
  await expect(page.locator("#cmp-error")).toBeVisible();
  await expect(page.locator("#leyenda")).toContainText("no se pudo leer la comparación");
  expect((await hook<any>(page, "coloreo")).activo).toBe(false);
});

test("T6 control: el mismo JSON sin mutar sí se acepta (los negativos no fallan por otra causa)", async ({ page }) => {
  await abrir(page);
  await conMutacion(page, () => {});
  await comparar(page);
  await expect(page.locator("#cmp-error")).toHaveCount(0);
  expect((await hook<any>(page, "comparacion")).estado).toBe("activa");
});
