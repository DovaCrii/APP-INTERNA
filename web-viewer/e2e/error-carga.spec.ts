// Visor v3 D-6 (ficha 7b): estado de error de carga centrado en el lienzo, con detalle, «Reintentar» y «Ver mensajes»; se registra en Mensajes.
import { test } from "@playwright/test";
import { expect } from "./util";

const RUTA = "**/datos/scene-config-v1.json";

test("D-6: con 404 en scene-config aparece el estado de error (role=alert una vez), sin barra de carga y con «Sin modelo»", async ({ page }) => {
  await page.route(RUTA, (r) => r.fulfill({ status: 404, body: "no" }));
  await page.goto("/?linea=FX-L1&v=1");
  const tarjeta = page.locator("#carga-error .carga-tarjeta");
  await expect(tarjeta).toBeVisible();
  await expect(page.locator('#carga-error [role="alert"]')).toHaveCount(1);
  await expect(tarjeta).toContainText("Error");
  await expect(tarjeta.locator("svg.icono-error")).toHaveCount(1);
  await expect(tarjeta.locator(".carga-titulo")).toHaveText("No se pudo cargar el modelo");
  await expect(page.locator("#carga-detalle")).toHaveText("FX-L1 v1 · HTTP 404 · scene-config-v1.json");
  await expect(page.locator("#carga")).toBeHidden();
  await expect(page.locator("#estado-modelo")).toContainText("Sin modelo");
  await expect(page.getByRole("button", { name: "Reintentar" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Ver mensajes" })).toBeVisible();
  // centrado en el lienzo (±2 px)
  const c = await page.evaluate(() => {
    const t = document.querySelector("#carga-error .carga-tarjeta")!.getBoundingClientRect();
    const l = document.getElementById("lienzo-contenedor")!.getBoundingClientRect();
    return { dx: Math.abs(t.left + t.width / 2 - (l.left + l.width / 2)), dy: Math.abs(t.top + t.height / 2 - (l.top + l.height / 2)) };
  });
  expect(c.dx).toBeLessThanOrEqual(2);
  expect(c.dy).toBeLessThanOrEqual(2);
  // «Ver mensajes» abre la pestaña con el error de carga (no se anuncia dos veces: el role=alert ya lo dijo)
  await page.getByRole("button", { name: "Ver mensajes" }).click();
  await expect(page.locator("#mensajes")).toBeVisible();
  await expect(page.locator('#mensajes-tabla tr[data-nivel="error"]')).toContainText("No se pudo cargar el modelo FX-L1 v1: HTTP 404 · scene-config-v1.json.");
  await expect(page.locator("#mensajes-vivo")).toHaveText("");
});

test("D-6: «Reintentar» tras recuperarse el recurso carga el modelo y oculta el error", async ({ page }) => {
  await page.route(RUTA, (r) => r.fulfill({ status: 404, body: "no" }));
  await page.goto("/?linea=FX-L1&v=1");
  await expect(page.locator("#carga-error .carga-tarjeta")).toBeVisible();
  await page.unroute(RUTA);
  await page.getByRole("button", { name: "Reintentar" }).click();
  await page.waitForFunction(() => (window as any).__jej?.listo === true, undefined, { timeout: 30_000 });
  await expect(page.locator("#carga-error")).toBeHidden();
  await expect(page.locator("#estado-modelo")).not.toContainText("Sin modelo");
});

test("D-6 negativo: con respuesta 200 no aparece el estado de error ni su mensaje", async ({ page }) => {
  await page.goto("/?linea=FX-L1&v=1");
  await page.waitForFunction(() => (window as any).__jej?.listo === true, undefined, { timeout: 30_000 });
  await expect(page.locator("#carga-error")).toBeHidden();
  await expect(page.locator('#carga-error [role="alert"]')).toHaveCount(0);
  const lista = await page.evaluate(() => (window as any).__jej.mensajes().lista);
  expect(lista.filter((m: any) => m.nivel === "error")).toHaveLength(0);
});

// C-8 (ficha 7c): sin modelo la georreferencia es un dato neutro (no un aviso) y el ViewCube con Inicio no se ofrece.
test("C-8: en error de carga el segmento dice «Georreferencia: sin dato», sin insignia de aviso y sin ViewCube", async ({ page }) => {
  await page.route(RUTA, (r) => r.fulfill({ status: 404, body: "no" }));
  await page.goto("/?linea=FX-L1&v=1");
  await expect(page.locator("#carga-error .carga-tarjeta")).toBeVisible();
  await expect(page.locator("#estado-georef")).toHaveText("Georreferencia: sin dato");
  await expect(page.locator("#estado-georef.badge-aviso")).toHaveCount(0);
  await expect(page.locator("#estado-georef .estado-aviso")).toHaveCount(0);
  await expect(page.locator("#viewcube")).toBeHidden();
  await expect(page.getByRole("button", { name: "Home: vista isométrica" })).toBeHidden();
});

test("C-8 negativo: con respuesta 200 la insignia de georreferencia y el ViewCube vuelven", async ({ page }) => {
  await page.goto("/?linea=FX-L1&v=1");
  await page.waitForFunction(() => (window as any).__jej?.listo === true, undefined, { timeout: 30_000 });
  await expect(page.locator("#estado-georef.badge-aviso")).toHaveCount(1);
  await expect(page.locator("#viewcube")).toBeVisible();
});

test("C-8: «Reintentar» con el recurso recuperado devuelve la insignia y el ViewCube", async ({ page }) => {
  await page.route(RUTA, (r) => r.fulfill({ status: 404, body: "no" }));
  await page.goto("/?linea=FX-L1&v=1");
  await expect(page.locator("#estado-georef")).toHaveText("Georreferencia: sin dato");
  await page.unroute(RUTA);
  await page.getByRole("button", { name: "Reintentar" }).click();
  await page.waitForFunction(() => (window as any).__jej?.listo === true, undefined, { timeout: 30_000 });
  await expect(page.locator("#estado-georef.badge-aviso")).toHaveCount(1);
  await expect(page.locator("#viewcube")).toBeVisible();
});

// R-11 (7d): sin modelo, Propiedades dice «Sin modelo cargado.»; con modelo (control) no.
test("R-11: en error de carga Propiedades muestra «Sin modelo cargado.»", async ({ page }) => {
  await page.route(RUTA, (r) => r.fulfill({ status: 404, body: "no" }));
  await page.goto("/?linea=FX-L1&v=1");
  await expect(page.locator("#carga-error .carga-tarjeta")).toBeVisible();
  await expect(page.locator("#propiedades")).toHaveText("Sin modelo cargado.");
});
test("R-11 negativo: con modelo cargado Propiedades no dice «Sin modelo cargado.»", async ({ page }) => {
  await page.goto("/?linea=FX-L1&v=1");
  await page.waitForFunction(() => (window as any).__jej?.listo === true);
  await expect(page.locator("#propiedades")).not.toContainText("Sin modelo cargado.");
});
