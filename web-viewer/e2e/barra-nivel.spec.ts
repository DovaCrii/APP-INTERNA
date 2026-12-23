// Visor v3 D-10 (ficha 7b): la barra de estado se adapta a su ancho (consulta de contenedor): <72 rem selección corta y modelo «v1 · 18 el.»;
// <48 rem el modelo se reduce a la insignia FIXTURE. E, N, EL, EPSG, datum e insignia de georreferencia nunca se ocultan ni se truncan a menos de 4 caracteres.
import { test, type Page } from "@playwright/test";
import { abrir, angostarHasta, expect, lineasBarraEstado, segmentosCortados, tecla } from "./util";

const visibleTexto = (page: Page, sel: string) =>
  page.locator(sel).evaluate((e) => {
    const c = e.cloneNode(true) as HTMLElement;
    c.querySelectorAll(".solo-lectores, [hidden], svg").forEach((x) => x.remove());
    return (c.textContent ?? "").replace(/\s+/g, " ").trim();
  });

/** Caracteres visibles mínimos de los elementos truncados de la barra: ancho disponible / ancho de «0» en su fuente. */
const truncados = (page: Page) =>
  page.evaluate(() => {
    const c = document.createElement("canvas").getContext("2d")!;
    return [...document.querySelectorAll<HTMLElement>("#barra-estado .trunc")]
      .filter((e) => e.scrollWidth > e.clientWidth + 1)
      .map((e) => {
        const s = getComputedStyle(e);
        c.font = `${s.fontWeight} ${s.fontSize} ${s.fontFamily}`;
        return { id: e.parentElement!.id, chars: e.clientWidth / c.measureText("0").width, texto: e.textContent };
      });
  });

async function preparar(page: Page) {
  await abrir(page);
  await page.evaluate(() => (window as any).__jej.seleccionar(["FX-L1-S02"]));
}

test.describe("D-10 ancho (1920)", () => {
test.use({ viewport: { width: 1920, height: 1080 } }); // a 1280 el nivel sube por desborde (C-3); el nivel 0 completo se conserva a 1920
test("D-10 ancho (1920): selección «Selección: 1 · FX-L1-S02» y modelo completo, sin truncar a menos de 4 caracteres", async ({ page }) => {
  await preparar(page);
  await expect(page.locator("#estado-sel")).toHaveText("Selección: 1 · FX-L1-S02");
  expect(await visibleTexto(page, "#estado-sel")).toContain("Selección:");
  await expect(page.locator("#estado-modelo")).toContainText("FX-L1 v1 · 18 elementos");
  for (const x of await truncados(page)) expect(x.chars, `${x.id}: «${x.texto}»`).toBeGreaterThanOrEqual(4); // criterio de la ficha: nunca <4 caracteres antes de «…»
});
});

test.describe("D-10 medio (1024)", () => {
  test.use({ viewport: { width: 1024, height: 768 } });
  test("la selección pasa a ícono + «1 · FX-L1-S02» y el modelo a «v1 · 18 el.» con el texto completo en el tooltip", async ({ page }) => {
    await preparar(page);
    expect(await visibleTexto(page, "#estado-sel")).toBe("1 · FX-L1-S02");
    await expect(page.locator("#estado-sel svg")).toBeVisible();
    await expect(page.locator("#estado-sel")).toHaveText("Selección: 1 · FX-L1-S02"); // el nombre accesible no cambia
    await expect(page.locator("#estado-modelo .trunc")).toHaveText("v1 · 18 el.");
    await page.locator("#estado-modelo").hover();
    await page.waitForTimeout(700);
    await expect(page.locator("#tooltip")).toContainText("FX-L1 v1 · 18 elementos");
    for (const id of ["estado-coord", "estado-epsg", "estado-datum", "estado-georef"]) await expect(page.locator(`#${id}`)).toBeVisible();
  });
});

test.describe("D-10 estrecho (640×400, dsf 2)", () => {
  test.use({ viewport: { width: 640, height: 400 }, deviceScaleFactor: 2 });
  test("el modelo se reduce a la insignia FIXTURE; E, N, EL, EPSG, datum y georreferencia siguen visibles; ningún truncado con menos de 4 caracteres", async ({ page }) => {
    await preparar(page);
    await expect(page.locator("#estado-modelo .estado-fixture")).toBeVisible();
    await expect(page.locator("#estado-modelo .trunc")).toHaveCount(0);
    for (const id of ["estado-coord", "estado-epsg", "estado-datum", "estado-georef"]) await expect(page.locator(`#${id}`)).toBeVisible();
    const t = await truncados(page);
    for (const x of t) expect(x.chars, `${x.id}: «${x.texto}»`).toBeGreaterThanOrEqual(4);
  });
  test("negativo: con el segmento de selección forzado a 1 rem la medición lo detecta (menos de 4 caracteres)", async ({ page }) => {
    await preparar(page);
    await page.addStyleTag({ content: "#barra-estado #estado-sel { min-width: 0 !important; max-width: 1.2rem !important; flex: none !important; } #estado-sel .trunc { max-width: 1.2rem; }" });
    const t = await truncados(page);
    expect(t.some((x) => x.chars < 4)).toBe(true);
  });
});

// C-3 (7c): el nivel sube mientras #estado-sel o #estado-modelo desborden; los umbrales en rem son solo el mínimo.
const desbordes = (page: Page) =>
  page.evaluate(() =>
    ["#estado-sel", "#estado-modelo"].map((id) => {
      const seg = document.querySelector<HTMLElement>(id)!;
      return [seg, ...seg.querySelectorAll<HTMLElement>(".trunc")].some((e) => e.scrollWidth > e.clientWidth);
    }),
  );

for (const dens of ["compacta", "comoda"]) {
  test.describe(`C-3 1280×800 densidad ${dens}`, () => {
    test.use({ viewport: { width: 1280, height: 800 } });
    test(`con FX-L1-S02 el ID se ve completo y el modelo muestra al menos «v1 · 18 el.»`, async ({ page }) => {
      await preparar(page);
      if (dens === "comoda") await page.locator("#densidad").click();
      if (dens === "comoda") await expect(page.locator("html")).toHaveAttribute("data-densidad", "comoda");
      else await expect(page.locator("html")).not.toHaveAttribute("data-densidad", "comoda");
      await page.evaluate(() => (window as any).__jej.seleccionar(["FX-L1-S02"])); // repinta la barra con la densidad vigente
      await page.waitForTimeout(150);
      expect(await visibleTexto(page, "#estado-sel")).toContain("FX-L1-S02");
      expect(await desbordes(page), "ni la selección ni el modelo recortados").toEqual([false, false]);
      expect(await visibleTexto(page, "#estado-modelo")).toMatch(/v1 · 18 el/);
    });
    test("negativo: con el nivel forzado a 0 (sin adaptar al desborde) la selección o el modelo se recortan y el criterio falla", async ({ page }) => {
      await preparar(page);
      if (dens === "comoda") await page.locator("#densidad").click();
      await page.evaluate(() => (window as any).__jej.fijarNivelBarra(0));
      await page.waitForTimeout(100);
      expect(await desbordes(page), "con nivel 0 forzado a 1280 hay recorte").not.toEqual([false, false]);
    });
  });
}

// C-10 (7c): sin separador al inicio de una línea envuelta; con el prefijo oculto «ninguna» pasa a «Sin selección».
const lineas = (page: Page) =>
  page.evaluate(() => {
    const segs = [...document.querySelectorAll<HTMLElement>("#barra-estado > .seg")].filter((e) => e.getClientRects().length > 0);
    let cyPrev = -Infinity;
    return segs.map((s, i) => {
      const r = s.getBoundingClientRect();
      const cy = r.top + r.height / 2;
      const primero = i === 0 || cy - cyPrev > 4;
      cyPrev = cy;
      return { id: s.id, primero, borde: getComputedStyle(s).borderLeftWidth };
    });
  });

test.describe("C-10 640×400 (la barra salta de línea)", () => {
  test.use({ viewport: { width: 640, height: 400 }, deviceScaleFactor: 2 });
  test("el primer segmento de cada línea no tiene border-left y los demás sí", async ({ page }) => {
    await abrir(page);
    const l = await lineas(page);
    expect(l.filter((x) => x.primero).length, "hay más de una línea").toBeGreaterThan(1);
    for (const x of l) {
      if (x.primero) expect(x.borde, `${x.id} abre línea`).toBe("0px");
      else expect(x.borde, `${x.id} dentro de la línea`).toBe("1px");
    }
  });
  test("negativo: sin las marcas (clase retirada) el primer segmento de una línea envuelta conserva el separador", async ({ page }) => {
    await abrir(page);
    // retirar las marcas y medir en una sola evaluación: un repintado de la barra entre ambas pasos las repondría (era intermitente)
    const hay = await page.evaluate(() => {
      document.querySelectorAll(".seg-inicio-linea").forEach((e) => e.classList.remove("seg-inicio-linea"));
      const segs = [...document.querySelectorAll<HTMLElement>("#barra-estado > .seg")].filter((e) => e.getClientRects().length > 0);
      let cyPrev = -Infinity;
      return segs.some((s, i) => {
        const r = s.getBoundingClientRect();
        const cy = r.top + r.height / 2;
        const primero = i === 0 || cy - cyPrev > 4;
        cyPrev = cy;
        return i > 0 && primero && getComputedStyle(s).borderLeftWidth !== "0px";
      });
    });
    expect(hay).toBe(true);
  });
  test("con el prefijo oculto la selección vacía dice «Sin selección»", async ({ page }) => {
    await abrir(page);
    expect(await visibleTexto(page, "#estado-sel")).toBe("Sin selección");
  });
});

test("C-10: con el prefijo visible (1920) la selección vacía sigue diciendo «Selección: ninguna»", async ({ page }) => {
  await page.setViewportSize({ width: 1920, height: 1080 });
  await abrir(page);
  await expect(page.locator("#estado-sel")).toHaveText("Selección: ninguna");
});

// R-7 (7d): máximo 2 líneas a 100 %; si no cabe, se ocultan ENTEROS (display:none) primero el texto del modelo y luego «Snap»; ningún segmento a medias;
// E/N/EL, EPSG, datum, georreferencia y la insignia FIXTURE nunca se ocultan.
const medirBarra = (page: Page) =>
  page.evaluate(() => {
    const barra = document.getElementById("barra-estado")!;
    const rb = barra.getBoundingClientRect();
    const segs = [...barra.querySelectorAll<HTMLElement>(":scope > .seg")].map((s) => {
      const r = s.getBoundingClientRect();
      const visible = s.getClientRects().length > 0;
      return { id: s.id || s.querySelector("[id]")?.id || s.className, visible, top: r.top, bottom: r.bottom, left: r.left, right: r.right, cy: r.top + r.height / 2, dentro: visible && r.top >= rb.top - 0.5 && r.bottom <= rb.bottom + 0.5 && r.left >= rb.left - 0.5 && r.right <= rb.right + 0.5 };
    });
    const vis = segs.filter((s) => s.visible);
    const lineas: number[] = [];
    for (const s of vis) if (!lineas.some((c) => Math.abs(c - s.cy) <= 4)) lineas.push(s.cy);
    const sel = document.getElementById("estado-sel")!;
    const trunc = [sel, ...sel.querySelectorAll<HTMLElement>(".trunc")].map((e) => e.scrollWidth - e.clientWidth);
    return { segs, lineas: lineas.length, selTrunc: Math.max(...trunc), fixture: !!document.querySelector("#estado-modelo .estado-fixture") && (document.querySelector("#estado-modelo .estado-fixture") as HTMLElement).getClientRects().length > 0 };
  });

const OBLIGATORIOS = ["estado-coord", "estado-epsg", "estado-datum", "estado-georef-lugar"];

test.describe("R-7 1280×800 compacta", () => {
  test.use({ viewport: { width: 1280, height: 800 } });
  for (const modo of ["nav", "medir", "boceto"] as const) {
    for (const conSel of [false, true]) {
      test(`${modo}${conSel ? " con selección" : " sin selección"}: <= 2 líneas, todo .seg visible dentro de la barra y #estado-sel sin truncar`, async ({ page }) => {
        await abrir(page);
        if (modo !== "nav") await page.evaluate((m) => (window as any).__jej.ejecutar(m), modo);
        await page.evaluate((s) => (window as any).__jej.seleccionar(s ? ["FX-L1-S02"] : []), conSel);
        const c = await page.locator("#lienzo").boundingBox();
        await page.mouse.move(c!.x + c!.width / 2, c!.y + c!.height / 2); // con el cursor sobre el modelo E/N/EL tienen su ancho máximo
        await page.mouse.move(c!.x + c!.width / 2 + 5, c!.y + c!.height / 2 + 3);
        await page.waitForTimeout(250);
        const m = await medirBarra(page);
        expect(m.lineas, "líneas de la barra").toBeLessThanOrEqual(2);
        for (const s of m.segs.filter((x) => x.visible)) expect(s.dentro, `${s.id} dentro del rect de la barra`).toBe(true);
        expect(m.selTrunc, "#estado-sel sin truncar").toBeLessThanOrEqual(1);
        for (const id of OBLIGATORIOS) expect(m.segs.find((s) => s.id === id)?.visible, `${id} visible`).toBe(true);
        expect(m.fixture, "insignia FIXTURE visible").toBe(true);
      });
    }
  }
});

test.describe("R-7 200 % (640×400)", () => {
  test.use({ viewport: { width: 640, height: 400 }, deviceScaleFactor: 2 });
  test("los segmentos obligatorios y FIXTURE siguen visibles, dentro de la barra y en <= 2 líneas; los ocultos lo están enteros", async ({ page }) => {
    await abrir(page);
    await page.evaluate(() => (window as any).__jej.seleccionar(["FX-L1-S02"]));
    await page.waitForTimeout(200);
    const m = await medirBarra(page);
    for (const id of OBLIGATORIOS) {
      const s = m.segs.find((x) => x.id === id)!;
      expect(s.visible, `${id} visible`).toBe(true);
      expect(s.dentro, `${id} dentro de la barra`).toBe(true);
    }
    expect(m.fixture).toBe(true);
    expect(m.lineas).toBeLessThanOrEqual(2);
    for (const s of m.segs.filter((x) => x.visible)) expect(s.dentro, `${s.id} dentro (ninguno a medias)`).toBe(true);
  });
  test("negativo: con un segmento forzado a 30 rem (no cabe) la medición detecta más de 2 líneas o segmentos fuera de la barra", async ({ page }) => {
    await abrir(page);
    await page.addStyleTag({ content: "#barra-estado #estado-sel { min-width: 30rem !important; flex: none !important; } #barra-estado #estado-modelo { min-width: 20rem !important; flex: none !important; }" });
    await page.evaluate(() => (window as any).__jej.seleccionar(["FX-L1-S02"]));
    await page.waitForTimeout(200);
    const m = await medirBarra(page);
    expect(m.lineas > 2 || m.segs.filter((s) => s.visible).some((s) => !s.dentro)).toBe(true);
  });
});

test.describe("R-7 barra muy estrecha (520×400): se ocultan segmentos enteros, primero el modelo y luego Snap", () => {
  test.use({ viewport: { width: 520, height: 400 } });
  test("el orden es modelo -> Snap, lo oculto no deja rastro (display:none) y los obligatorios y FIXTURE siguen visibles dentro de la barra", async ({ page }) => {
    await abrir(page);
    await page.evaluate(() => (window as any).__jej.seleccionar(["FX-L1-S02"]));
    await page.waitForTimeout(250);
    const r = await page.evaluate(() => {
      const b = document.getElementById("barra-estado")!;
      const rects = (sel: string) => document.querySelector(sel)!.getClientRects().length;
      return { modelo: "ocultaModelo" in b.dataset, snap: "ocultaSnap" in b.dataset, textoModelo: document.querySelector("#estado-modelo .trunc") ? rects("#estado-modelo .trunc") : -1, snapRects: rects("#estado-snap") };
    });
    expect(r.modelo, "a 520 px el texto del modelo se oculta").toBe(true);
    if (r.snap) expect(r.modelo, "Snap solo se oculta después del modelo").toBe(true);
    expect(r.textoModelo === 0 || r.textoModelo === -1, "texto del modelo oculto entero").toBe(true);
    if (r.snap) expect(r.snapRects).toBe(0);
    else expect(r.snapRects).toBeGreaterThan(0);
    const m = await medirBarra(page);
    for (const id of OBLIGATORIOS) expect(m.segs.find((s) => s.id === id)?.visible, `${id} visible`).toBe(true);
    expect(m.fixture, "FIXTURE visible").toBe(true);
    for (const s of m.segs.filter((x) => x.visible)) expect(s.dentro, `${s.id} dentro (ninguno a medias)`).toBe(true);
  });
  test("a 1280 no se oculta nada", async ({ page }) => {
    await page.setViewportSize({ width: 1280, height: 800 });
    await abrir(page);
    await expect(page.locator("#barra-estado")).not.toHaveAttribute("data-oculta-modelo", /.*/);
    await expect(page.locator("#barra-estado")).not.toHaveAttribute("data-oculta-snap", /.*/);
    await expect(page.locator("#estado-snap")).toBeVisible();
  });
});

// T2 (7e): ningún segmento de la barra cortado. Orden de degradación: 1) texto del modelo, 2) Snap, 3) «Navegación · paneles ocultos» -> «Navegación».
test.describe("T2 modo lienzo a 1280×800-200 (640×400, dsf 2)", () => {
  test.use({ viewport: { width: 640, height: 400 }, deviceScaleFactor: 2 });
  test("en modo lienzo se lee «Sin selección» completo, ningún .seg cortado y <= 2 líneas", async ({ page }) => {
    await abrir(page);
    await tecla(page, "h");
    await page.locator("#cinta-salir-lienzo").waitFor({ state: "visible" });
    await page.waitForTimeout(300);
    expect(await visibleTexto(page, "#estado-sel")).toBe("Sin selección");
    expect(await segmentosCortados(page)).toEqual([]);
    expect(await lineasBarraEstado(page)).toBeLessThanOrEqual(2);
    // el tercer paso de la degradación acorta el modo; los dos primeros ya se aplicaron (modelo y Snap)
    const r = await page.evaluate(() => {
      const b = document.getElementById("barra-estado")!;
      return { modelo: "ocultaModelo" in b.dataset, snap: "ocultaSnap" in b.dataset, modo: "ocultaModo" in b.dataset };
    }).then(async (x) => ({ ...x, texto: await visibleTexto(page, "#estado-modo") })); // T2 (7f): el sufijo degradado sigue en el DOM como solo-lectores; el texto visible lo excluye
    if (r.modo) {
      expect(r.modelo && r.snap, "el modo solo se acorta después de ocultar modelo y Snap").toBe(true);
      expect(r.texto).toBe("Navegación");
    } else expect(r.texto).toBe("Navegación · paneles ocultos");
  });
  // T2 (7f): el tercer paso de la degradación deja el sufijo en el árbol de accesibilidad (solo-lectores), no con display:none
  const medirSufijo = (page: Page) =>
    page.evaluate(() => {
      const b = document.getElementById("barra-estado")!;
      const seg = document.getElementById("estado-modo")!;
      const suf = seg.querySelector<HTMLElement>(".modo-paneles")!;
      const r = suf.getBoundingClientRect();
      return { modo: "ocultaModo" in b.dataset, modelo: "ocultaModelo" in b.dataset, snap: "ocultaSnap" in b.dataset, display: getComputedStyle(suf).display, ancho: r.width, alto: r.height, texto: seg.textContent ?? "", segCortado: seg.scrollWidth > seg.clientWidth + 1 };
    });
  const hastaOcultarModo = (page: Page) => angostarHasta(page, () => page.evaluate(() => "ocultaModo" in document.getElementById("barra-estado")!.dataset));
  test("T2 (7f): degradado, el sufijo «paneles ocultos» sigue en el árbol de accesibilidad (display != none, <= 1 px) y a la vista solo «Navegación»", async ({ page }) => {
    await abrir(page);
    await tecla(page, "h");
    await page.locator("#cinta-salir-lienzo").waitFor({ state: "visible" });
    await page.waitForTimeout(300);
    await hastaOcultarModo(page);
    const m = await medirSufijo(page);
    expect(m.modo, "precondición: el tercer paso de la degradación está activo").toBe(true);
    expect(m.modelo, "texto del modelo ya oculto").toBe(true);
    expect(m.snap, "Snap ya oculto").toBe(true);
    expect(m.display).not.toBe("none");
    expect(m.ancho).toBeLessThanOrEqual(1);
    expect(m.alto).toBeLessThanOrEqual(1);
    expect(m.texto).toContain("paneles ocultos");
    expect(await page.locator("#estado-modo").ariaSnapshot()).toContain("paneles ocultos");
    expect(await visibleTexto(page, "#estado-modo")).toBe("Navegación");
    expect(m.segCortado).toBe(false);
  });
  test("T2 (7f) negativo: con el sufijo en display:none sale del árbol de accesibilidad y la prueba lo detecta", async ({ page }) => {
    await abrir(page);
    await tecla(page, "h");
    await page.locator("#cinta-salir-lienzo").waitFor({ state: "visible" });
    await page.waitForTimeout(300);
    await hastaOcultarModo(page);
    await page.addStyleTag({ content: "#barra-estado #estado-modo .modo-paneles { display: none !important; }" });
    expect((await medirSufijo(page)).display).toBe("none");
    expect(await page.locator("#estado-modo").ariaSnapshot()).not.toContain("paneles ocultos");
  });
  test("negativo: con #estado-sel{max-width:40px} la medición de segmentos cortados falla", async ({ page }) => {
    await abrir(page);
    await page.evaluate(() => (window as any).__jej.seleccionar(["FX-L1-S02"]));
    await page.addStyleTag({ content: "#barra-estado #estado-sel { max-width: 40px !important; min-width: 0 !important; flex: none !important; overflow: hidden; }" });
    expect((await segmentosCortados(page)).length).toBeGreaterThan(0);
  });
});
