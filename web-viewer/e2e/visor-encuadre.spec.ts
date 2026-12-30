// V2b: la caja del paquete entra completa y llena la escena. Paquetes sintéticos.
import { expect, test, type Page } from "@playwright/test";
import { servirPaquete } from "./util-paquete";

/**
 * Ocupación de la dimensión que limita y cuánto se sale alguna de las 8 esquinas, respecto de la zona libre de
 * docks que usó el encuadre (en teléfono, la escena entera). Se elige la zona que mejor calza.
 */
const medir = (page: Page) =>
  page.evaluate(() => {
    const v = (window as any).__visorDatos;
    const c = v.m.caja_local_m;
    const lados = [0, 1].map(() => [] as number[]);
    for (let i = 0; i < 8; i++) {
      const p = v.nav.pos.clone().set(...[0, 1, 2].map((k) => (((i >> k) & 1 ? 1 : -1) * (c.max[k] - c.min[k]) * 1000) / 2));
      p.project(v.esc.camara);
      lados[0].push(p.x);
      lados[1].push(p.y);
    }
    const libres = v.zonas();
    return (libres.length ? libres : [{ x: [-1, 1], y: [-1, 1] }])
      .map((z: any) => {
        const ejes = [z.x, z.y].map(([lo, hi]: number[], e) => ({
          ocupa: (Math.max(...lados[e]) - Math.min(...lados[e])) / (hi - lo),
          fuera: Math.max(lo - Math.min(...lados[e]), Math.max(...lados[e]) - hi),
        }));
        return { ocupa: Math.max(...ejes.map((e) => e.ocupa)), fuera: Math.max(...ejes.map((e) => e.fuera)) };
      })
      .sort((a: any, b: any) => a.fuera - b.fuera)[0];
  });

async function cumple(page: Page, caso: string): Promise<void> {
  const r = await medir(page);
  expect(r.fuera, `${caso}: esquina fuera de la zona libre`).toBeLessThanOrEqual(1e-6);
  expect(r.ocupa, `${caso}: escena desaprovechada`).toBeGreaterThanOrEqual(0.8);
}

for (const tipo of ["NUBE", "IFC"] as const) {
  for (const [ancho, alto] of [[1280, 800], [390, 844]] as const) {
    test(`encuadre ${tipo} a ${ancho} px: vistas, proyecciones, Z y doble clic central`, async ({ page }) => {
      await page.setViewportSize({ width: ancho, height: alto });
      await servirPaquete(page, tipo);
      await page.goto("/visor.html?paquete=fx");
      await expect(page.locator("#visor")).toHaveAttribute("data-cargando", "false");
      await cumple(page, "al abrir");
      await page.locator("#lienzo").focus();
      for (const proyeccion of ["perspectiva", "paralela"]) {
        for (const tecla of ["1", "2", "3", "0"]) {
          await page.keyboard.press(tecla);
          await cumple(page, `${proyeccion}, vista ${tecla}`);
        }
        await page.keyboard.press("p");
      }
      // tras mover la cámara, Z y el doble clic central dan el mismo encuadre
      const camara = () => page.evaluate(() => { const n = (window as any).__visorDatos.nav; return [...n.pos.toArray(), ...n.target.toArray()].map((x: number) => Math.round(x)); });
      await page.keyboard.press("ArrowLeft");
      await page.keyboard.press("-");
      await page.keyboard.press("z");
      const conZ = await camara();
      await cumple(page, "Z");
      await page.keyboard.press("-");
      const caja = (await page.locator("#lienzo").boundingBox())!;
      await page.mouse.click(caja.x + caja.width / 2, caja.y + caja.height / 2, { button: "middle", clickCount: 1 });
      await page.mouse.click(caja.x + caja.width / 2, caja.y + caja.height / 2, { button: "middle", clickCount: 1 });
      expect(await camara()).toEqual(conZ);
    });
  }
}
