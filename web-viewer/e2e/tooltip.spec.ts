// Visor v3 T-t5: tooltip propio (500 ms con puntero, inmediato con foco, Esc lo cierra sin afectar al resto, hover persistente) y ID truncado.
import { test } from "@playwright/test";
import { abrir, expect } from "./util";

const SHA = "3f786850e387550fdab836ed7e6dc881de23001b";

async function montar(page: import("@playwright/test").Page) {
  await abrir(page);
  await page.evaluate(async (sha) => {
    const ruta = "/src/ui/truncar.ts"; // el servidor de Vite sirve el módulo fuente
    const { idTruncado } = await import(/* @vite-ignore */ ruta);
    const caja = document.createElement("div");
    caja.id = "caja-trunc";
    caja.style.cssText = "position:fixed;left:300px;top:300px;z-index:50;background:#fff;padding:8px";
    caja.append(idTruncado(sha, { id: "id-largo" }), " ", idTruncado("FX-L1-S01", { id: "id-corto" }));
    document.body.append(caja);
  }, SHA);
}

test("T-t5: el ID largo se muestra 8…6 en mono 12, con el texto completo para lectores y para copiar", async ({ page }) => {
  await montar(page);
  const largo = page.locator("#id-largo");
  await expect(largo.locator("[aria-hidden=true]")).toHaveText("3f786850…23001b");
  await expect(largo.locator(".solo-lectores")).toHaveText(SHA);
  await expect(largo).toHaveAttribute("data-completo", SHA);
  const est = await largo.evaluate((e) => ({ f: getComputedStyle(e).fontFamily, s: getComputedStyle(e).fontSize, w: getComputedStyle(e).fontWeight }));
  expect(est.f).toContain("JetBrains Mono");
  expect(est.s).toBe("12px");
  expect(est.w).toBe("400");
  // la fuente mono se cargó de verdad (no cayó a la de respaldo)
  await page.evaluate(() => document.fonts.ready);
  expect(await page.evaluate(() => document.fonts.check('400 12px "JetBrains Mono"'))).toBe(true);
});

test("T-t5: tooltip con puntero tras 500 ms (no antes) y se cierra al salir", async ({ page }) => {
  await montar(page);
  const largo = page.locator("#id-largo");
  await largo.hover();
  await page.waitForTimeout(250);
  await expect(page.locator("#tooltip")).toBeHidden(); // control negativo: a 250 ms todavía no
  await expect(page.locator("#tooltip")).toBeVisible({ timeout: 1500 });
  await expect(page.locator("#tooltip")).toHaveText(SHA);
  await expect(page.locator("#tooltip")).toHaveAttribute("role", "tooltip");
  await expect(largo).toHaveAttribute("aria-describedby", "tooltip");
  await page.mouse.move(5, 5);
  await expect(page.locator("#tooltip")).toBeHidden({ timeout: 1500 });
  await expect(largo).not.toHaveAttribute("aria-describedby", /.*/);
});

test("T-t5: con el foco el tooltip aparece al instante y Esc lo cierra sin que Esc llegue a la app", async ({ page }) => {
  await montar(page);
  await page.evaluate(() => {
    (window as any).__escApp = 0;
    window.addEventListener("keydown", (e) => e.key === "Escape" && (window as any).__escApp++);
  });
  await page.locator("#id-largo").focus();
  await expect(page.locator("#tooltip")).toBeVisible({ timeout: 200 }); // sin los 500 ms
  await page.keyboard.press("Escape");
  await expect(page.locator("#tooltip")).toBeHidden();
  expect(await page.evaluate(() => (window as any).__escApp)).toBe(0); // se consumió en captura
  // sin tooltip, Esc sí sigue su camino
  await page.keyboard.press("Escape");
  expect(await page.evaluate(() => (window as any).__escApp)).toBe(1);
});

test("T-t5: el puntero puede pasar al tooltip sin que desaparezca (WCAG 1.4.13 persistente)", async ({ page }) => {
  await montar(page);
  await page.locator("#id-largo").hover();
  await expect(page.locator("#tooltip")).toBeVisible({ timeout: 1500 });
  const r = (await page.locator("#tooltip").boundingBox())!;
  await page.mouse.move(r.x + r.width / 2, r.y + r.height / 2, { steps: 4 });
  await page.waitForTimeout(400);
  await expect(page.locator("#tooltip")).toBeVisible();
});

test("T-t5: un ID corto no se trunca ni lleva tooltip; el tooltip cabe en el viewport y no usa title nativo", async ({ page }) => {
  await montar(page);
  await expect(page.locator("#id-corto")).toHaveText("FX-L1-S01"); // cabe entero: un solo texto, sin duplicado ni tooltip
  await page.locator("#id-corto").focus();
  await expect(page.locator("#tooltip")).toBeHidden();
  await page.locator("#id-largo").focus();
  const r = (await page.locator("#tooltip").boundingBox())!;
  const v = page.viewportSize()!;
  expect(r.x).toBeGreaterThanOrEqual(0);
  expect(r.y).toBeGreaterThanOrEqual(0);
  expect(r.x + r.width).toBeLessThanOrEqual(v.width);
  expect(r.y + r.height).toBeLessThanOrEqual(v.height);
  await expect(page.locator("#tooltip")).not.toHaveAttribute("title", /.*/); // el tooltip propio no usa title nativo
  expect(await page.locator("#caja-trunc [title]").count()).toBe(0);
});
