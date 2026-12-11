// Visor v3 R-10 (ficha 7e): sin modelo cargado (404 en scene-config) los comandos con `requiereModelo` quedan aria-disabled con el motivo único
// «No disponible: no hay modelo cargado» (prioridad sobre cualquier otro motivo), su atajo no hace nada y «Reintentar» con 200 los rehabilita.
import { test, type Page } from "@playwright/test";
import { COMANDOS, PESTANAS_CINTA } from "../src/ui/shell/comandos";
import { expect } from "./util";

const RUTA = "**/datos/scene-config-v1.json";
const MOTIVO = "No disponible: no hay modelo cargado";
// exentos con motivo propio (no es «sin modelo»): sin mediciones / fuera de boceto / sin comparación
const EXENTOS_CON_MOTIVO_PROPIO = new Set(["med-copiar", "bo-exportar", "cmp-ver-a", "cmp-ver-b"]);

async function conError(page: Page) {
  await page.route(RUTA, (r) => r.fulfill({ status: 404, body: "no" }));
  await page.goto("/?linea=FX-L1&v=1");
  await expect(page.locator("#carga-error .carga-tarjeta")).toBeVisible();
}

/** Recorre las pestañas de la cinta y devuelve, por comando con botón, si el botón (visible u oculto en «Más ▾») está aria-disabled. */
async function estadoDeLaCinta(page: Page): Promise<Record<string, { disabled: boolean; visible: boolean }>> {
  const r: Record<string, { disabled: boolean; visible: boolean }> = {};
  for (const p of PESTANAS_CINTA) {
    await page.locator(`#cinta-tab-${p.id}`).click();
    const lista = await page.locator("#barra-cad button[data-cmd]").evaluateAll((bs) => bs.map((b) => ({ id: (b as HTMLElement).dataset.cmd!, disabled: b.getAttribute("aria-disabled") === "true", visible: !(b as HTMLElement).hidden })));
    for (const b of lista) r[b.id] = { disabled: b.disabled, visible: b.visible };
  }
  return r;
}

test.describe("R-10 sin modelo", () => {
  test("los comandos que requieren modelo salen aria-disabled en la cinta; los exentos no (salvo su motivo propio)", async ({ page }) => {
    await conError(page);
    const est = await estadoDeLaCinta(page);
    const conBoton = COMANDOS.filter((c) => c.pestana);
    const req = conBoton.filter((c) => c.requiereModelo);
    expect(req.length, "comandos que requieren modelo y tienen botón en la cinta (de 31, 8 no tienen botón: rest-*, bo-entrada, bo-deshacer, bo-cerrar)").toBe(23);
    for (const c of req) {
      expect(est[c.id], `${c.id} tiene botón`).toBeDefined();
      expect(est[c.id].disabled, `${c.id} aria-disabled`).toBe(true);
    }
    const ex = conBoton.filter((c) => !c.requiereModelo);
    expect(ex.length).toBe(15);
    for (const c of ex) {
      expect(est[c.id], `${c.id} tiene botón`).toBeDefined();
      expect(est[c.id].disabled, `${c.id} aria-disabled (solo con motivo propio)`).toBe(EXENTOS_CON_MOTIVO_PROPIO.has(c.id));
    }
  });

  test("el tooltip dice «No disponible: no hay modelo cargado», también donde otro motivo competía (Ajustar a selección, Snap, Plano A)", async ({ page }) => {
    await conError(page);
    for (const [pestana, id] of [["vista", "zoom-ext"], ["corte", "corte-ajustar"], ["boceto", "snap-ciclo"], ["boceto", "plano-a"]] as const) {
      await page.locator(`#cinta-tab-${pestana}`).click();
      const b = page.locator(`#barra-cad button[data-cmd="${id}"]`);
      await b.hover();
      await expect(page.locator("#tooltip")).toContainText(MOTIVO, { timeout: 3000 });
      expect(await page.locator("#tooltip").innerText(), `${id}: un solo motivo`).not.toMatch(/selecciona una pieza|activa el modo Boceto/);
      await page.mouse.move(5, 5);
    }
    // un exento con motivo propio conserva el suyo
    await page.locator("#cinta-tab-medir").click();
    await page.locator('#barra-cad button[data-cmd="med-copiar"]').hover();
    await expect(page.locator("#tooltip")).toContainText("No disponible: no hay mediciones", { timeout: 3000 });
  });

  test.describe("«Más ▾» a 200 % (640×400)", () => {
    test.use({ viewport: { width: 640, height: 400 }, deviceScaleFactor: 2 });
    test("los ítems del menú de los comandos que requieren modelo salen aria-disabled con el motivo", async ({ page }) => {
      await conError(page);
      let vistos = 0;
      for (const p of PESTANAS_CINTA) {
        await page.locator(`#cinta-tab-${p.id}`).click();
        await page.waitForTimeout(300); // el reflujo de «Más ▾» corre en el siguiente fotograma
        if (!(await page.locator("#cinta-mas").count())) continue;
        await page.locator("#cinta-mas").click();
        const items = await page.locator("#cinta-menu [data-cmd-menu]").evaluateAll((its) => its.map((i) => ({ id: (i as HTMLElement).dataset.cmdMenu!, disabled: i.getAttribute("aria-disabled") === "true", texto: (i as HTMLElement).innerText })));
        for (const it of items) {
          const c = COMANDOS.find((x) => x.id === it.id)!;
          if (c.requiereModelo) {
            vistos++;
            expect(it.disabled, `${it.id} en «Más» aria-disabled`).toBe(true);
            expect(it.texto, it.id).toContain(MOTIVO);
          }
        }
        await page.keyboard.press("Escape");
      }
      expect(vistos, "algún comando que requiere modelo cayó en «Más ▾»").toBeGreaterThan(0);
    });
  });

  test("el atajo Z con el foco en el lienzo no mueve la cámara ni lanza excepción", async ({ page }) => {
    const errores: string[] = [];
    page.on("pageerror", (e) => errores.push(e.message));
    await conError(page);
    const antes = JSON.stringify(await page.evaluate(() => (window as any).__jej.estado().camara));
    await page.locator("#lienzo").focus();
    for (const k of ["z", "1", "x", "m", "d"]) await page.keyboard.press(k);
    await page.waitForTimeout(200);
    expect(JSON.stringify(await page.evaluate(() => (window as any).__jej.estado().camara))).toBe(antes);
    expect(await page.evaluate(() => (window as any).__jej.estado().modo), "M y D tampoco cambian el modo").toBe("nav");
    expect(errores).toEqual([]);
  });

  test("tras «Reintentar» con 200 ningún comando queda deshabilitado por falta de modelo; la cinta vuelve a informar su ayuda sin el motivo", async ({ page }) => {
    await conError(page);
    await page.unroute(RUTA);
    await page.getByRole("button", { name: "Reintentar" }).click();
    await page.waitForFunction(() => (window as any).__jej?.listo === true, undefined, { timeout: 30_000 });
    const est = await estadoDeLaCinta(page);
    for (const c of COMANDOS.filter((x) => x.requiereModelo && x.pestana)) {
      if (EXENTOS_CON_MOTIVO_PROPIO.has(c.id)) continue;
      // con modelo: solo pueden seguir deshabilitados por motivos propios (sin selección, fuera de boceto)
      if (["corte-ajustar", "med-borrar", "herr-ruta", "herr-nota", "plano-a", "plano-h", "plano-v", "snap-ciclo", "bo-limpiar"].includes(c.id)) continue;
      expect(est[c.id].disabled, `${c.id} sin aria-disabled con modelo`).toBe(false);
    }
    await page.locator("#cinta-tab-vista").click();
    await page.locator("#barra-cad button[data-cmd='zoom-ext']").hover();
    await expect(page.locator("#tooltip")).not.toContainText("no hay modelo cargado", { timeout: 3000 });
    await expect(page.locator("#tooltip")).toBeVisible();
  });
});
