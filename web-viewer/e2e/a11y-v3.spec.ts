// Visor v3 T14: axe (WCAG 2.x A/AA, 2.2 AA y buenas prácticas) con 0 violaciones en cada pestaña de la cinta, cada panel de los tres docks,
// el tooltip, los divisores, los menús (⋯ y Más), el dock inferior abierto y la ayuda; en densidad compacta y cómoda y en ambos temas.
// axe no sustituye la revisión manual ni prueba lector de pantalla.
import AxeBuilder from "@axe-core/playwright";
import { test, type Page } from "@playwright/test";
import { abrir, expect } from "./util";

const ETIQUETAS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"];
const CINTA = ["vista", "modelo", "corte", "medir", "boceto", "comparar", "resultados"];
const PANELES = ["estructura", "capas", "vistas", "propiedades", "medicion", "boceto", "tabla", "leyenda", "resultados", "mensajes"];

async function axe(page: Page, donde: string) {
  const r = await new AxeBuilder({ page }).withTags(ETIQUETAS).exclude("#lienzo").exclude("#viewcube").analyze();
  expect(r.passes.length, `${donde}: axe no evaluó nada`).toBeGreaterThan(10);
  expect(r.violations.map((v) => `${donde}: ${v.id} (${v.impact}): ${v.nodes.map((n) => n.target.join(" ")).join(" | ")}`)).toEqual([]);
}

for (const esquema of ["light", "dark"] as const) {
  for (const densidad of ["compacta", "comoda"] as const) {
    test(`T14 (${esquema}, ${densidad}): axe 0 violaciones en cada pestaña de la cinta, cada panel, tooltip, divisores, menús y dock inferior`, async ({ page }) => {
      await page.emulateMedia({ colorScheme: esquema });
      await page.addInitScript((d) => localStorage.setItem("jej.densidad", d), densidad);
      await abrir(page);
      if (densidad === "comoda") await expect(page.locator("html")).toHaveAttribute("data-densidad", "comoda");
      else expect(await page.locator("html").getAttribute("data-densidad")).not.toBe("comoda");
      await page.locator("#dock-inf-alternar").click();
      await page.evaluate(() => (window as any).__jej.seleccionar(["FX-L1-S01"]));
      for (const t of CINTA) {
        await page.locator(`#cinta-tab-${t}`).click();
        await axe(page, `cinta ${t}`);
      }
      for (const p of PANELES) {
        const tab = page.locator(`#tab-${p}`);
        await tab.click();
        await axe(page, `panel ${p}`);
      }
      // tooltip por foco de teclado sobre un botón de la cinta
      await page.locator("#cinta-tab-vista").click();
      await page.locator("#barra-cad button").first().focus();
      await expect(page.locator("#tooltip")).toBeVisible();
      await axe(page, "tooltip");
      await page.keyboard.press("Escape");
      // divisores enfocados
      const n = await page.locator(".divisor").count();
      expect(n).toBeGreaterThanOrEqual(2);
      for (let i = 0; i < n; i++) {
        const d = page.locator(".divisor").nth(i);
        if (await d.isVisible()) {
          await d.focus();
          await axe(page, `divisor ${i}`);
        }
      }
      // menús
      for (const m of ["#menu-izq", "#menu-der", "#menu-inf"]) {
        await page.locator(m).click();
        await expect(page.locator('[role="menu"]').first()).toBeVisible();
        await axe(page, `menú ${m}`);
        await page.keyboard.press("Escape");
      }
      // ayuda
      await page.locator("#barra-cad button").first().focus();
      await page.keyboard.press("Escape");
      await page.evaluate(() => (document.getElementById("lienzo") as HTMLElement).focus());
      await page.keyboard.press("?");
      await expect(page.locator("#ayuda")).toBeVisible();
      await axe(page, "ayuda");
    });
  }
}

test("T14 negativo: axe detecta un tab sin nombre y un contraste insuficiente inyectados en el dock", async ({ page }) => {
  await abrir(page);
  await page.evaluate(() => {
    const b = document.createElement("button");
    b.setAttribute("role", "tab");
    b.style.cssText = "width:30px;height:30px";
    document.getElementById("tabs-der")!.append(b);
    const p = document.createElement("p");
    p.textContent = "texto pálido";
    p.style.cssText = "color:#ccc;background:#fff";
    document.getElementById("panel-der")!.append(p);
  });
  const r = await new AxeBuilder({ page }).withTags(ETIQUETAS).exclude("#lienzo").exclude("#viewcube").analyze();
  const ids = r.violations.map((v) => v.id);
  expect(ids.some((i) => i === "aria-command-name" || i === "button-name" || i === "aria-required-children")).toBe(true);
  expect(ids).toContain("color-contrast");
});
