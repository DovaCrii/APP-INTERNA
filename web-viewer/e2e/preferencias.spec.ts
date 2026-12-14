// Visor v3 D-11 (ficha 7b): con la cabecera <56 rem, Densidad y Tema pasan al menú «Preferencias»; <40 rem solo ícono con nombre y tooltip.
import { test, type Page } from "@playwright/test";
import { abrir, expect } from "./util";

const altos = (page: Page) =>
  page.evaluate(() => {
    const t = document.createElement("div");
    t.style.height = "var(--h-titulo)";
    document.body.append(t);
    const ht = t.getBoundingClientRect().height;
    t.remove();
    return { cab: document.getElementById("cabecera")!.getBoundingClientRect().height, ht };
  });

test("D-11 ancho (1280): Densidad y Tema siguen como botones sueltos y Preferencias no aparece", async ({ page }) => {
  await abrir(page);
  await expect(page.locator("#densidad")).toBeVisible();
  await expect(page.locator("#tema")).toBeVisible();
  await expect(page.locator("#preferencias")).toBeHidden();
});

test.describe("D-11 estrecho (640×400)", () => {
  test.use({ viewport: { width: 640, height: 400 } });

  test("la cabecera mide --h-titulo ±1, Densidad y Tema salen de la barra y Preferencias muestra ícono y texto", async ({ page }) => {
    await abrir(page);
    const a = await altos(page);
    expect(Math.abs(a.cab - a.ht), `cabecera ${a.cab} vs ${a.ht}`).toBeLessThanOrEqual(1);
    await expect(page.locator("#densidad")).toBeHidden();
    await expect(page.locator("#tema")).toBeHidden();
    await expect(page.locator("#preferencias")).toBeVisible();
    await expect(page.locator("#preferencias svg")).toBeVisible();
    await expect(page.locator("#preferencias .pref-texto")).toBeVisible();
  });

  test("el menú ofrece Densidad y Tema con su estado y los acciona; Esc devuelve el foco al botón", async ({ page }) => {
    await abrir(page);
    await page.locator("#preferencias").click();
    const items = page.locator("#menu-preferencias [role=menuitem]");
    await expect(items).toHaveText(["Densidad: compacta", "Tema: automático"]);
    await items.nth(0).click();
    await expect(page.locator("html")).toHaveAttribute("data-densidad", "comoda");
    await page.locator("#preferencias").click();
    await expect(page.locator("#menu-preferencias [role=menuitem]").nth(0)).toHaveText("Densidad: cómoda");
    await page.locator("#menu-preferencias [role=menuitem]").nth(1).click();
    await expect(page.locator("html")).toHaveAttribute("data-tema", "claro");
    await page.locator("#preferencias").click();
    await page.keyboard.press("Escape");
    await expect(page.locator("#menu-preferencias")).toHaveCount(0);
    await expect(page.locator("#preferencias")).toBeFocused();
  });

  test("negativo: sin el agrupamiento (botones sueltos) la cabecera salta de línea y mide más que --h-titulo", async ({ page }) => {
    await abrir(page);
    // por CSS (no por data-pref): el observador de tamaño restablece el atributo
    await page.addStyleTag({ content: "#cabecera { flex-wrap: wrap !important; } #cabecera #densidad, #cabecera #tema { display: inline-flex !important; } #preferencias { display: none !important; } #cabecera #versiones, #cabecera #titulo-docks { flex-wrap: wrap !important; }" });
    const a = await altos(page);
    expect(a.cab).toBeGreaterThan(a.ht + 1);
  });
});

test.describe("D-11 muy estrecho (500×400, <40 rem)", () => {
  test.use({ viewport: { width: 500, height: 400 } });
  test("solo ícono: sin texto visible, con nombre accesible «Preferencias» y tooltip", async ({ page }) => {
    await abrir(page);
    const b = page.locator("#preferencias");
    await expect(b).toBeVisible();
    await expect(b).toHaveAttribute("aria-label", "Preferencias");
    const visible = await b.evaluate((e) => {
      const r = e.querySelector(".pref-texto")!.getBoundingClientRect();
      return r.width > 2 || r.height > 2;
    });
    expect(visible).toBe(false);
    await b.hover();
    await page.waitForTimeout(700);
    await expect(page.locator("#tooltip")).toContainText("Preferencias");
    const a = await altos(page);
    expect(Math.abs(a.cab - a.ht)).toBeLessThanOrEqual(1);
  });
});
