// Visor v3 T11: barra de estado por segmentos (sin región viva que cambie con el cursor, copiar E N EL sin miles) y línea de comandos del dock inferior.
import { test } from "@playwright/test";
import { parsearEsCL } from "../src/ui/formato";
import { abrir, aPantalla, expect, tecla } from "./util";

test("T11: los segmentos están en el orden de la ficha y la georreferencia NO validada es el único role=status", async ({ page }) => {
  await abrir(page);
  const ids = await page.locator("#barra-estado > .seg").evaluateAll((s) => s.map((x) => x.id || x.querySelector("[id]")?.id));
  expect(ids).toEqual(["estado-modo", "estado-coord", "estado-snap", "estado-marco", "estado-epsg", "estado-datum", "estado-georef-lugar", "estado-sel", "estado-modelo"]);
  expect(await page.locator("#barra-estado [role=status]").count()).toBe(1);
  await expect(page.locator("#estado-georef-lugar")).toHaveAttribute("role", "status");
  await expect(page.locator("#estado-sel")).toHaveText("Selección: Sin selección"); // a 1280 el nivel sube a 1 (C-3): prefijo oculto y «Sin selección» (C-10)
  await expect(page.locator("#estado-snap")).toHaveText("Snap: Auto");
});

test("T11: mover el cursor actualiza las coordenadas en el sitio, sin reconstruir nodos ni tocar la región viva", async ({ page }) => {
  await abrir(page, "linea=FX-L1&v=1&georef=validada");
  await page.evaluate(() => {
    for (const id of ["estado-coord", "estado-georef", "estado-modelo", "barra-estado"]) (document.getElementById(id) as any).__nodo = id;
  });
  const p = await aPantalla(page, [300000.0, 6000000.0, 100.0]);
  await page.mouse.move(p.x - 4, p.y + 3);
  await page.mouse.move(p.x, p.y);
  await expect(page.locator("#estado-coord")).toContainText("E 300.000,000");
  const sobreviven = await page.evaluate(() => ["estado-coord", "estado-georef", "estado-modelo", "barra-estado"].map((id) => (document.getElementById(id) as any)?.__nodo));
  expect(sobreviven).toEqual(["estado-coord", "estado-georef", "estado-modelo", "barra-estado"]);
});

test("T11: Copiar entrega «E N EL» con punto decimal, sin miles y con el mismo valor que se ve", async ({ page, context }) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await abrir(page, "linea=FX-L1&v=1&georef=validada");
  await expect(page.locator("#estado-copiar")).toHaveAttribute("aria-disabled", "true"); // aún sin cursor sobre el modelo
  const p = await aPantalla(page, [300000.0, 6000000.0, 100.0]);
  await page.mouse.move(p.x - 3, p.y + 2);
  await page.mouse.move(p.x, p.y);
  await expect(page.locator("#estado-coord")).toContainText("E 300.000,000");
  await expect(page.locator("#estado-copiar")).not.toHaveAttribute("aria-disabled", "true");
  const visto = ((await page.locator("#estado-coord").innerText()).match(/[−-]?[\d.]+,\d+/g) ?? []).map((t) => parsearEsCL(t)!);
  await page.locator("#estado-copiar").click();
  const copiado = await page.evaluate(() => navigator.clipboard.readText());
  expect(copiado).toMatch(/^-?\d+\.\d{3} -?\d+\.\d{3} -?\d+\.\d{3}$/); // punto, sin separador de miles, sin «−» tipográfico
  const n = copiado.split(" ").map(Number);
  for (let i = 0; i < 3; i++) expect(Math.abs(n[i] - visto[i])).toBeLessThanOrEqual(0.0005);
  await expect(page.locator("#tooltip")).toContainText("Copiado");
});

test("T11 negativo: sin cursor el botón Copiar no copia nada y dice por qué", async ({ page, context }) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await abrir(page);
  await page.evaluate(() => navigator.clipboard.writeText("antes"));
  await page.locator("#estado-copiar").click({ force: true });
  expect(await page.evaluate(() => navigator.clipboard.readText())).toBe("antes");
  await page.locator("#estado-copiar").focus();
  await expect(page.locator("#tooltip")).toContainText("No disponible");
});

test("T11: la selección se refleja en la barra (cantidad e ID truncado)", async ({ page }) => {
  await abrir(page);
  await page.evaluate(() => (window as any).__jej.seleccionar(["FX-L1-S01"]));
  await expect(page.locator("#estado-sel")).toHaveText("Selección: 1 · FX-L1-S01");
  await page.evaluate(() => (window as any).__jej.seleccionar([]));
  await expect(page.locator("#estado-sel")).toHaveText("Selección: Sin selección");
});

test("T11: la línea de comandos vive en el dock inferior, está deshabilitada fuera del Boceto y se enfoca con Tab en Boceto", async ({ page }) => {
  await abrir(page);
  const campo = page.locator("#dock-inf-cab #entrada-num");
  await expect(campo).toBeVisible(); // visible aunque el dock esté plegado
  await expect(campo).toBeDisabled();
  await tecla(page, "D");
  await expect(campo).toBeEnabled();
  await page.evaluate(() => (window as any).__jej.ejecutar("bo-entrada"));
  await expect(campo).toBeFocused();
  await page.keyboard.press("Escape");
  await expect(page.locator("#lienzo")).toBeFocused();
  await tecla(page, "D");
  await expect(campo).toBeDisabled();
  await expect(page.locator("#boceto #entrada-num")).toHaveCount(0); // ya no está en el panel
});

test("C-9: #entrada-num tiene una etiqueta visible «Comando» de 12 px delante del campo", async ({ page }) => {
  await abrir(page);
  const r = await page.locator("#entrada-num").evaluate((e) => {
    const i = e as HTMLInputElement;
    const l = i.labels?.[0];
    const cl = l?.getBoundingClientRect();
    const ci = i.getBoundingClientRect();
    return { n: i.labels?.length ?? 0, texto: l?.textContent, visible: !!l && l.getClientRects().length > 0, fs: l ? getComputedStyle(l).fontSize : "", delante: !!cl && cl.right <= ci.left + 1 };
  });
  expect(r.n).toBe(1);
  expect(r.texto).toBe("Comando");
  expect(r.visible).toBe(true);
  expect(r.fs).toBe("12px");
  expect(r.delante).toBe(true);
});

test("C-9 negativo: sin la etiqueta (solo aria-label) el campo no tendría labels", async ({ page }) => {
  await abrir(page);
  await page.evaluate(() => document.getElementById("entrada-num-etiqueta")!.remove());
  expect(await page.locator("#entrada-num").evaluate((e) => (e as HTMLInputElement).labels?.length ?? 0)).toBe(0);
});
