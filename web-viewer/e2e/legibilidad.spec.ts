// Visor v3 T-t6: legibilidad medida sobre el DOM real: contraste ≥ 4,5 por nodo de texto, tamaño ≥ 12 px, pesos permitidos, 0 recortes sin .trunc y 0 solapes
// a 200 % (640×400, dsf 2), con raíz al 150 % y con el CSS de WCAG 1.4.12; a 1024×768 el estado completo y la cinta sin desborde. Cada criterio con control negativo.
import { test, type Page } from "@playwright/test";
import { auditar } from "./legibilidad";
import { abrir, expect } from "./util";

async function estadoRico(page: Page) {
  await page.locator("#dock-inf-alternar").click(); // tabla abierta
  await page.evaluate(() => (window as any).__jej.seleccionar(["FX-L1-S01"]));
  await page.waitForTimeout(150);
}

for (const esquema of ["light", "dark"] as const) {
  test(`T-t6 (${esquema}): contraste ≥ 4,5, tamaño ≥ 12 px y pesos permitidos en todos los nodos de texto visibles`, async ({ page }) => {
    await page.emulateMedia({ colorScheme: esquema });
    await abrir(page);
    await estadoRico(page);
    for (const t of ["vista", "modelo", "corte", "medir", "boceto", "comparar", "resultados"]) {
      await page.locator(`#cinta-tab-${t}`).click();
      const a = await auditar(page);
      expect(a.nodos).toBeGreaterThan(30);
      expect(a.contraste, `${t}: contraste`).toEqual([]);
      expect(a.tamano, `${t}: tamaño`).toEqual([]);
      expect(a.peso, `${t}: peso`).toEqual([]);
    }
    for (const tab of ["#tab-estructura", "#tab-vistas", "#tab-capas"]) {
      await page.locator(tab).click();
      const a = await auditar(page);
      expect([...a.contraste, ...a.tamano, ...a.peso], tab).toEqual([]);
    }
    for (const tab of ["#tab-leyenda", "#tab-resultados", "#tab-tabla"]) {
      await page.locator(tab).click();
      const a = await auditar(page);
      expect([...a.contraste, ...a.tamano, ...a.peso], tab).toEqual([]);
    }
  });
}

test("T-t6 negativos del auditor: un texto gris claro, de 10 px, en peso 500 o recortado se detecta", async ({ page }) => {
  await abrir(page);
  await page.evaluate(() => {
    const c = document.createElement("div");
    c.id = "inyectado";
    c.style.cssText = "position:fixed;left:400px;top:300px;width:60px;z-index:50;background:#fff;overflow:hidden;white-space:nowrap";
    c.innerHTML = '<span id="i1" style="color:#bbb">texto pálido</span><span id="i2" style="font-size:10px">chico</span><span id="i3" style="font-weight:500">medio</span><span id="i4">un texto bastante más largo que el ancho</span>';
    document.body.append(c);
  });
  const a = await auditar(page);
  expect(a.contraste.join()).toContain("span#i1");
  expect(a.tamano.join()).toContain("span#i2");
  expect(a.peso.join()).toContain("span#i3");
  expect(a.recortes.join()).toContain("div#inyectado");
  // con .trunc el recorte deliberado se acepta
  await page.evaluate(() => document.getElementById("inyectado")!.classList.add("trunc"));
  expect((await auditar(page)).recortes.join()).not.toContain("div#inyectado");
  // solape: dos textos en la misma caja
  await page.evaluate(() => {
    const d = document.createElement("div");
    d.style.cssText = "position:absolute;left:40px;top:6px;z-index:60;background:transparent";
    d.textContent = "SOLAPA";
    document.getElementById("cabecera")!.append(d);
  });
  expect((await auditar(page)).solapes.length).toBeGreaterThan(0);
});

test.describe("T-t6: 200 % de zoom (640×400 a dsf 2)", () => {
  test.use({ viewport: { width: 640, height: 400 }, deviceScaleFactor: 2 });
  test("0 recortes sin .trunc y 0 solapes en cabecera, cinta y barra de estado", async ({ page }) => {
    await abrir(page);
    const a = await auditar(page);
    expect(a.recortes, "recortes").toEqual([]);
    expect(a.solapes, "solapes").toEqual([]);
  });
});

test("T-t6: con la raíz al 150 % no hay recortes ni solapes (alturas en rem) y los tamaños escalan", async ({ page }) => {
  await abrir(page);
  await page.evaluate(() => (document.documentElement.style.fontSize = "150%"));
  await page.waitForTimeout(300);
  const a = await auditar(page, { minimoPx: 18 }); // 12 px × 1,5
  expect(a.tamano, "los textos escalan con la raíz").toEqual([]);
  expect(a.recortes, "recortes").toEqual([]);
  expect(a.solapes, "solapes").toEqual([]);
});

test("T-t6: con el CSS de WCAG 1.4.12 (interlineado 1,5, letras 0,12 em, palabras 0,16 em) no se pierde contenido", async ({ page }) => {
  await abrir(page);
  await page.addStyleTag({ content: "* { line-height: 1.5 !important; letter-spacing: 0.12em !important; word-spacing: 0.16em !important; } p { margin-bottom: 2em !important; }" });
  await page.evaluate(() => window.dispatchEvent(new Event("resize"))); // el visor recalcula la cinta ante cambios de estilo/ventana
  await page.waitForTimeout(300);
  const a = await auditar(page);
  expect(a.recortes, "recortes").toEqual([]);
  expect(a.solapes, "solapes").toEqual([]);
});

test.describe("T-t6: 1024×768", () => {
  test.use({ viewport: { width: 1024, height: 768 } });
  test("la barra de estado muestra completos E, N, EL, EPSG, datum y georreferencia, y la cinta no desborda", async ({ page }) => {
    await abrir(page);
    await page.evaluate(() => (window as any).__jej.seleccionar(["FX-L1-S01"]));
    const d = await page.locator("#barra-estado").evaluate((e) => ({ sw: e.scrollWidth, cw: e.clientWidth }));
    expect(d.sw, `barra de estado desborda ${d.sw} > ${d.cw}`).toBeLessThanOrEqual(d.cw);
    for (const id of ["estado-coord", "estado-epsg", "estado-datum", "estado-georef"]) {
      const r = await page.locator(`#${id}`).evaluate((e) => ({ vis: e.getClientRects().length > 0, dentro: e.getBoundingClientRect().right <= document.getElementById("barra-estado")!.getBoundingClientRect().right }));
      expect(r, id).toEqual({ vis: true, dentro: true });
    }
    for (const t of ["vista", "modelo", "corte", "medir", "boceto", "comparar"]) {
      await page.locator(`#cinta-tab-${t}`).click();
      await page.waitForTimeout(100);
      const b = await page.locator("#barra-cad").evaluate((e) => ({ sw: e.scrollWidth, cw: e.clientWidth }));
      expect(b.sw, `cinta ${t}`).toBeLessThanOrEqual(b.cw + 1);
    }
    const a = await auditar(page);
    expect(a.solapes, "solapes a 1024").toEqual([]);
  });
});

test("T-t6: la coma decimal queda alineada (±1 px) en una columna de cifras con las mismas decimales", async ({ page }) => {
  await abrir(page);
  await page.evaluate(() =>
    (window as any).__jej.mostrarPropiedades({ jej_id: "X", nodo: "n", capa: "c", tipo: "T", grupo: null, desc: "d", ifc_guid: null, props: { a_m: 5.5, b_m: 489573.214, c_m: 12.07, d_m: 1234.5, e_m: 0.003 } }),
  );
  const xs = await page.locator("#propiedades td.prop-valor.num").evaluateAll((tds) =>
    tds.map((td) => {
      const n = td.firstChild as Text;
      const i = n.textContent!.indexOf(",");
      const r = document.createRange();
      r.setStart(n, i);
      r.setEnd(n, i + 1);
      return r.getBoundingClientRect().left;
    }),
  );
  expect(xs).toHaveLength(5);
  expect(Math.max(...xs) - Math.min(...xs)).toBeLessThanOrEqual(1);
  // control negativo: sin cifras tabulares y alineadas a la izquierda la coma NO queda alineada
  await page.addStyleTag({ content: "td.prop-valor.num { text-align: left !important; font-variant-numeric: normal !important; }" });
  const ys = await page.locator("#propiedades td.prop-valor.num").evaluateAll((tds) =>
    tds.map((td) => {
      const n = td.firstChild as Text;
      const i = n.textContent!.indexOf(",");
      const r = document.createRange();
      r.setStart(n, i);
      r.setEnd(n, i + 1);
      return r.getBoundingClientRect().left;
    }),
  );
  expect(Math.max(...ys) - Math.min(...ys)).toBeGreaterThan(1);
});
