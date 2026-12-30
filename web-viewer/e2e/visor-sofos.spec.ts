// ADR 0050 (V1): marca, archivo y FIXTURE a la vista; paleta solo con data-producto; nada de otro origen.
import { expect, test, type Page } from "@playwright/test";
import { servirPaquete, type Opciones } from "./util-paquete";

const ANCHOS = [360, 390, 768, 1051, 1280, 1440, 1920];
const NOMBRE_LARGO = `${"n".repeat(96)}.laz`;

async function abrir(page: Page, opciones: Opciones = {}): Promise<void> {
  await servirPaquete(page, "NUBE", { manifiesto: (m) => (m.origen.nombre = NOMBRE_LARGO), ...opciones });
  await page.goto("/visor.html?paquete=fx");
}
async function identidad(page: Page): Promise<void> {
  const ancho = page.viewportSize()!.width;
  await expect(page.locator("#logo")).toBeInViewport({ ratio: 1 });
  // en teléfono la misma imagen carga el símbolo
  expect(await page.locator("#logo").evaluate((i: HTMLImageElement) => i.currentSrc)).toContain(ancho <= 640 ? "sofos_atlas_16px" : "sofos_atlas_horizontal");
  await expect(page.locator("#marca")).toHaveText("SOFOS Viewer");
  await expect(page.locator("#nombre")).toBeInViewport();
  await expect(page.locator("#fixture")).toBeInViewport({ ratio: 1 });
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0);
}

// 640 × 400 es 1280 × 800 al 200 % de zoom
for (const [ancho, alto] of [...ANCHOS.map((a) => [a, a <= 640 ? 740 : 800]), [640, 400]])
  test(`identidad visible a ${ancho} × ${alto}`, async ({ page }) => {
    await page.setViewportSize({ width: ancho, height: alto });
    await abrir(page);
    await expect(page.locator("#visor")).toHaveAttribute("data-cargando", "false");
    await identidad(page);
  });

for (const ancho of [360, 1280]) {
  test(`identidad visible cargando y con error a ${ancho}`, async ({ page }) => {
    await page.setViewportSize({ width: ancho, height: 740 });
    let soltar!: () => void;
    const espera = new Promise<void>((ok) => (soltar = ok));
    await abrir(page, {
      responder: async (ruta, route) => {
        if (ruta !== "octree.bin") return false;
        await espera;
        await route.fulfill({ status: 401 });
        return true;
      },
    });
    await expect(page.locator("#estado")).toContainText("Abriendo");
    await expect(page.locator("#fixture")).toBeVisible();
    await identidad(page);
    soltar();
    await expect(page.getByRole("alert")).toContainText("Su sesión venció.");
    await identidad(page);
  });
}

test("pestaña, favicon, regreso y paleta; sin data-producto vuelve D2; nada de otro origen", async ({ page }) => {
  const externas: string[] = [];
  page.on("request", (r) => !/^(http:\/\/127\.0\.0\.1:\d+|blob:)/.test(r.url()) && externas.push(r.url()));
  await abrir(page);
  await expect(page.locator("#visor")).toHaveAttribute("data-cargando", "false");
  await expect(page).toHaveTitle(`${NOMBRE_LARGO} · SOFOS Viewer`);
  await expect(page.locator('link[rel="icon"]')).toHaveCount(2);
  await expect(page.getByRole("link", { name: "Volver a Levantamiento Digital" })).toBeVisible();
  await expect(page.locator("#btn-medir svg")).toHaveClass(/icono-sofos-medir/);
  await expect(page.locator("#boton-tema")).toHaveCount(0);
  const fondo = () => page.locator("#panel").evaluate((e) => getComputedStyle(e.parentElement!).backgroundColor);
  expect(await fondo()).toBe("rgb(34, 34, 37)");
  await page.evaluate(() => {
    delete document.documentElement.dataset.producto;
    document.documentElement.dataset.tema = "claro";
  });
  expect(await fondo()).toBe("rgb(255, 255, 255)");
  expect(externas).toEqual([]);
});
