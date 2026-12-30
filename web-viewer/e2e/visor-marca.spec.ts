// Marca de agua del revisor (ficha del viewer §2). Paquetes sintéticos (FIXTURE); el atributo se agrega como lo haría el servidor.
import { expect, test, type Page } from "@playwright/test";
import { servirPaquete } from "./util-paquete";

const QUIEN = "fx-revisor · 30-12-2026";

async function abrir(page: Page, atributo: string | null): Promise<void> {
  await servirPaquete(page, "NUBE");
  if (atributo !== null)
    await page.route(/\/visor\.html/, async (route) => {
      const r = await route.fetch();
      await route.fulfill({ response: r, body: (await r.text()).replace('<div id="visor"', `<div id="visor" data-marca-agua="${atributo}"`) });
    });
  await page.goto("/visor.html?paquete=fx");
  await expect(page.locator("#visor")).toHaveAttribute("data-cargando", "false");
}

for (const [ancho, alto, paso] of [[1280, 800, 360], [640, 800, 240], [360, 740, 240]])
  test(`con data-marca-agua se ve a ${ancho} y no intercepta clics ni mueve la distribución`, async ({ page }) => {
    await page.setViewportSize({ width: ancho, height: alto });
    await abrir(page, QUIEN);
    const marca = page.locator("#marca-agua");
    await expect(marca).toBeVisible();
    await expect(marca).toHaveAttribute("aria-hidden", "true");
    await expect(marca.locator("text")).toHaveText([QUIEN, "Solo para revisión"]);
    await expect(marca.locator("pattern")).toHaveAttribute("width", String(paso));
    await expect(marca.locator("rect")).toHaveAttribute("opacity", "0.22");
    // sobre la escena, del mismo tamaño
    expect(await marca.boundingBox()).toEqual(await page.locator("main").boundingBox());
    // en toda la página el punto de clic cae en lo de abajo, nunca en la marca
    const tapados = await page.evaluate(() => {
      let n = 0;
      for (let x = 5; x < innerWidth; x += 37) for (let y = 5; y < innerHeight; y += 37) if (document.elementFromPoint(x, y)?.closest("#marca-agua")) n++;
      return n;
    });
    expect(tapados).toBe(0);
    await page.locator("#btn-medir").click();
    await expect(page.locator("#btn-medir")).toHaveAttribute("aria-pressed", "true");
    // sin la marca, las cajas de la página quedan igual
    const cajas = () => page.evaluate(() => ["header", "main", "#herramientas", "footer"].map((s) => JSON.stringify(document.querySelector(s)!.getBoundingClientRect())));
    const con = await cajas();
    await marca.evaluate((n) => n.remove());
    expect(await cajas()).toEqual(con);
  });

for (const [caso, atributo] of [["sin el atributo", null], ["con el atributo vacío", "  "]] as const)
  test(`control negativo: ${caso} no hay marca`, async ({ page }) => {
    await abrir(page, atributo);
    await expect(page.locator("#marca-agua")).toHaveCount(0);
    await expect(page.getByText("Solo para revisión")).toHaveCount(0);
  });

test("se lee sobre claro, gris y oscuro (contraste 1,25 o más) y queda bajo los paneles", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await abrir(page, QUIEN);
  const estilo = await page.locator("#marca-agua text").first().evaluate((n) => {
    const s = getComputedStyle(n);
    return { relleno: s.fill, contorno: s.stroke, ancho: s.strokeWidth, orden: s.paintOrder, peso: s.fontWeight, tamano: s.fontSize };
  });
  expect(estilo).toEqual({ relleno: "rgb(245, 243, 239)", contorno: "rgb(20, 20, 22)", ancho: "3px", orden: "stroke", peso: "600", tamano: "14px" });
  // WCAG 2.x: luminancia relativa del color compuesto a la opacidad de la marca; basta que texto o contorno se distinga
  const lum = (c: number[]) => c.map((v) => v / 255).map((v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4)).reduce((s, v, i) => s + v * [0.2126, 0.7152, 0.0722][i], 0);
  const contraste = (a: number[], b: number[]) => (Math.max(lum(a), lum(b)) + 0.05) / (Math.min(lum(a), lum(b)) + 0.05);
  for (const fondo of [[255, 255, 255], [143, 143, 143], [29, 28, 28]]) {
    const mezcla = (color: number[]) => color.map((v, i) => fondo[i] + 0.22 * (v - fondo[i]));
    const mejor = Math.max(contraste(mezcla([245, 243, 239]), fondo), contraste(mezcla([20, 20, 22]), fondo));
    expect(mejor, `sobre ${fondo}`).toBeGreaterThanOrEqual(1.25);
  }
  // en el centro de la barra de herramientas y del riel manda lo de abajo, también donde la marca no atrapa clics
  for (const s of ["#herramientas", "#riel"]) {
    const b = (await page.locator(s).boundingBox())!;
    expect(await page.evaluate(([x, y, sel]) => !!document.elementFromPoint(x as number, y as number)?.closest(sel as string), [b.x + b.width / 2, b.y + b.height / 2, s])).toBe(true);
    expect(await page.locator(s).evaluate((n) => Number(getComputedStyle(n).zIndex))).toBeGreaterThan(1);
  }
});
