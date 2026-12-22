// Visor v3 T-t3: estados con ícono + palabra, activo con borde de 3 px y reglas forced-colors (emulateMedia forcedColors:"active").
import { test, type Page } from "@playwright/test";
import { abrir, expect, tecla } from "./util";

const firma = (page: Page, sel: string) =>
  page.locator(sel).first().evaluate((e) => {
    const s = getComputedStyle(e);
    return { bg: s.backgroundColor, fg: s.color, borde: s.borderBottomWidth, borderColor: s.borderBottomColor, sombra: s.boxShadow };
  });

test.describe("forced-colors", () => {
  test.use({ colorScheme: "light" });

  test("T-t3: con forced-colors activo el botón activo se distingue del inactivo (borde 3 px y Highlight), no por sombra", async ({ page }) => {
    await page.emulateMedia({ forcedColors: "active" });
    await abrir(page);
    expect(await page.evaluate(() => matchMedia("(forced-colors: active)").matches)).toBe(true);
    const sel = '#barra-cad button[data-cad="X"]';
    const inactivo = await firma(page, sel);
    await tecla(page, "x");
    const activo = await firma(page, sel);
    expect(inactivo.borde).toBe("1px");
    expect(activo.borde).toBe("3px");
    expect(activo.bg, "Highlight sustituye al fondo").not.toBe(inactivo.bg);
    expect(activo.sombra).toBe("none");
    expect(inactivo.sombra).toBe("none");
    // la pestaña seleccionada también: borde de 3 px frente a 1 px
    const tabSel = await firma(page, '[role="tab"][aria-selected="true"]');
    const tabNo = await firma(page, '[role="tab"][aria-selected="false"]');
    expect(tabSel.borde).toBe("3px");
    expect(tabNo.borde).toBe("1px");
  });

  test("C-1 (7c): con forced-colors la pestaña activa de los 3 docks y de la cinta tiene texto distinto del fondo", async ({ page }) => {
    await page.emulateMedia({ forcedColors: "active" });
    await abrir(page);
    for (const lista of ["#tabs-izq", "#tabs-der", "#tabs-inf", "#cinta-tabs"]) {
      const f = await firma(page, `${lista} [role="tab"][aria-selected="true"]`);
      expect(f.fg, `${lista}: color del texto != fondo de la pestaña activa`).not.toBe(f.bg);
    }
  });

  test("T-t3 negativo: un botón activo que solo se distingue por box-shadow es indistinguible con forced-colors", async ({ page }) => {
    await page.emulateMedia({ forcedColors: "active" });
    await abrir(page);
    await page.evaluate(() => {
      const caja = document.createElement("div");
      caja.id = "ctrl-sombra";
      caja.innerHTML = '<button id="s-off" style="border:1px solid #000;background:#fff;color:#000">A</button><button id="s-on" style="border:1px solid #000;background:#fff;color:#000;box-shadow:inset 0 -3px 0 #00f">A</button>';
      document.body.append(caja);
    });
    const off = await firma(page, "#s-off");
    const on = await firma(page, "#s-on");
    expect(on).toEqual(off); // sombra anulada, colores forzados, mismo borde: no hay forma de saber cuál está activo
    // y sin forced-colors la sombra SÍ los distinguiría (el control detecta lo que debe)
    await page.emulateMedia({ forcedColors: "none" });
    expect((await firma(page, "#s-on")).sombra).not.toBe("none");
  });

  test("T-t3: las muestras de la leyenda conservan su color con forced-colors (forced-color-adjust: none)", async ({ page }) => {
    await page.emulateMedia({ forcedColors: "active" });
    await abrir(page);
    await page.evaluate(() => (window as any).__jej.colorearPor("tipo"));
    await page.getByRole("tab", { name: "Leyenda" }).click();
    const m = page.locator("#leyenda-clases .muestra").first();
    await expect(m).toBeVisible();
    expect(await m.evaluate((e) => getComputedStyle(e).forcedColorAdjust)).toBe("none");
    expect(await m.evaluate((e) => getComputedStyle(e).backgroundColor)).not.toBe("rgba(0, 0, 0, 0)");
  });
});

const tieneIconoYPalabra = (page: Page, sel: string, palabra: RegExp) =>
  page.locator(sel).first().evaluate(
    (e, p) => {
      const svg = e.querySelector("svg.icono");
      const r = svg?.getBoundingClientRect();
      return { icono: !!svg && !!r && r.width >= 12 && r.height >= 12, palabra: new RegExp(p).test(e.textContent ?? ""), ariaHidden: svg?.getAttribute("aria-hidden") };
    },
    palabra.source,
  );

test("T-t3: advertencia de georreferencia, FIXTURE y «sin dato» con ícono + palabra (no solo color)", async ({ page }) => {
  await abrir(page);
  expect(await tieneIconoYPalabra(page, "#estado-georef", /Sin declarar/)).toEqual({ icono: true, palabra: true, ariaHidden: "true" });
  expect(await tieneIconoYPalabra(page, "#estado-modelo .estado-fixture", /FIXTURE/)).toEqual({ icono: true, palabra: true, ariaHidden: "true" });
  // FIXTURE: neutro, borde discontinuo e ícono matraz
  const fx = page.locator("#estado-modelo .estado-fixture");
  expect(await fx.evaluate((e) => getComputedStyle(e).borderTopStyle)).toBe("dashed");
  await expect(fx.locator("svg.icono-fixture")).toHaveCount(1);
  await expect(page.locator("#estado-epsg")).toContainText("sin dato"); // literal, nunca vacío ni «—»
  await page.goto("/?linea=FX-L1&v=1&georef=validada");
  await page.waitForFunction(() => (window as any).__jej?.listo === true);
  expect(await tieneIconoYPalabra(page, "#estado-georef", /Georreferencia validada/)).toEqual({ icono: true, palabra: true, ariaHidden: "true" });
  await expect(page.locator("#estado-georef svg.icono-ok")).toHaveCount(1);
});

test("T-t3: los errores (caja de corte, estructura duplicada, comparación rechazada) llevan ícono y la palabra «Error»", async ({ page }) => {
  await abrir(page);
  // corte con caja inválida (E mín > E máx)
  await page.locator("#tab-corte").click();
  await page.locator("#corte-e_min_m").fill("99999999");
  await page.locator("#corte-aplicar").click();
  expect(await tieneIconoYPalabra(page, "#corte-mensaje", /Error/)).toEqual({ icono: true, palabra: true, ariaHidden: "true" });
  await expect(page.locator("#corte-mensaje svg.icono-error")).toHaveCount(1);
  // estructura con jej_id duplicado
  await page.evaluate(() => (window as any).__jej.mostrarEstructura([{ jej_id: "DUP-1", tipo: "TUBO", capa: "hdpe", grupo: null, desc: "a" }, { jej_id: "DUP-1", tipo: "TUBO", capa: "hdpe", grupo: null, desc: "b" }]));
  await page.getByRole("tab", { name: /Estructura|Árbol/ }).click();
  expect(await tieneIconoYPalabra(page, "#estructura-error", /Error/)).toEqual({ icono: true, palabra: true, ariaHidden: "true" });
  // comparación rechazada
  await page.evaluate(() => (window as any).__jej.aplicarComparacionJson({ esquema: "malo" }));
  await page.getByRole("tab", { name: "Leyenda" }).click();
  expect(await tieneIconoYPalabra(page, "#cmp-error", /Error/)).toEqual({ icono: true, palabra: true, ariaHidden: "true" });
  // control negativo: un mensaje vacío no deja ícono suelto (se oculta)
  await page.locator("#tab-corte").click();
  await page.locator("#corte-reset").click();
  await expect(page.locator("#corte-mensaje")).toBeHidden();
  expect(await page.locator("#corte-mensaje svg").count()).toBe(0);
});
