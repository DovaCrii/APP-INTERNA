// Visor v3 D-8 (ficha 7b): jerarquía de títulos. Las pestañas de dock son una tira; el h2 de cada panel es solo para lectores (no repite la pestaña);
// los subtítulos .sec-titulo son 12/600 en MAYÚSCULAS; la cabecera del inspector muestra tipo, ID con «Copiar» y la descripción en máx. 2 líneas.
import { test, type Page } from "@playwright/test";
import { abrir, expect } from "./util";

/** h2 visibles (fuera de .solo-lectores) y sus textos; y los .sec-titulo visibles con su estilo calculado. */
async function titulos(page: Page) {
  return page.evaluate(() => {
    const vis = (e: Element) => e.getClientRects().length > 0 && !e.closest(".solo-lectores, [hidden]");
    const h2 = [...document.querySelectorAll("#panel-izq h2, #panel-der h2, #dock-inf h2")].filter(vis).map((e) => (e.textContent ?? "").trim());
    const sec = [...document.querySelectorAll(".sec-titulo")].filter(vis).map((e) => {
      const s = getComputedStyle(e);
      return { t: (e.textContent ?? "").trim(), fs: s.fontSize, fw: s.fontWeight, tt: s.textTransform, ls: s.letterSpacing, bt: s.borderTopWidth };
    });
    const tabs = [...document.querySelectorAll('#tabs-izq [role=tab], #tabs-der [role=tab], #tabs-inf [role=tab]')].map((e) => (e.textContent ?? "").trim());
    return { h2, sec, tabs };
  });
}

async function recorrer(page: Page) {
  const todos: Awaited<ReturnType<typeof titulos>>[] = [];
  await page.locator("#dock-inf-alternar").click();
  await page.evaluate(() => (window as any).__jej.seleccionar(["FX-L1-S02"]));
  await page.evaluate(() => (window as any).__jej.ejecutar("medir"));
  for (const id of ["estructura", "capas", "vistas", "propiedades", "medicion", "corte", "boceto", "tabla", "leyenda", "resultados", "mensajes"]) {
    await page.locator(`#tab-${id}`).click();
    todos.push(await titulos(page));
  }
  return todos;
}

test("D-8: ningún h2 visible repite su pestaña y todos los .sec-titulo son 12/600 en mayúsculas con regla superior", async ({ page }) => {
  await abrir(page);
  const todos = await recorrer(page);
  let nSec = 0;
  for (const t of todos) {
    for (const h of t.h2) expect(t.tabs.some((x) => x.replace(/ \(\d+\)$/, "") === h), `h2 «${h}» repite una pestaña`).toBe(false);
    for (const s of t.sec) {
      nSec++;
      expect(s, s.t).toMatchObject({ fs: "12px", fw: "600", tt: "uppercase", bt: "1px" });
      expect(parseFloat(s.ls)).toBeCloseTo(0.48, 1); // 0,04 em × 12 px
    }
  }
  expect(nSec).toBeGreaterThan(3);
});

test("D-8 negativo: un h2 visible con el nombre de la pestaña, o un subtítulo con otro peso, se detectan", async ({ page }) => {
  await abrir(page);
  await page.evaluate(() => {
    const h = document.createElement("h2");
    h.textContent = "Capas";
    document.getElementById("capas")!.prepend(h);
    const s = document.createElement("h3");
    s.className = "sec-titulo";
    s.style.fontWeight = "400";
    s.textContent = "Inyectado";
    document.getElementById("capas")!.append(s);
  });
  await page.locator("#tab-capas").click();
  const t = await titulos(page);
  expect(t.h2).toContain("Capas");
  expect(t.sec.find((s) => s.t === "Inyectado")!.fw).toBe("400");
});

test("D-8: pestañas de dock en tira: alto = control, sin borde lateral, activa con barra de 3 px y 600", async ({ page }) => {
  await abrir(page);
  const m = await page.evaluate(() => {
    const act = document.querySelector<HTMLElement>("#tabs-der [aria-selected=true]")!;
    const ina = document.querySelector<HTMLElement>("#tabs-der [aria-selected=false]")!;
    const c = getComputedStyle(act);
    const ci = getComputedStyle(ina);
    const control = document.createElement("div");
    control.style.height = "var(--control-h)";
    document.body.append(control);
    const h = control.getBoundingClientRect().height;
    control.remove();
    return { h: act.getBoundingClientRect().height, control: h, bl: c.borderLeftWidth, br: c.borderRightWidth, bb: c.borderBottomWidth, fw: c.fontWeight, fwIna: ci.fontWeight, bgIna: ci.backgroundColor, bgAct: c.backgroundColor, cab: getComputedStyle(document.querySelector(".dock-cab")!).backgroundColor };
  });
  expect(Math.round(m.h)).toBe(Math.round(m.control));
  expect([m.bl, m.br, m.bb]).toEqual(["0px", "0px", "3px"]);
  expect([m.fw, m.fwIna]).toEqual(["600", "400"]);
  expect(m.bgAct).not.toBe(m.cab);
});

test("D-8: cabecera del inspector: tipo en 13/600, ID mono 12 con «Copiar» y descripción en máx. 2 líneas con tooltip", async ({ page }) => {
  await abrir(page);
  const larga = "descripción sintética muy larga ".repeat(12);
  await page.evaluate((d) => (window as any).__jej.mostrarPropiedades({ jej_id: "FX-L1-S02", nodo: "n", capa: "c", tipo: "TUBO", grupo: null, desc: d, ifc_guid: null, props: {} }), larga);
  const r = await page.evaluate(() => {
    const tipo = getComputedStyle(document.getElementById("prop-tipo")!);
    const id = getComputedStyle(document.querySelector("#prop-id .trunc")!);
    const d = document.getElementById("prop-desc")!;
    const cd = getComputedStyle(d);
    return { tipo: [document.getElementById("prop-tipo")!.textContent, tipo.fontSize, tipo.fontWeight], idFs: id.fontSize, idFam: id.fontFamily, copiar: !!document.getElementById("prop-copiar"), clamp: cd.webkitLineClamp, fs: cd.fontSize, hLinea: d.getBoundingClientRect().height, lh: parseFloat(cd.lineHeight), completo: d.textContent };
  });
  expect(r.tipo).toEqual(["TUBO", "13px", "600"]);
  expect(r.idFs).toBe("12px");
  expect(r.idFam).toMatch(/JetBrains Mono|monospace|Consolas/);
  expect(r.copiar).toBe(true);
  expect(r.clamp).toBe("2");
  expect(r.fs).toBe("13px");
  expect(r.hLinea).toBeLessThanOrEqual(r.lh * 2 + 1);
  expect(r.completo).toBe(larga); // el texto completo queda en el DOM y en el tooltip
  await page.locator("#prop-desc").hover();
  await page.waitForTimeout(700);
  await expect(page.locator("#tooltip")).toContainText("descripción sintética muy larga");
});
