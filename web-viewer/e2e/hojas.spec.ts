// Visor v3 D-1 (ficha 7b): la hoja de un dock lateral (bajo 1024 px) se mide contra los bordes reales de #cinta y #dock-inf, tiene «Cerrar panel»,
// se cierra con Esc devolviendo el foco a quien la abrió y abre con el foco en su primera pestaña.
import { test } from "@playwright/test";
import { abrir, expect } from "./util";

const TAMANOS = [
  { w: 640, h: 400, dsf: 2 },
  { w: 800, h: 600, dsf: 1 },
  { w: 1000, h: 700, dsf: 1 },
] as const;

const rect = (page: any, sel: string) => page.locator(sel).evaluate((e: Element) => { const r = e.getBoundingClientRect(); return { top: r.top, bottom: r.bottom, left: r.left, right: r.right, w: r.width, h: r.height }; });

for (const t of TAMANOS) {
  test.describe(`D-1 ${t.w}×${t.h} dsf ${t.dsf}`, () => {
    test.use({ viewport: { width: t.w, height: t.h }, deviceScaleFactor: t.dsf });

    test("la hoja derecha queda entera entre la cinta y el dock inferior y deja ver #propiedades y el tooltip del ID", async ({ page }) => {
      await abrir(page);
      await page.evaluate(() => (window as any).__jej.seleccionar(["FX-L1-S02"]));
      await page.locator('button[data-cmd="dock-der"]').click();
      await expect(page.locator("#panel-der")).toBeVisible();
      const hoja = await rect(page, "#panel-der");
      const cinta = await rect(page, "#cinta");
      const inf = await rect(page, "#dock-inf");
      expect(Math.abs(hoja.top - cinta.bottom), "top de la hoja = borde inferior real de la cinta").toBeLessThanOrEqual(1);
      expect(hoja.bottom, "la hoja no pasa del dock inferior").toBeLessThanOrEqual(inf.top + 1);
      expect(hoja.top).toBeGreaterThanOrEqual(-1);
      expect(hoja.bottom).toBeLessThanOrEqual(t.h + 1);
      expect(hoja.right).toBeLessThanOrEqual(t.w + 1);
      expect(hoja.w).toBeLessThanOrEqual(t.w * 0.9 + 1);
      const prop = await rect(page, "#propiedades");
      expect(prop.h).toBeGreaterThan(0);
      expect(prop.top).toBeGreaterThanOrEqual(hoja.top - 1);
      // el tooltip del ID truncado cabe en el viewport
      const id = page.locator("#propiedades .trunc[data-completo]").first();
      await id.focus();
      const tip = page.locator("#tooltip");
      await expect(tip).toBeVisible();
      const r = await rect(page, "#tooltip");
      expect(r.left).toBeGreaterThanOrEqual(0);
      expect(r.top).toBeGreaterThanOrEqual(0);
      expect(r.right).toBeLessThanOrEqual(t.w + 1);
      expect(r.bottom).toBeLessThanOrEqual(t.h + 1);
    });
  });
}

test.describe("D-1 control negativo (640×400)", () => {
  test.use({ viewport: { width: 640, height: 400 }, deviceScaleFactor: 2 });
  test("con el top calculado desde tokens y la cabecera en 2 líneas la hoja invade la cinta (la prueba detecta la regresión)", async ({ page }) => {
    await abrir(page);
    // D-11 evita el salto de línea de la cabecera a 640 px con «Preferencias»; se fuerza de nuevo (botones sueltos, por CSS porque el observador restablece data-pref) para reproducir la cabecera en 2 líneas
    await page.addStyleTag({ content: "#cabecera { flex-wrap: wrap !important; } #cabecera #densidad, #cabecera #tema { display: inline-flex !important; } #preferencias { display: none !important; } #cabecera #versiones, #cabecera #titulo-docks { flex-wrap: wrap !important; }" });
    await page.addStyleTag({ content: '#app[data-modo-ancho="hojas"] #panel-der { top: calc(var(--h-titulo) + var(--h-cinta)) !important; }' });
    await page.locator('button[data-cmd="dock-der"]').click();
    const hoja = await rect(page, "#panel-der");
    const cinta = await rect(page, "#cinta");
    expect(Math.abs(hoja.top - cinta.bottom)).toBeGreaterThan(1);
  });
});

test.describe("D-1 cierre y foco (800×600)", () => {
  test.use({ viewport: { width: 800, height: 600 } });
  test("abre con el foco en la primera pestaña; «Cerrar panel» y Esc cierran y devuelven el foco al botón que la abrió", async ({ page }) => {
    await abrir(page);
    const boton = page.locator('button[data-cmd="dock-izq"]');
    await boton.focus();
    await page.keyboard.press("Enter");
    await expect(page.locator("#panel-izq")).toBeVisible();
    await expect(page.locator("#tabs-izq [role=tab]").first()).toBeFocused();
    await expect(page.getByRole("button", { name: "Cerrar panel" }).first()).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(page.locator("#panel-izq")).toBeHidden();
    await expect(boton).toBeFocused();
    // con el botón «Cerrar panel»
    await boton.focus();
    await page.keyboard.press("Enter");
    await page.locator("#cerrar-izq").click();
    await expect(page.locator("#panel-izq")).toBeHidden();
    await expect(boton).toBeFocused();
  });
  test("negativo: en modo completo (1280) no hay botón «Cerrar panel» visible", async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 800 });
    await abrir(page);
    await expect(page.locator("#cerrar-der")).toBeHidden();
  });
});
