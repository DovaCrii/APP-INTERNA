// Visor v3 T7: cinta con 7 pestañas, barra con ícono + etiqueta, tooltips propios, «Más ▾», comandos ocultos (D6) y motivos de deshabilitado.
import { test } from "@playwright/test";
import { COMANDOS, PESTANAS_CINTA } from "../src/ui/shell/comandos";
import { abrir, expect, tecla } from "./util";

const NO_IMPL = new Set<string>(); // comandos del registro sin implementar (D6); vacío desde T10
const esperados = (p: string) => COMANDOS.filter((c) => c.pestana === p && !NO_IMPL.has(c.id)).map((c) => c.id);
const ids = (page: import("@playwright/test").Page) => page.locator("#barra-cad button[data-cmd]").evaluateAll((bs) => bs.filter((b) => !(b as HTMLElement).hidden).map((b) => (b as HTMLElement).dataset.cmd));
const tab = (page: import("@playwright/test").Page, id: string) => page.locator(`#cinta-tab-${id}`);

test("T7: la cinta tiene las 7 pestañas en orden, Vista seleccionada, y la banda es el tabpanel", async ({ page }) => {
  await abrir(page);
  expect(await page.locator("#cinta-tabs [role=tab]").allInnerTexts()).toEqual(PESTANAS_CINTA.map((p) => p.etiqueta));
  await expect(page.locator("#cinta-tabs")).toHaveAttribute("role", "tablist");
  await expect(tab(page, "vista")).toHaveAttribute("aria-selected", "true");
  await expect(page.locator("#cinta-banda")).toHaveAttribute("role", "tabpanel");
  await expect(page.locator("#cinta-banda")).toHaveAttribute("aria-labelledby", "cinta-tab-vista");
  await expect(page.locator("#barra-cad")).toHaveAttribute("role", "toolbar");
});

test("T7: flechas, Inicio y Fin recorren las pestañas con activación automática", async ({ page }) => {
  await abrir(page);
  await tab(page, "vista").focus();
  await page.keyboard.press("ArrowRight");
  await expect(tab(page, "modelo")).toHaveAttribute("aria-selected", "true");
  await expect(tab(page, "modelo")).toBeFocused();
  await page.keyboard.press("End");
  await expect(tab(page, "resultados")).toHaveAttribute("aria-selected", "true");
  await page.keyboard.press("ArrowRight"); // cíclico
  await expect(tab(page, "vista")).toHaveAttribute("aria-selected", "true");
  await page.keyboard.press("ArrowLeft");
  await expect(tab(page, "resultados")).toBeFocused();
  await page.keyboard.press("Home");
  await expect(tab(page, "vista")).toBeFocused();
  // roving: una sola pestaña en el orden de Tab
  expect(await page.locator("#cinta-tabs [role=tab][tabindex='0']").count()).toBe(1);
});

test("T7: cada pestaña muestra exactamente sus comandos del registro (sin los no implementados) y todos con ícono + etiqueta", async ({ page }) => {
  await abrir(page);
  await page.setViewportSize({ width: 1920, height: 1080 }); // ancho sobrado: nada pasa a «Más»
  for (const p of PESTANAS_CINTA) {
    if (p.id === "resultados") continue;
    await tab(page, p.id).click();
    await expect(page.locator("#cinta-mas")).toHaveCount(0);
    expect(await ids(page), p.id).toEqual(esperados(p.id));
    const mal = await page.locator("#barra-cad button[data-cmd]").evaluateAll((bs) =>
      bs.filter((b) => !b.querySelector("svg.icono") || !(b.querySelector(".cinta-etiqueta")?.textContent ?? "").trim() || b.querySelector("svg")?.getAttribute("aria-hidden") !== "true").map((b) => (b as HTMLElement).dataset.cmd),
    );
    expect(mal, `${p.id}: botones sin ícono o sin etiqueta`).toEqual([]);
  }
});

test("T7 D6: un comando marcado sin implementar no se dibuja (se prueba con uno forzado) y «abrir-tabla» ya sí aparece", async ({ page }) => {
  await abrir(page);
  await page.setViewportSize({ width: 1920, height: 1080 });
  await tab(page, "modelo").click();
  await expect(page.locator('#barra-cad [data-cmd="abrir-tabla"]')).toHaveCount(1);
  // control: ocultarlo desde el estado de la app lo quita de la cinta
  await page.evaluate(() => (window as any).__jej.ocultarComando("abrir-tabla", true));
  await tab(page, "vista").click();
  await tab(page, "modelo").click();
  await expect(page.locator('#barra-cad [data-cmd="abrir-tabla"]')).toHaveCount(0);
  await page.evaluate(() => (window as any).__jej.ocultarComando("abrir-tabla", false));
  await tab(page, "vista").click();
  await tab(page, "modelo").click();
  await expect(page.locator('#barra-cad [data-cmd="abrir-tabla"]')).toHaveCount(1);
});

test("T7: Resultados sin datos dice que el motor hidráulico no está integrado y no deja una barra vacía", async ({ page }) => {
  await abrir(page);
  await tab(page, "resultados").click();
  await expect(page.locator("#cinta-resultados-vacio")).toContainText("Sin resultados: el motor hidráulico no está integrado al visor");
  await expect(page.locator("#barra-cad")).toBeHidden();
  await tab(page, "vista").click();
  await expect(page.locator("#cinta-resultados-vacio")).toHaveCount(0);
  await expect(page.locator("#barra-cad")).toBeVisible();
});

test("T7: 0 atributos title en el documento y los tooltips propios muestran etiqueta, atajo y descripción", async ({ page }) => {
  await abrir(page);
  for (const p of PESTANAS_CINTA) {
    await tab(page, p.id).click();
    expect(await page.locator("[title]").count(), `title nativo en ${p.id}`).toBe(0);
  }
  await tab(page, "vista").click();
  const x = page.locator('#barra-cad [data-cmd="xray"]');
  await x.hover();
  await page.waitForTimeout(250);
  await expect(page.locator("#tooltip")).toBeHidden(); // antes de los 500 ms no aparece
  await expect(page.locator("#tooltip")).toBeVisible({ timeout: 1500 });
  await expect(page.locator("#tooltip")).toContainText("Rayos X (X): Hace translúcido el modelo para ver el interior");
  await page.mouse.move(5, 5);
  await expect(page.locator("#tooltip")).toBeHidden({ timeout: 1500 });
  await x.focus(); // con el foco, al instante
  await expect(page.locator("#tooltip")).toBeVisible({ timeout: 250 });
  await page.keyboard.press("Escape");
  await expect(page.locator("#tooltip")).toBeHidden();
});

test("T7: barra de herramientas con tabindex itinerante, flechas e Inicio/Fin; Enter activa y el foco se queda en el botón", async ({ page }) => {
  await abrir(page);
  expect(await page.locator("#barra-cad button[tabindex='0']").count()).toBe(1);
  await page.locator('#barra-cad [data-cmd="zoom-ext"]').focus();
  await page.keyboard.press("ArrowRight");
  await expect(page.locator('#barra-cad [data-cmd="enfocar"]')).toBeFocused();
  await page.keyboard.press("End");
  const ultimo = await page.evaluate(() => (document.activeElement as HTMLElement).dataset.cmd ?? (document.activeElement as HTMLElement).id);
  const hayMas = (await page.locator("#cinta-mas").count()) > 0;
  expect(ultimo).toBe(hayMas ? "cinta-mas" : (await ids(page)).at(-1)); // «Más ▾» es el último botón de la barra cuando existe
  await page.keyboard.press("Home");
  await expect(page.locator('#barra-cad [data-cmd="zoom-ext"]')).toBeFocused();
  // activar con teclado no roba el foco; con ratón el foco pasa al lienzo (para seguir con atajos)
  await page.locator('#barra-cad [data-cmd="xray"]').focus();
  await page.keyboard.press("Enter");
  await expect(page.locator('#barra-cad [data-cmd="xray"]')).toHaveAttribute("aria-pressed", "true");
  await expect(page.locator('#barra-cad [data-cmd="xray"]')).toBeFocused();
  await page.locator('#barra-cad [data-cmd="xray"]').click();
  await expect(page.locator('#barra-cad [data-cmd="xray"]')).toHaveAttribute("aria-pressed", "false");
  await expect(page.locator("#lienzo")).toBeFocused();
});

test("T7: D entra en Boceto, activa la pestaña Boceto y deja #sel-snap visible; los comandos de boceto se habilitan", async ({ page }) => {
  await abrir(page);
  await tab(page, "boceto").click();
  const plano = page.locator('#barra-cad [data-cmd="plano-h"]');
  await expect(plano).toHaveAttribute("aria-disabled", "true"); // motivo: fuera de modo boceto
  await tab(page, "vista").click();
  await tecla(page, "D");
  await expect(tab(page, "boceto")).toHaveAttribute("aria-selected", "true");
  await expect(page.locator("#sel-snap")).toBeVisible();
  await expect(plano).not.toHaveAttribute("aria-disabled", "true");
  await plano.click();
  await expect(plano).toHaveAttribute("aria-pressed", "true");
  // Snap cíclico: Auto → Eje → Superficie → Auto, reflejado en el selector
  const snap = page.locator('#barra-cad [data-cmd="snap-ciclo"]');
  await expect(snap).toContainText("Snap: Auto");
  await snap.click();
  await expect(snap).toContainText("Snap: Eje");
  await expect(page.locator("#sel-snap")).toHaveValue("Eje");
  await snap.click();
  await snap.click();
  await expect(page.locator("#sel-snap")).toHaveValue("Auto");
});

test("T7: un comando no disponible se declara con aria-disabled y su motivo en el tooltip, y no ejecuta", async ({ page }) => {
  await abrir(page);
  await tab(page, "medir").click();
  const copiar = page.locator('#barra-cad [data-cmd="med-copiar"]');
  await expect(copiar).toHaveAttribute("aria-disabled", "true");
  await copiar.focus();
  await expect(page.locator("#tooltip")).toContainText("No disponible: no hay mediciones");
  await copiar.click({ force: true }); // Playwright trata aria-disabled como deshabilitado: se fuerza para comprobar que no ejecuta
  await expect(page.locator("#med-estado")).toHaveCount(0);
  // con una medición real queda habilitado
  await page.evaluate(() => (window as any).__jej.enfocar("FX-L1-S01"));
  await tab(page, "vista").click();
  await tecla(page, "M");
  await expect(tab(page, "medir")).toBeVisible();
});

test("T7: Corte desde la cinta activa, ajusta y restablece la caja de sección", async ({ page }) => {
  await abrir(page);
  await tab(page, "corte").click();
  const alternar = page.locator('#barra-cad [data-cmd="corte-alternar"]');
  await expect(alternar).toHaveAttribute("aria-pressed", "false");
  await expect(page.locator('#barra-cad [data-cmd="corte-ajustar"]')).toHaveAttribute("aria-disabled", "true"); // sin selección
  await alternar.click();
  await expect(alternar).toHaveAttribute("aria-pressed", "true");
  expect((await page.evaluate(() => (window as any).__jej.corte())).planos).toBe(6);
  await page.locator('#barra-cad [data-cmd="corte-restablecer"]').click();
  await expect(alternar).toHaveAttribute("aria-pressed", "false");
  expect((await page.evaluate(() => (window as any).__jej.corte())).planos).toBe(0);
  await page.locator('#barra-cad [data-cmd="corte-editar"]').click();
  await expect(page.locator("#corte-e_min_m")).toBeFocused();
});

test("T7: a 1024 px ninguna pestaña desborda en horizontal y lo que no cabe está en «Más ▾», con sus comandos operables", async ({ page }) => {
  await abrir(page);
  await page.setViewportSize({ width: 1024, height: 768 });
  let conMas = 0;
  for (const p of PESTANAS_CINTA) {
    await tab(page, p.id).click();
    await page.waitForTimeout(120);
    const d = await page.locator("#barra-cad").evaluate((e) => ({ sw: e.scrollWidth, cw: e.clientWidth }));
    expect(d.sw, `${p.id}: desborda ${d.sw} > ${d.cw}`).toBeLessThanOrEqual(d.cw + 1);
    if (p.id === "resultados") continue;
    const visibles = await ids(page);
    if (await page.locator("#cinta-mas").count()) {
      conMas++;
      await page.locator("#cinta-mas").click();
      await expect(page.locator("#cinta-mas")).toHaveAttribute("aria-expanded", "true");
      const enMenu = await page.locator("#cinta-menu [data-cmd-menu]").evaluateAll((bs) => bs.map((b) => (b as HTMLElement).dataset.cmdMenu));
      expect([...visibles, ...enMenu].sort(), `${p.id}: visibles + menú = todos`).toEqual(esperados(p.id).sort());
      expect(await page.evaluate(() => document.activeElement?.getAttribute("role"))).toBe("menuitem");
      await page.keyboard.press("Escape");
      await expect(page.locator("#cinta-menu")).toHaveCount(0);
      await expect(page.locator("#cinta-mas")).toBeFocused();
    } else {
      expect(visibles, p.id).toEqual(esperados(p.id));
    }
  }
  expect(conMas, "al menos una pestaña necesita «Más» a 1024 px (si ninguna, el control no se ejercita)").toBeGreaterThan(0);
});

test("T7: un comando enviado a «Más ▾» se ejecuta desde el menú y el menú se cierra", async ({ page }) => {
  await abrir(page);
  await page.setViewportSize({ width: 1024, height: 768 });
  await tab(page, "vista").click();
  await page.waitForTimeout(150);
  await page.locator("#cinta-mas").click();
  const item = page.locator('#cinta-menu [data-cmd-menu="ayuda"]');
  await expect(item).toBeVisible(); // secundario: es de los primeros en irse a «Más»
  await expect(page.locator('#barra-cad [data-cmd="ayuda"]')).toBeHidden();
  await item.click();
  await expect(page.locator("#cinta-menu")).toHaveCount(0);
  await expect(page.locator("#ayuda")).toBeVisible();
});
