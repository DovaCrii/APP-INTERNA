// E66 T-D3: el detalle se recupera con la cámara quieta. Nubes FIXTURE de varios niveles.
import { expect, test, type Page } from "@playwright/test";
import { servirNube } from "./util-nubes";

/** Cuadros dibujados mientras pasan `n` ciclos de animación y al menos `ms` (con SwiftShader un cuadro puede tardar). */
const dibujados = (page: Page, n: number, ms = 0) =>
  page.evaluate(
    async ([cuadros, espera]) => {
      const esc = (window as any).__visorDatos.esc;
      const [antes, t0] = [esc.renders as number, performance.now()];
      for (let i = 0; i < cuadros || performance.now() - t0 < espera; i++) await new Promise(requestAnimationFrame);
      return (esc.renders as number) - antes;
    },
    [n, ms],
  );

async function enReposo(page: Page): Promise<void> {
  await expect(page.locator("#visor")).toHaveAttribute("data-cargando", "false", { timeout: 60_000 });
  await expect.poll(() => dibujados(page, 20), { timeout: 90_000 }).toBe(0);
}

/** Estado final válido (ficha): dentro del tope, sin detalle que recuperar, sin rechazos y sin dibujar en bucle. */
async function estadoValido(page: Page, tope: number): Promise<void> {
  await enReposo(page);
  const e = await page.evaluate(() => {
    const m = (window as any).__visorDatos.mod;
    return { suma: m.puntosCargados as number, paso: m.detalle.paso as number, piso: m.detalle.piso as number, rechazadas: m.tiles.stats.refused as number };
  });
  expect(e.suma <= tope || e.paso === 12, JSON.stringify(e)).toBe(true);
  expect(e.paso === e.piso || e.suma >= 0.4 * tope, JSON.stringify(e)).toBe(true);
  expect(e.rechazadas).toBe(0);
  expect(await dibujados(page, 20, 2000)).toBe(0);
}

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
  await expect(page.locator("#visor")).toHaveAttribute("data-cargando", "false", { timeout: 30_000 });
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
