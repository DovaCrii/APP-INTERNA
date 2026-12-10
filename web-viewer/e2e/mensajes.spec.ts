// Visor v3 D-12 (ficha 7b): pestaña «Mensajes (n)» en el dock inferior: registro en memoria, columnas, filtro, conteo, copiar, limpiar, vacío exacto,
// región aria-live que anuncia solo errores y advertencias. Solo datos sintéticos FIXTURE.
import AxeBuilder from "@axe-core/playwright";
import { test, type Page } from "@playwright/test";
import { abrir, expect } from "./util";

const tab = (page: Page) => page.locator("#tab-mensajes");
const abrirPanel = async (page: Page) => {
  await tab(page).click(); // la pestaña abre el dock plegado
  await expect(page.locator("#mensajes")).toBeVisible();
};

test("D-12: con un layout guardado inválido aparece 1 advertencia de Diseño y la pestaña dice «Mensajes (1)»", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("jej.layout/1", "{no es json"));
  await abrir(page);
  const lista = await page.evaluate(() => (window as any).__jej.mensajes().lista);
  expect(lista.filter((m: any) => m.origen === "Diseño")).toHaveLength(1);
  expect(lista.find((m: any) => m.origen === "Diseño")).toMatchObject({ nivel: "aviso", texto: "La disposición guardada no era válida; se restableció la disposición por defecto." });
  // además de la advertencia de georreferencia (FIXTURE no validada)
  await expect(tab(page)).toHaveText("Mensajes (2)");
});

test("D-12 negativo: con el layout válido (o ausente) no hay advertencia de Diseño", async ({ page }) => {
  await abrir(page);
  const lista = await page.evaluate(() => (window as any).__jej.mensajes().lista);
  expect(lista.filter((m: any) => m.origen === "Diseño")).toHaveLength(0);
  await expect(tab(page)).toHaveText("Mensajes (1)"); // solo la georreferencia NO validada
});

test("D-12: columnas Hora · Nivel (ícono + palabra) · Origen · Mensaje, conteo «n de N» y filtro por nivel", async ({ page }) => {
  await abrir(page);
  await abrirPanel(page);
  expect(await page.locator("#mensajes-tabla thead th").allInnerTexts()).toEqual(["Hora", "Nivel", "Origen", "Mensaje"]);
  const fila = page.locator("#mensajes-tabla tbody tr").first();
  await expect(fila.locator("td").first()).toHaveText(/^\d{2}:\d{2}:\d{2}$/);
  await expect(page.locator("#mensajes-tabla tbody tr", { hasText: "Georreferencia NO validada: E, N y EL provienen del archivo de georreferencia del modelo y no han sido validadas." })).toHaveCount(1);
  await expect(page.locator('#mensajes-tabla tr[data-nivel="info"] svg')).not.toHaveCount(0);
  await expect(page.locator('#mensajes-tabla tr[data-nivel="info"] td').nth(1)).toContainText("Información");
  await expect(page.locator("#mensajes-conteo")).toHaveText(/^2 de 2 mensajes$/);
  await page.locator("#mensajes-filtro").selectOption("aviso");
  await expect(page.locator("#mensajes-conteo")).toHaveText("1 de 2 mensajes");
  await page.locator("#mensajes-filtro").selectOption("error");
  await expect(page.locator("#mensajes-conteo")).toHaveText("0 de 2 mensajes");
  expect(await page.locator("#mensajes-filtro option").allInnerTexts()).toEqual(["Todos", "Errores", "Advertencias", "Información"]);
});

test("D-12: Limpiar deja el texto exacto «Sin mensajes en esta sesión.» y el contador en 0", async ({ page }) => {
  await abrir(page);
  await abrirPanel(page);
  await page.locator("#mensajes-limpiar").click();
  await expect(page.locator("#mensajes-vacio")).toHaveText("Sin mensajes en esta sesión.");
  await expect(tab(page)).toHaveText("Mensajes (0)");
  await expect(page.locator("#mensajes-conteo")).toHaveText("0 de 0 mensajes");
});

test("D-12: errores nuevos suben el contador mientras la pestaña no está a la vista y se leen al abrirla", async ({ page }) => {
  await abrir(page);
  await page.evaluate(() => (window as any).__jej.registrarMensaje("error", "Prueba", "falla uno"));
  await page.evaluate(() => (window as any).__jej.registrarMensaje("info", "Prueba", "solo información"));
  await expect(tab(page)).toHaveText("Mensajes (2)"); // georreferencia + error; la información no cuenta
  await abrirPanel(page);
  await expect(tab(page)).toHaveText("Mensajes (0)");
  // con la pestaña a la vista un error nuevo se lee al instante
  await page.evaluate(() => (window as any).__jej.registrarMensaje("error", "Prueba", "falla dos"));
  await expect(tab(page)).toHaveText("Mensajes (0)");
});

test("D-12: la región aria-live anuncia errores y advertencias, no información, y nunca más de una vez por segundo", async ({ page }) => {
  await abrir(page);
  await page.waitForTimeout(1200);
  const vivo = page.locator("#mensajes-vivo");
  await expect(vivo).toHaveAttribute("aria-live", "polite");
  await page.evaluate(() => (window as any).__jej.registrarMensaje("info", "Prueba", "no se anuncia"));
  await page.waitForTimeout(1200);
  await expect(vivo).not.toContainText("no se anuncia");
  const t0 = await page.evaluate(
    () =>
      new Promise<number[]>((res) => {
        const el = document.getElementById("mensajes-vivo")!;
        const marcas: number[] = [];
        new MutationObserver(() => marcas.push(performance.now())).observe(el, { childList: true, characterData: true, subtree: true });
        for (let i = 0; i < 5; i++) (window as any).__jej.registrarMensaje("error", "Prueba", `ráfaga ${i}`);
        setTimeout(() => res(marcas), 2600);
      }),
  );
  expect(t0.length).toBeGreaterThanOrEqual(1);
  for (let i = 1; i < t0.length; i++) expect(t0[i] - t0[i - 1]).toBeGreaterThanOrEqual(900);
  await expect(vivo).toContainText("Error: ráfaga");
});

test("D-12: «Copiar mensajes» copia el texto visible y el panel pasa axe sin violaciones", async ({ page, context }) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await abrir(page);
  await abrirPanel(page);
  await page.locator("#mensajes-filtro").selectOption("aviso");
  await page.locator("#mensajes-copiar").click();
  const copiado = await page.evaluate(() => navigator.clipboard.readText());
  expect(copiado).toMatch(/^\d{2}:\d{2}:\d{2} · Advertencia · Georreferencia · Georreferencia NO validada/);
  expect(copiado.split("\n")).toHaveLength(1);
  const r = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"]).exclude("#lienzo").exclude("#viewcube").analyze();
  expect(r.violations.map((v) => v.id)).toEqual([]);
});
