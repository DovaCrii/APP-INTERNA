// Encargo 9 T7: vistas del usuario (cámara en E/N/EL + miniatura 160×90) en localStorage.
import { test } from "@playwright/test";
import { abrir, estado, expect } from "./util";
import { hook, tab } from "./util-v2";

const CLAVE = "jej.vistas.FX-L1";
const guardar = async (page: any, nombre: string) => {
  await tab(page, "Vistas").click();
  await page.locator("#vista-nombre").fill(nombre);
  await page.locator("#vista-guardar").click();
};

test("T7: guardar una vista crea tarjeta con miniatura 160×90 PNG y persiste tras recargar", async ({ page }) => {
  await abrir(page);
  await page.keyboard.press("Escape");
  await page.locator("#lienzo").focus();
  await page.keyboard.press("1"); // planta
  await guardar(page, "Planta A");
  await expect(page.locator("#vistas-usuario li")).toHaveCount(1);
  const img = page.locator("#vistas-usuario img");
  await expect(img).toHaveAttribute("width", "160");
  await expect(img).toHaveAttribute("height", "90");
  const dim = await img.evaluate((i: HTMLImageElement) => i.decode().then(() => [i.naturalWidth, i.naturalHeight]));
  expect(dim).toEqual([160, 90]);
  const guardado = JSON.parse(await page.evaluate((k) => localStorage.getItem(k)!, CLAVE));
  expect(guardado.schema).toBe("jej.vistas-usuario/1");
  expect(guardado.vistas[0].miniatura.startsWith("data:image/png;base64,")).toBe(true);
  await page.reload();
  await page.waitForFunction(() => (window as any).__jej?.listo === true);
  await tab(page, "Vistas").click();
  await expect(page.locator("#vistas-usuario li")).toHaveCount(1);
  await expect(page.locator("#vistas-usuario")).toContainText("Planta A");
});

test("T7: aplicar una vista restituye la cámara en E/N/EL dentro de ±1 mm", async ({ page }) => {
  await abrir(page);
  await page.locator("#lienzo").focus();
  await page.keyboard.press("1");
  await page.waitForTimeout(250);
  const ref = (await estado(page)).camara;
  await guardar(page, "Base");
  await page.locator("#lienzo").focus();
  await page.keyboard.press("2"); // frontal: cambia la cámara
  await page.waitForTimeout(250);
  expect(Math.abs((await estado(page)).camara.pos[2] - ref.pos[2])).toBeGreaterThan(0.01);
  await tab(page, "Vistas").click();
  await page.locator("[data-vista-usuario]").first().click();
  await page.waitForTimeout(250);
  const ahora = (await estado(page)).camara;
  for (const k of ["pos", "mira"] as const) for (let i = 0; i < 3; i++) expect(Math.abs(ahora[k][i] - ref[k][i]), `${k}[${i}]`).toBeLessThanOrEqual(0.001);
  expect(ahora.proyeccion).toBe(ref.proyeccion);
});

test("T7: borrar quita la tarjeta y el almacenamiento", async ({ page }) => {
  await abrir(page);
  await guardar(page, "Una");
  await guardar(page, "Dos");
  await expect(page.locator("#vistas-usuario li")).toHaveCount(2);
  await page.locator("[data-borrar-vista='1']").click();
  await expect(page.locator("#vistas-usuario li")).toHaveCount(1);
  const g = JSON.parse(await page.evaluate((k) => localStorage.getItem(k)!, CLAVE));
  expect(g.vistas.map((v: any) => v.nombre)).toEqual(["Dos"]);
});

test("T7 negativo: contenido corrupto en localStorage da lista vacía y aviso visible; sin errores de consola", async ({ page }) => {
  await page.addInitScript((k) => localStorage.setItem(k, "{esto no es json"), CLAVE);
  const msgs = await abrir(page);
  await tab(page, "Vistas").click();
  await expect(page.locator("#vistas-usuario li")).toHaveCount(0);
  await expect(page.locator("#vistas-aviso")).toContainText("dañadas");
  expect(msgs.errores).toEqual([]);
  // no se borró nada hasta que el usuario guarde
  expect(await page.evaluate((k) => localStorage.getItem(k), CLAVE)).toBe("{esto no es json");
  await page.locator("#vista-nombre").fill("Nueva");
  await page.locator("#vista-guardar").click();
  await expect(page.locator("#vistas-usuario li")).toHaveCount(1);
  expect(JSON.parse(await page.evaluate((k) => localStorage.getItem(k)!, CLAVE)).vistas).toHaveLength(1);
});

test("T7 negativo: cuota excedida muestra el mensaje y conserva las vistas previas", async ({ page }) => {
  await abrir(page);
  await guardar(page, "Previa");
  await expect(page.locator("#vistas-usuario li")).toHaveCount(1);
  const crudo = await page.evaluate((k) => localStorage.getItem(k)!, CLAVE);
  await page.evaluate(() => {
    Storage.prototype.setItem = () => {
      const e = new DOMException("llena", "QuotaExceededError");
      throw e;
    };
  });
  await page.locator("#vista-nombre").fill("No cabe");
  await page.locator("#vista-guardar").click();
  await expect(page.locator("#vistas-mensaje")).toContainText("No hay espacio");
  await expect(page.locator("#vistas-usuario li")).toHaveCount(1);
  await expect(page.locator("#vistas-usuario")).toContainText("Previa");
  await expect(page.locator("#vistas-usuario")).not.toContainText("No cabe");
  expect(await page.evaluate((k) => localStorage.getItem(k)!, CLAVE)).toBe(crudo);
  expect((await hook<any[]>(page, "vistasUsuario")).map((v) => v.nombre)).toEqual(["Previa"]);
});

test("T7 negativo: nombre vacío no guarda y lo dice", async ({ page }) => {
  await abrir(page);
  await tab(page, "Vistas").click();
  await page.locator("#vista-guardar").click();
  await expect(page.locator("#vistas-mensaje")).toContainText("Escribe un nombre");
  expect(await page.evaluate((k) => localStorage.getItem(k), CLAVE)).toBeNull();
});

test("T7: un nombre con HTML se muestra como texto, no como marcado", async ({ page }) => {
  await abrir(page);
  await guardar(page, '<img src=x onerror="window.__v=1">');
  await expect(page.locator("#vistas-usuario li")).toHaveCount(1);
  expect(await page.evaluate(() => (window as any).__v)).toBeUndefined();
  await expect(page.locator("#vistas-usuario .vista-nombre")).toHaveText('<img src=x onerror="window.__v=1">');
});
