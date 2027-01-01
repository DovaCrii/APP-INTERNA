// E66 T-D3: el detalle se recupera con la cámara quieta. Nubes FIXTURE de varios niveles.
import { expect, test, type Page } from "@playwright/test";
import { estadoValido, servirNube } from "./util-nubes";

const zoom = (page: Page, f: number) =>
  page.evaluate((x) => {
    const d = (window as any).__visorDatos;
    d.nav.zoom(x, d.nav.pos.clone().set(0, 0, 0));
  }, f);

test("una nube: tras acercarse, alejarse y soltar recupera el detalle", async ({ page }) => {
  test.setTimeout(300_000);
  const tope = 400_000;
  await servirNube(page, "/paquetes/fx/", "g1000000");
  await page.goto("/visor.html?paquete=fx");
  await expect(page.locator("#visor")).toHaveAttribute("data-cargando", "false", { timeout: 120_000 }); // carga lenta con SwiftShader y el equipo ocupado
  // la calidad adaptable no debe cambiar el tope a mitad de la prueba (SwiftShader es lento)
  await page.evaluate((t) => {
    const d = (window as any).__visorDatos;
    d.calidad.fija = true;
    d.mod.fijarTope(t);
  }, tope);
  await estadoValido(page, tope);
  await zoom(page, 0.2);
  await estadoValido(page, tope);
  await zoom(page, 30);
  await estadoValido(page, tope);
  await page.getByRole("button", { name: "Encuadrar" }).click();
  await estadoValido(page, tope);
});
