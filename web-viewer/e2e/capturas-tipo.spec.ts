// Capturas de revisión de diseño tipo (visor v3 T-t9). Etiqueta @capturas: NO corren en el e2e normal; se lanzan con `pixi run capturas-visor`.
// Matriz: 2 temas × 3 configuraciones × 12 estados (7 de T-t9 + «corte-pestana», «mensajes-panel», «georref-tras-pulsar» de 7c + «modo-lienzo» y «modo-lienzo-banda» de 7d) + extras (densidad cómoda, raíz 24 px, forced-colors). Salen a web-viewer/capturas/<CAPTURAS_DIR>
// (por defecto «tipo»); esa carpeta no se versiona. Solo datos sintéticos FIXTURE. No afirma nada: son imágenes para la revisión posterior de Opus.
import { mkdirSync } from "node:fs";
import { join } from "node:path";
import { test, type Page } from "@playwright/test";
import { abrir, clicEn, expect, lineasBarraEstado, segmentosCortados, tecla } from "./util";

const DIR = join(import.meta.dirname, "..", "capturas", process.env.CAPTURAS_DIR ?? "tipo");
mkdirSync(DIR, { recursive: true });

const CONFIGS = [
  { id: "1920x1080", viewport: { width: 1920, height: 1080 }, dsf: 1 },
  { id: "1024x768", viewport: { width: 1024, height: 768 }, dsf: 1 },
  { id: "1280x800-200", viewport: { width: 640, height: 400 }, dsf: 2 }, // 1280×800 a 200 % de zoom
] as const;

/** Fixture de estrés tipográfico (solo sintético): ID de 64 caracteres, N = 6.289.573,214, negativos de 9 dígitos y campos vacíos. */
const ESTRES = {
  jej_id: "FX-ESTRES-" + "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-".repeat(2).slice(0, 54),
  nodo: "FX-L1-N-ESTRES",
  capa: "FX-CAPA",
  tipo: "TUBO",
  grupo: null,
  desc: "",
  ifc_guid: null,
  props: { norte_m: 6289573.214, este_m: -123456789.5, cota_m: -987654321.125, largo_mm: 0.003, espesor_mm: null, vacio: "" },
};

type Estado = { id: string; preparar: (p: Page) => Promise<void> };
const ESTADOS: Estado[] = [
  { id: "reposo-seleccion", preparar: async (p) => void (await p.evaluate(() => (window as any).__jej.seleccionar(["FX-L1-S02"]))) },
  {
    id: "medir-resultado",
    preparar: async (p) => {
      await tecla(p, "m");
      const [a, b] = await p.evaluate(() => [(window as any).__jej.centroElemento("FX-L1-S02"), (window as any).__jej.centroElemento("FX-L1-S05")]);
      await clicEn(p, a);
      await clicEn(p, b);
    },
  },
  {
    id: "tabla-id-largo",
    preparar: async (p) => {
      await p.locator("#dock-inf-alternar").click();
      await p.locator("#tab-tabla").click();
      await p.evaluate((e) => (window as any).__jej.mostrarPropiedades(e), ESTRES);
    },
  },
  { id: "error-carga", preparar: async (p) => void (await p.locator("#carga-error .carga-tarjeta").waitFor()) }, // se abre con 404 en scene-config (ver abajo)
  {
    id: "corte-pestana",
    preparar: async (p) => {
      // en 1024 y a 200 % el dock derecho es una hoja: se abre con el comando de la cinta antes de elegir la pestaña
      if (!(await p.locator("#panel-der").isVisible())) await p.locator('button[data-cmd="dock-der"]').click();
      await p.locator("#tab-corte").click();
      await p.locator("#panel-der").waitFor({ state: "visible" });
    },
  },
  {
    id: "mensajes-panel",
    // se abre con el 404 real de scene-config (ver abajo): «Ver mensajes» abre el panel y el filtro queda en «Errores»
    preparar: async (p) => {
      await p.locator("#carga-ver-mensajes").click();
      await p.locator("#mensajes").waitFor({ state: "visible" });
      await p.locator("#mensajes-filtro").selectOption("error");
    },
  },
  {
    id: "georref-tras-pulsar",
    preparar: async (p) => {
      await p.locator("#estado-georef").click(); // R-3 (7d): abre el popover «Georreferencia NO validada» anclado sobre la insignia
      await p.locator("#popover-georef").waitFor({ state: "visible" });
      await p.waitForTimeout(300);
    },
  },
  {
    // R-1 (7d): modo lienzo con la banda de la cinta plegada (solo pestañas y «Salir del modo lienzo (H)»)
    id: "modo-lienzo",
    preparar: async (p) => {
      await tecla(p, "h");
      await p.locator("#cinta-salir-lienzo").waitFor({ state: "visible" });
      await p.waitForTimeout(300);
    },
  },
  {
    // R-1 (7d): modo lienzo con la banda desplegada (superpuesta) tras pulsar una pestaña
    id: "modo-lienzo-banda",
    preparar: async (p) => {
      await tecla(p, "h");
      await p.locator("#cinta-tab-vista").click();
      await p.locator("#cinta-banda").waitFor({ state: "visible" });
      await p.waitForTimeout(300);
    },
  },
  { id: "georref-no-validada", preparar: async (p) => void (await p.locator("#barra-estado").scrollIntoViewIfNeeded()) },
  {
    id: "tooltip-id-truncado",
    preparar: async (p) => {
      await p.evaluate((e) => (window as any).__jej.mostrarPropiedades(e), ESTRES);
      // en 1024 y a 200 % el dock derecho puede estar oculto: el comando «Propiedades» de la cinta lo abre
      await p.locator("#cinta-tab-modelo").click();
      await p.locator('#barra-cad button[data-comando="abrir-propiedades"], #barra-cad button:has-text("Propiedades")').first().click();
      const t = p.locator("#propiedades .trunc").first();
      await t.scrollIntoViewIfNeeded();
      await t.hover({ timeout: 5000 });
      await p.waitForTimeout(700);
    },
  },
  {
    id: "control-deshabilitado",
    preparar: async (p) => {
      await p.locator("#cinta-tab-corte").click();
      const b = p.locator('#barra-cad button[aria-disabled="true"]').first();
      if (await b.count()) await b.hover();
      await p.waitForTimeout(700);
    },
  },
];

for (const esquema of ["light", "dark"] as const) {
  for (const cfg of CONFIGS) {
    test.describe(`@capturas tipo ${esquema} ${cfg.id}`, () => {
      test.use({ colorScheme: esquema, viewport: cfg.viewport, deviceScaleFactor: cfg.dsf });
      for (const est of ESTADOS) {
        test(`${est.id} (${esquema}, ${cfg.id})`, async ({ page }) => {
          if (est.id === "error-carga" || est.id === "mensajes-panel") {
            // D-6: el error se provoca con un 404 real sobre scene-config (la línea no cambia las rutas de datos)
            await page.route("**/datos/scene-config-v1.json", (r) => r.fulfill({ status: 404, body: "no" }));
            await page.goto("/?linea=FX-L1&v=1");
          } else {
            await abrir(page, "linea=FX-L1&v=1");
          }
          await est.preparar(page);
          await page.waitForTimeout(150);
          // T2 (7e): en todos los estados tipo ningún segmento visible de la barra queda cortado ni a medias
          expect(await segmentosCortados(page), `segmentos de la barra cortados en ${est.id} (${esquema}, ${cfg.id})`).toEqual([]);
          await page.screenshot({ path: join(DIR, `${est.id}-${esquema}-${cfg.id}.png`) });
        });
      }
    });
  }
}

test.describe("@capturas tipo extras", () => {
  // D-7: la densidad se FIJA con su estado persistido (no se conmuta con un clic: en la segunda vuelta conmutaba de vuelta a «compacta»)
  for (const esquema of ["light", "dark"] as const) {
    test(`densidad cómoda (${esquema})`, async ({ page }) => {
      await page.emulateMedia({ colorScheme: esquema });
      await page.addInitScript(() => localStorage.setItem("jej.densidad", "comoda"));
      await abrir(page);
      const etiqueta = await page.locator("#densidad").innerText();
      if (etiqueta !== "Densidad: cómoda") throw new Error(`la captura cómoda dice «${etiqueta}»`);
      await page.locator("#dock-inf-alternar").click();
      await page.screenshot({ path: join(DIR, `extra-comoda-${esquema}.png`) });
    });
  }
  // D-1/D-3: hoja de dock abierta a 200 % de zoom (640×400 CSS a factor 2); la prueba falla si la hoja no está visible
  for (const esquema of ["light", "dark"] as const) {
    test.describe(`hoja a 200 % (${esquema})`, () => {
      test.use({ viewport: { width: 640, height: 400 }, deviceScaleFactor: 2 });
      test("hoja derecha abierta", async ({ page }) => {
        await page.emulateMedia({ colorScheme: esquema });
        await abrir(page);
        await page.locator('button[data-cmd="dock-der"]').click();
        await page.locator("#panel-der").waitFor({ state: "visible" });
        await page.screenshot({ path: join(DIR, `extra-hoja-200-${esquema}.png`) });
      });
    });
  }
  // C-4: hoja de dock a 200 % con una pieza seleccionada (la hoja muestra Propiedades de FX-L1-S02)
  for (const esquema of ["light", "dark"] as const) {
    test.describe(`hoja a 200 % con selección (${esquema})`, () => {
      test.use({ viewport: { width: 640, height: 400 }, deviceScaleFactor: 2 });
      test("hoja derecha con selección", async ({ page }) => {
        await page.emulateMedia({ colorScheme: esquema });
        await abrir(page);
        await page.evaluate(() => (window as any).__jej.seleccionar(["FX-L1-S02"]));
        await page.locator('button[data-cmd="dock-der"]').click();
        await page.locator("#panel-der").waitFor({ state: "visible" });
        await page.screenshot({ path: join(DIR, `extra-hoja-200-con-seleccion-${esquema}.png`) });
      });
    });
  }
  test("raíz de 24 px", async ({ page }) => {
    await abrir(page);
    await page.evaluate(() => (document.documentElement.style.fontSize = "24px"));
    await page.waitForTimeout(400);
    // T2 (7e): con raíz de 24 px (a 640×400 en la ficha; aquí a la ventana por defecto) la barra no pasa de 4 líneas y ningún segmento queda a medias
    expect(await segmentosCortados(page), "segmentos cortados con raíz 24 px").toEqual([]);
    expect(await lineasBarraEstado(page)).toBeLessThanOrEqual(4);
    await page.screenshot({ path: join(DIR, "extra-raiz-24px.png") });
  });
  test("raíz de 24 px a 640×400 (1280×800 a 200 %)", async ({ page }) => {
    await page.setViewportSize({ width: 640, height: 400 });
    await abrir(page);
    await page.evaluate(() => (document.documentElement.style.fontSize = "24px"));
    await page.waitForTimeout(400);
    // T2 (7e): hasta 4 líneas y ningún segmento a medias
    expect(await segmentosCortados(page), "segmentos cortados con raíz 24 px a 640×400").toEqual([]);
    expect(await lineasBarraEstado(page)).toBeLessThanOrEqual(4);
    await page.screenshot({ path: join(DIR, "extra-raiz-24px-640x400.png") });
  });
  // 7f T1b: error de carga a 640×400 (1280×800 a 200 %) con raíz de 24 px: cabecera del dock inferior degradada (compacta, pestañas al «⋯»)
  for (const esquema of ["light", "dark"] as const) {
    test.describe(`error-carga raíz 24 (${esquema})`, () => {
      test.use({ viewport: { width: 640, height: 400 }, deviceScaleFactor: 2 });
      test("error de carga a 640×400 con raíz de 24 px", async ({ page }) => {
        await page.emulateMedia({ colorScheme: esquema });
        await page.route("**/datos/scene-config-v1.json", (r) => r.fulfill({ status: 404, body: "no" }));
        await page.goto("/?linea=FX-L1&v=1");
        await page.locator("#carga-error .carga-tarjeta").waitFor();
        await page.evaluate(() => (document.documentElement.style.fontSize = "24px"));
        await page.waitForTimeout(400);
        expect(await segmentosCortados(page), "segmentos cortados en error-carga con raíz 24 px").toEqual([]);
        await page.screenshot({ path: join(DIR, `extra-error-carga-raiz-24px-${esquema}.png`) });
      });
    });
  }
  test("forced-colors", async ({ page }) => {
    await page.emulateMedia({ forcedColors: "active" });
    await abrir(page);
    await page.locator("#dock-inf-alternar").click();
    await page.screenshot({ path: join(DIR, "extra-forced-colors.png") });
  });
});
