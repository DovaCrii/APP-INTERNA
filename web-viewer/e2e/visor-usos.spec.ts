// Mejoras de uso V2: medir, orden de Esc, identificador y caja de corte. Paquetes sintéticos.
import { expect, test, type Page } from "@playwright/test";
import { GUIDS, servirPaquete } from "./util-paquete";

async function abrir(page: Page, tipo: "NUBE" | "IFC") {
  await servirPaquete(page, tipo);
  await page.goto("/visor.html?paquete=fx");
  await expect(page.locator("#visor")).toHaveAttribute("data-cargando", "false", { timeout: 30_000 });
}

test("Medidas: abrir no enciende; botón, barra y tecla M coinciden; Esc en orden", async ({ page }) => {
  await abrir(page, "IFC");
  const riel = page.locator("#riel");
  await riel.getByRole("button", { name: "Elementos" }).click();
  await page.getByLabel("Buscar elemento").fill(GUIDS[0]);
  await page.getByLabel("Buscar elemento").press("Enter");
  const barra = page.locator("#btn-medir");
  const primario = page.locator("#sec-1 button.principal");
  await riel.getByRole("button", { name: "Resultados" }).click();
  await expect(barra).toHaveAttribute("aria-pressed", "false");
  await expect(primario).toHaveText("Iniciar medición");
  await primario.click();
  await expect(page.locator("#lienzo")).toBeFocused();
  await expect(barra).toHaveAttribute("aria-pressed", "true");
  await expect(primario).toHaveText("Terminar medición");
  await expect(page.getByText("Haga clic en el primer punto")).toBeVisible();
  await page.evaluate(() => {
    const v = (window as any).__visorDatos;
    v.mediciones.agregar({ mundo: v.nav.pos.clone().set(0, 0, 0), local: [0, 0, 0] });
  });
  await page.keyboard.press("Escape"); // el punto pendiente
  await expect(barra).toHaveAttribute("aria-pressed", "true");
  await page.keyboard.press("Escape"); // Medir
  await expect(barra).toHaveAttribute("aria-pressed", "false");
  await expect(primario).toHaveText("Iniciar medición");
  await expect(page.locator("#ficha")).toContainText(GUIDS[0]);
  await page.keyboard.press("Escape"); // la selección
  await expect(page.locator("#ficha")).toBeHidden();
  await page.keyboard.press("m");
  await expect(primario).toHaveText("Terminar medición");
});

test("GlobalId en una línea a 360 px y copia idéntica", async ({ page, context }) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await page.setViewportSize({ width: 360, height: 720 });
  await abrir(page, "IFC");
  await page.getByRole("button", { name: "Panel" }).click();
  await page.getByLabel("Buscar elemento").fill(GUIDS[0]);
  await page.getByLabel("Buscar elemento").press("Enter");
  const guid = page.locator(".guid .mono");
  await expect(guid).toHaveText(GUIDS[0]);
  expect((await guid.boundingBox())!.height).toBeLessThan(30);
  expect(await page.locator("#secciones").evaluate((e) => e.scrollWidth - e.clientWidth)).toBeLessThanOrEqual(0);
  await page.getByRole("button", { name: "Copiar identificador" }).click();
  await expect(page.locator(".guid")).toContainText("Copiado.");
  const copiado = await page.evaluate(() => navigator.clipboard.readText());
  expect(copiado).toBe(GUIDS[0]);
  expect(copiado).toHaveLength(22);
});

test("Corte: X mínimo mayor que máximo marca solo X y no altera el corte vigente", async ({ page }) => {
  await abrir(page, "NUBE");
  await page.getByRole("button", { name: "Cortar" }).click();
  const sec = page.locator("#sec-2");
  // «Cortar» parte con la caja completa: nada queda fuera todavía
  await expect(sec).toContainText("Corte activo");
  await page.getByRole("button", { name: "Aplicar" }).click();
  await expect(sec).toContainText("Corte activo");
  const planos = () => page.evaluate(() => JSON.stringify((window as any).__visorDatos.mod.planos.map((p: any) => [...p.normal.toArray(), p.constant])));
  const antes = await planos();
  await page.getByLabel("X mínimo").fill("9999");
  await page.getByRole("button", { name: "Aplicar" }).click();
  await expect(page.getByRole("alert")).toHaveCount(1);
  await expect(page.getByRole("alert")).toContainText("Error · X: el mínimo");
  await expect(page.getByLabel("X mínimo")).toHaveAttribute("aria-invalid", "true");
  await expect(page.getByLabel("Y mínimo")).not.toHaveAttribute("aria-invalid");
  await expect(sec).toContainText("Corte activo");
  await expect(page.locator("#btn-cortar")).toHaveAttribute("data-activo", "");
  expect(await planos()).toBe(antes);
  await page.getByRole("button", { name: "Apagar" }).click();
  await expect(sec).toContainText("Corte apagado");
});
