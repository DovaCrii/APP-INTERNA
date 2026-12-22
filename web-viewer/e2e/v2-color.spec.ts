// Encargo 9 T3: coloreo por atributo (color Uint8 por vértice sobre la malla fusionada) y leyenda de texto.
import { test } from "@playwright/test";
import { abrir, capturaCanvas, expect } from "./util";
import { BASE_RENDER, hook, infoRender, tab, vertice8 } from "./util-v2";

const elegir = async (page: any, v: string) => {
  await tab(page, "Leyenda").click();
  await page.locator("#sel-atributo").selectOption(v);
};
const clases = (page: any): Promise<string[]> => page.locator("#leyenda-clases li").allInnerTexts();

test("T3: cota del eje → 5 clases por cuantiles de los datos + «sin dato», con rango, unidad y conteo", async ({ page }) => {
  await abrir(page, "linea=FX-L1&v=1&georef=validada");
  await elegir(page, "cota_eje_m");
  const filas = (await clases(page)).map((t) => t.replace(/\s+/g, " ").trim());
  expect(filas).toEqual([
    "99.05 a 99.25 m n = 3",
    "99.35 a 99.45 m n = 3", // oráculo de test/coloreo.test.ts: 99.35, 99.4, 99.45
    "99.55 a 99.625 m n = 2",
    "99.675 a 99.75 m n = 3",
    "99.85 a 99.95 m n = 2",
    "sin dato n = 5",
  ]);
  await expect(page.locator("#leyenda-estado")).toContainText("cuantiles de los datos visibles");
  const k = await hook<any>(page, "coloreo");
  expect(k.activo).toBe(true);
  expect(k.clasif.tipo).toBe("numerica");
  expect(k.clasif.clases.reduce((s: number, c: any) => s + c.n, 0) + k.clasif.sinDato).toBe(18);
});

test("T3: el color de cada pieza es el del token de su clase (y «sin dato» el de --cat-sin-dato); la muestra de la leyenda usa el mismo token", async ({ page }) => {
  await abrir(page);
  await elegir(page, "cota_eje_m");
  const tok = (n: string) => hook<string>(page, "colorToken", n);
  const caso: Array<[string, string]> = [
    ["FX-L1-S01", "cat-5"], // 99.95 → clase más alta (5.ª)
    ["FX-L1-S11", "cat-1"], // 99.05 → clase más baja
    ["FX-L1-SP1", "cat-4"], // 99.70 → 4.ª
    ["FX-L1-N04.CODO", "cat-sin-dato"],
    ["FX-L1-TERRENO", "cat-sin-dato"],
  ];
  for (const [id, t] of caso) expect(await hook<number[]>(page, "colorDePieza", id), id).toEqual(vertice8(await tok(t)));
  // muestras de la leyenda: fondo = var(--cat-n) resuelto
  const muestras = await page.locator("#leyenda-clases .muestra").evaluateAll((l: Element[]) => l.map((x: Element) => getComputedStyle(x).backgroundColor));
  const esperado = await page.evaluate(() => ["cat-1", "cat-2", "cat-3", "cat-4", "cat-5", "cat-sin-dato"].map((n) => {
    const d = document.createElement("i");
    d.style.background = `var(--${n})`;
    document.body.append(d);
    const c = getComputedStyle(d).backgroundColor;
    d.remove();
    return c;
  }));
  expect(muestras).toEqual(esperado);
});

test("T3: categórico (tipo) y cambio de capas visibles recalculan la leyenda desde los datos visibles", async ({ page }) => {
  await abrir(page);
  await elegir(page, "tipo");
  const t = (await clases(page)).map((x) => x.replace(/\s+/g, " ").trim());
  expect(t).toEqual(["TUBO n = 11", "CODO n = 2", "SOPORTE n = 2", "TERRENO n = 1", "VALVULA_ACTUADOR n = 1", "VALVULA_CUERPO n = 1", "sin dato n = 0"]);
  await page.getByRole("tab", { name: "Capas" }).click();
  await page.locator('#capas input[data-capa="soporte"]').uncheck();
  await tab(page, "Leyenda").click();
  const t2 = (await clases(page)).map((x) => x.replace(/\s+/g, " ").trim());
  expect(t2).toContain("TUBO n = 11");
  expect(t2.some((x) => x.startsWith("SOPORTE"))).toBe(false);
  await expect(page.locator("#leyenda-estado + ul + p, #leyenda-clases ~ p.nota")).toContainText("16 elementos visibles");
});

test("T3 negativo: un atributo inexistente deja todo «sin dato»", async ({ page }) => {
  await abrir(page);
  await tab(page, "Leyenda").click();
  await hook(page, "colorearPor", "atributo_que_no_existe");
  const t = (await clases(page)).map((x) => x.replace(/\s+/g, " ").trim());
  expect(t).toEqual(["sin dato n = 18"]);
  await expect(page.locator("#leyenda-estado")).toContainText("no existe");
  const cat = vertice8(await hook<string>(page, "colorToken", "cat-sin-dato"));
  for (const id of ["FX-L1-S01", "FX-L1-SP2", "FX-L1-TERRENO", "FX-L1-V1.CUERPO"]) expect(await hook<number[]>(page, "colorDePieza", id), id).toEqual(cat);
});

test("T3: apagar el coloreo vuelve exactamente al color de capa, a las geometrías base y a los mismos píxeles", async ({ page }) => {
  await abrir(page);
  await tab(page, "Leyenda").click(); // v3 T8: la Leyenda vive en el dock inferior; se abre ANTES de la línea base para que el lienzo no cambie de tamaño entre capturas
  await page.waitForTimeout(200);
  const antesCapas = (await hook<any>(page, "coloreo")).capas;
  const antesPng = await capturaCanvas(page);
  expect(await infoRender(page)).toEqual(BASE_RENDER);
  await elegir(page, "cota_eje_m");
  await page.waitForTimeout(200);
  const coloreada = await capturaCanvas(page);
  expect(coloreada.equals(antesPng), "coloreado debe verse distinto").toBe(false);
  const durante = await infoRender(page);
  expect(durante.geometries).toBe(BASE_RENDER.geometries); // sin sobremallas ni geometrías nuevas
  expect(durante.calls).toBe(BASE_RENDER.calls);
  expect(durante.triangles).toBe(BASE_RENDER.triangles);
  expect((await hook<any>(page, "coloreo")).capas.hdpe.vertexColors).toBe(true);
  await page.locator("#sel-atributo").selectOption("");
  await page.waitForTimeout(200);
  const k = await hook<any>(page, "coloreo");
  expect(k.activo).toBe(false);
  expect(k.capas).toEqual(antesCapas); // color hexadecimal y vertexColors por capa, idénticos
  expect(await infoRender(page)).toEqual(BASE_RENDER);
  expect((await capturaCanvas(page)).equals(antesPng)).toBe(true);
  await expect(page.locator("#leyenda-estado")).toContainText("Sin coloreo");
});

test("T3: cambiar de versión con coloreo activo no deja el modelo en caché coloreado al volver a apagarlo", async ({ page }) => {
  await abrir(page);
  const base = (await hook<any>(page, "coloreo")).capas;
  await elegir(page, "tipo");
  await hook(page, "cargarVersion", 2);
  expect((await hook<any>(page, "estado")).version).toBe(2);
  expect((await hook<any>(page, "coloreo")).activo).toBe(true); // la selección de atributo sigue en la v2
  await page.locator("#sel-atributo").selectOption("");
  await hook(page, "cargarVersion", 1); // v1 viene del caché
  expect((await hook<any>(page, "coloreo")).capas).toEqual(base);
});
