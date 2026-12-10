// axe-core (WCAG 2.x A/AA, incl. 2.2 AA) en claro y oscuro; se excluyen el lienzo 3D y el ViewCube (WebGL, sin equivalente DOM).
// axe detecta ~57 % de los problemas: no sustituye la revisión manual (ESPEC §7).
import AxeBuilder from "@axe-core/playwright";
import { test, type Page } from "@playwright/test";
import { abrir, expect, tecla } from "./util";

const ETIQUETAS = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"];

async function auditar(page: Page) {
  const r = await new AxeBuilder({ page }).withTags(ETIQUETAS).exclude("#lienzo").exclude("#viewcube").analyze();
  const graves = r.violations.filter((v) => v.impact === "serious" || v.impact === "critical");
  return { graves: graves.map((v) => `${v.id} (${v.impact}): ${v.nodes.map((n) => n.target.join(" ")).join(" | ")}`), total: r.violations.map((v) => `${v.id}:${v.impact}`), pasadas: r.passes.length };
}

for (const esquema of ["light", "dark"] as const) {
  test(`A11Y (${esquema}): 0 violaciones serious/critical en reposo, con ayuda y con el boceto abierto`, async ({ page }) => {
    await page.emulateMedia({ colorScheme: esquema });
    await abrir(page);
    const reposo = await auditar(page);
    expect(reposo.pasadas, "axe no evaluó nada").toBeGreaterThan(10);
    expect(reposo.graves).toEqual([]);

    await tecla(page, "?");
    await expect(page.locator("#ayuda")).toBeVisible();
    expect((await auditar(page)).graves).toEqual([]);
    await page.keyboard.press("Escape");

    await tecla(page, "d");
    await expect(page.locator("#sel-snap")).toBeVisible();
    await tecla(page, "x");
    expect((await auditar(page)).graves).toEqual([]);
  });
}

test("A11Y: control negativo, axe detecta un botón sin nombre accesible", async ({ page }) => {
  await abrir(page);
  await page.evaluate(() => {
    const b = document.createElement("button");
    b.id = "sin-nombre";
    b.setAttribute("style", "width:30px;height:30px");
    document.getElementById("panel-der")!.append(b);
  });
  const r = await auditar(page);
  expect(r.graves.some((g) => g.startsWith("button-name"))).toBe(true);
});
