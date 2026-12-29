// E2E del sistema visual D en gestión (encargo 28, T5 y T6; ficha docs/ux/FICHA_E28_CONSOLIDADA.md).
// Es emulación de Chrome (no lector de pantalla ni alto contraste real); no prueba cumplimiento de WCAG.
import { mkdirSync } from "node:fs";
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import { paradaActual, razon } from "./medidas";

// Este archivo usa addStyleTag e inyecta atributos style (controles negativos), que la CSP bloquearía. La CSP real se exige en `e2e-prod`.
test.use({ bypassCSP: true });

const ORIGEN = "/proyectos/FX-P1/topografia/2/"; // «Nube FX patio norte»: vinculado
const BASE = "http://127.0.0.1:8791";
const CARPETA = "capturas/gestion/e28"; // no se versiona
const ETIQUETAS_AXE = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"];
const LARGOS = ["Nube FX estacionamiento poniente, primera campaña", "Nube FX estacionamiento poniente, segunda campaña"];
mkdirSync(CARPETA, { recursive: true });

async function entrar(page: Page, ruta: string, usuario = "fx-topografo") {
  await page.goto(`/_e2e/login/${usuario}/?next=${encodeURIComponent(ruta)}`);
  await expect(page.locator("main#contenido")).toBeVisible();
  await page.evaluate(() => document.fonts.ready);
}

// --- T5: línea de marco ----------------------------------------------------------------------------------------
/** Distancia del borde inferior del pie al borde inferior de la ventana. */
const separacion = (page: Page) =>
  page.locator(".pie-marco").evaluate((e) => Math.round(window.innerHeight - e.getBoundingClientRect().bottom));

for (const ancho of [360, 1280]) {
  test(`T5 ${ancho}: la línea de marco se ve al inicio y al final del desplazamiento`, async ({ page }) => {
    await page.setViewportSize({ width: ancho, height: 640 });
    await entrar(page, `${ORIGEN}?pestana=control`);
    await expect(page.locator(".pie-marco")).toBeInViewport();
    expect(await separacion(page)).toBe(0);
    await page.evaluate(() => window.scrollTo(0, document.body.scrollHeight));
    await expect(page.locator(".pie-marco")).toBeInViewport();
    expect(await separacion(page)).toBe(0);
    const alto = (await page.locator(".pie-marco").boundingBox())!.height;
    if (ancho === 1280) expect(Math.round(alto)).toBe(29); // 28 px más el borde
    else {
      const estado = (await page.locator(".linea-marco__georref").boundingBox())!.y;
      const marco = (await page.locator(".linea-marco li").first().boundingBox())!.y;
      expect(estado).toBeLessThan(marco); // angosto: el estado primero
    }
    // control negativo: sin posición fija, al inicio no está en pantalla
    await page.addStyleTag({ content: ".pie-marco { position: static !important; }" });
    await page.evaluate(() => window.scrollTo(0, 0));
    await expect(page.locator(".pie-marco")).not.toBeInViewport();
  });
}

/** Página entera con la ventana a su alto: con `fullPage` el pie fijo quedaría a media página. */
async function fotoCompleta(page: Page, ruta: string) {
  const antes = page.viewportSize()!;
  const alto = await page.evaluate(() => document.documentElement.scrollHeight);
  await page.setViewportSize({ width: antes.width, height: Math.max(alto, antes.height) });
  await page.screenshot({ path: ruta });
  await page.setViewportSize(antes);
}

// --- T6: capturas para la revisión visual, con Plex, sin solicitudes externas y axe limpio -----------------------
/** Familias de las fuentes efectivamente cargadas. */
const fuentesCargadas = (page: Page) =>
  page.evaluate(async () => {
    await document.fonts.ready;
    return [...new Set([...document.fonts].filter((f) => f.status === "loaded").map((f) => f.family.replace(/"/g, "")))].sort();
  });

const violaciones = async (page: Page) => (await new AxeBuilder({ page }).withTags(ETIQUETAS_AXE).analyze()).violations.map((v) => v.id);

/** Solicitudes que salen del servidor de pruebas. */
function vigilarExternas(page: Page): string[] {
  const externas: string[] = [];
  page.on("request", (q) => {
    if (!q.url().startsWith(BASE) && !q.url().startsWith("data:")) externas.push(q.url());
  });
  return externas;
}

async function nombresLargos(page: Page) {
  await page.locator(".barra-lateral__nombre").evaluateAll((els, largos) => els.forEach((e, i) => (e.textContent = largos[i] ?? e.textContent)), LARGOS);
}

for (const esquema of ["light", "dark"] as const) {
  for (const [ancho, alto] of [
    [360, 800],
    [1280, 800],
  ]) {
    test(`T6 capturas ${ancho}×${alto} ${esquema}: Resumen, Control, panel, nombres largos y 404 del Mandante`, async ({ page }) => {
      const externas = vigilarExternas(page);
      await page.emulateMedia({ colorScheme: esquema });
      await page.setViewportSize({ width: ancho, height: alto });
      const foto = (nombre: string) => fotoCompleta(page, `${CARPETA}/${ancho}x${alto}-${esquema}-${nombre}.png`);
      for (const pestana of ["resumen", "control"]) {
        await entrar(page, `${ORIGEN}?pestana=${pestana}`);
        expect(await fuentesCargadas(page)).toEqual(expect.arrayContaining(["IBM Plex Mono", "IBM Plex Sans"]));
        expect(await violaciones(page)).toEqual([]);
        await foto(pestana);
      }
      if (ancho === 360) {
        await page.locator("#boton-menu").click();
        expect(await violaciones(page)).toEqual([]);
        await page.screenshot({ path: `${CARPETA}/${ancho}x${alto}-${esquema}-panel.png` });
        await nombresLargos(page);
        await page.screenshot({ path: `${CARPETA}/${ancho}x${alto}-${esquema}-panel-nombres-largos.png` });
      } else {
        await nombresLargos(page);
        await foto("nombres-largos");
      }
      const r = await page.goto(`/_e2e/login/fx-mandante/?next=${encodeURIComponent(ORIGEN)}`);
      expect(r!.status()).toBe(404);
      await expect(page.getByText("Página no encontrada.")).toBeVisible();
      expect(await violaciones(page)).toEqual([]);
      await expect(page.locator(".barra-lateral, .pie-marco, #boton-menu")).toHaveCount(0);
      await foto("404-mandante");
      expect(externas).toEqual([]);
    });
  }
}

test("T6 negativo: con los woff2 bloqueados, la detección de Plex falla", async ({ page }) => {
  await page.route("**/*.woff2", (ruta) => ruta.abort());
  await entrar(page, ORIGEN);
  const cargadas = await fuentesCargadas(page);
  expect(cargadas).not.toContain("IBM Plex Sans");
  expect(cargadas).not.toContain("IBM Plex Mono");
});

for (const ancho of [360, 1280]) {
  test(`T6 ${ancho}: ningún foco queda tapado por la línea de marco en Control`, async ({ page }) => {
    await page.setViewportSize({ width: ancho, height: 640 });
    await entrar(page, `${ORIGEN}?pestana=control`);
    const tapadas: string[] = [];
    let paradas = 0;
    for (let i = 0; i < 40; i++) {
      await page.keyboard.press("Tab");
      const p = await paradaActual(page);
      if (p.etiqueta === "BODY") break;
      paradas++;
      if (p.tapado || !p.visible) tapadas.push(p.etiqueta);
    }
    expect(paradas).toBeGreaterThan(5);
    expect(tapadas).toEqual([]);
  });
}

test("T6 capturas forced-colors 1280: Resumen sin página completa", async ({ page }) => {
  await page.emulateMedia({ forcedColors: "active" });
  await page.setViewportSize({ width: 1280, height: 800 });
  await entrar(page, ORIGEN);
  await page.screenshot({ path: `${CARPETA}/1280x800-forced-colors-resumen.png` });
});

/** Rótulo visible en la captura: lo que muestra no sale de la siembra. */
const rotularSimulada = (page: Page) =>
  page.locator("main#contenido").evaluate((main) => {
    const p = document.createElement("p");
    p.textContent = "CAPTURA SIMULADA: el DOM se alteró en la prueba; la siembra no produce este caso.";
    main.prepend(p);
  });

test("T6 capturas simuladas de Control: «Fuera de la tolerancia» y cifra «sin dato»", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 800 });
  await entrar(page, `${ORIGEN}?pestana=control`);
  await rotularSimulada(page);
  await page.locator(".cifras dd").first().evaluate((dd) => {
    dd.innerHTML =
      '<span class="estado estado--error" data-nivel="error"><svg class="ico" aria-hidden="true" focusable="false"><use href="/static/ui/iconos.svg#octagono-error"></use></svg><span class="palabra">Error</span><span class="texto">Fuera de la tolerancia</span><span class="detalle">1 de 1</span></span>';
  });
  await fotoCompleta(page, `${CARPETA}/1280x800-simulada-fuera-de-tolerancia.png`);
  await page.reload();
  await rotularSimulada(page);
  await page.locator(".cifras dd.num").first().evaluate((dd) => (dd.innerHTML = '<span class="sin-dato">sin dato</span>'));
  await fotoCompleta(page, `${CARPETA}/1280x800-simulada-cifra-sin-dato.png`);
});

// --- correcciones de la revisión de Opus (V1 a V6) y capturas que faltaban -------------------------------------
const PESTANAS = ["resumen", "georreferencia", "control", "derivados"];

/** Geometría de la cabecera angosta: alto, filas compartidas y margen de «Menú». */
const cabecera = (page: Page) =>
  page.evaluate(() => {
    const caja = (s: string) => document.querySelector(s)!.getBoundingClientRect();
    const c = caja("header.cabecera");
    const migas = caja("header.cabecera .migas");
    const usuario = caja("header.cabecera .menu-usuario");
    const menu = caja("#boton-menu");
    return {
      alto: c.height,
      mismaFila: migas.top < usuario.bottom && usuario.top < migas.bottom,
      margenMenu: Math.min(menu.left - c.left, menu.top - c.top),
    };
  });

/** El panel de usuario abierto cabe entero en la ventana. */
const panelDentro = (page: Page) =>
  page.locator(".menu-usuario__panel").evaluate((e) => {
    const r = e.getBoundingClientRect();
    return r.left >= 0 && r.right <= window.innerWidth && r.top >= 0 && r.bottom <= window.innerHeight;
  });

test("V1 360: migas y usuario comparten fila, alto ≤ 72 px, «Menú» a ≥ 4 px y el panel de usuario cabe", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 800 });
  await entrar(page, ORIGEN);
  const c = await cabecera(page);
  expect(c.mismaFila).toBe(true);
  expect(c.alto).toBeLessThanOrEqual(72);
  expect(c.margenMenu).toBeGreaterThanOrEqual(4);
  await page.locator(".menu-usuario > summary").click();
  expect(await panelDentro(page)).toBe(true);
  // control negativo: con las reglas anteriores (separador elástico y usuario sin anclar) deja de cumplirse
  await page.addStyleTag({
    content: ".cabecera { padding-block: 0 !important; } .cabecera .espacio { display: block !important; } .cabecera .menu-usuario { margin-inline-start: 0 !important; }",
  });
  const n = await cabecera(page);
  expect(n.alto <= 72 && n.margenMenu >= 4 && (await panelDentro(page))).toBe(false);
});

test("V1 1280: la cabecera sigue en 44 px", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 800 });
  await entrar(page, ORIGEN);
  expect((await page.locator("header.cabecera").boundingBox())!.height).toBe(44);
});

const pesosDeEncabezado = (page: Page) => page.locator("thead th").evaluateAll((els) => els.map((e) => getComputedStyle(e).fontWeight));

test("V2: todos los encabezados de tabla pesan 600", async ({ page }) => {
  let total = 0;
  for (const pestana of PESTANAS) {
    await entrar(page, `${ORIGEN}?pestana=${pestana}`);
    const pesos = await pesosDeEncabezado(page);
    total += pesos.length;
    expect(pesos.filter((p) => p !== "600")).toEqual([]);
  }
  expect(total).toBeGreaterThan(8);
  // control negativo: la columna ID de vuelta a 400 se detecta
  await entrar(page, `${ORIGEN}?pestana=control`);
  await page.addStyleTag({ content: "thead th.col-id { font-weight: 400 !important; }" });
  expect((await pesosDeEncabezado(page)).filter((p) => p !== "600").length).toBeGreaterThan(0);
});

test("V3 360: el velo del panel modal es --velo", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 800 });
  await entrar(page, ORIGEN);
  await page.locator("#boton-menu").click();
  const velo = () => page.locator("#menu-dialogo").evaluate((d) => getComputedStyle(d, "::backdrop").backgroundColor);
  const esperado = await page.evaluate(() => {
    const s = document.createElement("span");
    s.style.backgroundColor = "var(--velo)";
    document.body.append(s);
    const c = getComputedStyle(s).backgroundColor;
    s.remove();
    return c;
  });
  expect(esperado).toBe("rgba(5, 10, 15, 0.55)");
  expect(await velo()).toBe(esperado);
  // control negativo: sin la regla, el velo por omisión del navegador es otro
  await page.addStyleTag({ content: ".menu-dialogo::backdrop { background: transparent !important; }" });
  expect(await velo()).not.toBe(esperado);
});

for (const esquema of ["light", "dark"] as const) {
  test(`capturas 1024×800 ${esquema}: Resumen y Control`, async ({ page }) => {
    await page.emulateMedia({ colorScheme: esquema });
    await page.setViewportSize({ width: 1024, height: 800 });
    for (const pestana of ["resumen", "control"]) {
      await entrar(page, `${ORIGEN}?pestana=${pestana}`);
      expect(await violacionesEnReposo(page)).toEqual([]);
      await page.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight));
      expect(await violaciones(page)).toEqual([]); // al final, sin descuento alguno
      await page.evaluate(() => window.scrollTo(0, 0));
      await fotoCompleta(page, `${CARPETA}/1024x800-${esquema}-${pestana}.png`);
    }
  });

  for (const ancho of [360, 1280]) {
    test(`captura ${ancho} ${esquema}: menú de usuario abierto`, async ({ page }) => {
      await page.emulateMedia({ colorScheme: esquema });
      await page.setViewportSize({ width: ancho, height: 800 });
      await entrar(page, ORIGEN);
      await page.locator(".menu-usuario > summary").click();
      expect(await panelDentro(page)).toBe(true);
      expect(await violaciones(page)).toEqual([]);
      await page.screenshot({ path: `${CARPETA}/${ancho}x800-${esquema}-menu-usuario.png` });
    });
  }
}

// --- F1: la línea de marco no tapa focos; axe en reposo con un descuento acotado --------------------------------
/** axe en reposo: solo descuenta target-size de un objetivo que en ese momento cruza la línea fija. */
async function violacionesEnReposo(page: Page): Promise<string[]> {
  const { violations } = await new AxeBuilder({ page }).withTags(ETIQUETAS_AXE).analyze();
  const salida: string[] = [];
  for (const v of violations)
    for (const n of v.nodes) {
      const bajoLinea =
        v.id === "target-size" &&
        (await page.locator(String(n.target[0])).evaluate((e) => {
          const pie = document.querySelector(".pie-marco");
          if (!pie || pie.contains(e)) return false;
          const [r, p] = [e.getBoundingClientRect(), pie.getBoundingClientRect()];
          return r.top < p.bottom && r.bottom > p.top;
        }));
      if (!bajoLinea) salida.push(`${v.id}: ${n.target.join(" ")}`);
    }
  return salida;
}

/** Recorre con Tab o Shift+Tab y devuelve los focos cuya caja, con el anillo de 4 px, toca la línea fija. */
async function focosTapados(page: Page, tecla: "Tab" | "Shift+Tab") {
  const tapados: string[] = [];
  let paradas = 0;
  for (let i = 0; i < 60; i++) {
    await page.keyboard.press(tecla);
    const f = await page.evaluate(() => {
      const e = document.activeElement as HTMLElement;
      if (e === document.body) return null;
      const pie = document.querySelector(".pie-marco")!;
      const [r, p] = [e.getBoundingClientRect(), pie.getBoundingClientRect()];
      return { que: (e.textContent || e.tagName).trim().slice(0, 40), tapado: !pie.contains(e) && r.bottom + 4 > p.top };
    });
    if (!f) break;
    paradas++;
    if (f.tapado) tapados.push(f.que);
  }
  return { paradas, tapados };
}

for (const [ancho, alto] of [[360, 640], [700, 640], [1024, 800], [1280, 640]])
  for (const pestana of ["resumen", "control"])
    test(`F1 ${ancho}×${alto} ${pestana}: la línea de marco no toca ningún foco, en ambos sentidos`, async ({ page }) => {
      await page.setViewportSize({ width: ancho, height: alto });
      await entrar(page, `${ORIGEN}?pestana=${pestana}`);
      for (const tecla of ["Tab", "Shift+Tab"] as const) {
        const r = await focosTapados(page, tecla);
        expect(r.paradas).toBeGreaterThan(5);
        expect(r.tapados).toEqual([]);
      }
    });

test("F1 negativo: sin margen de desplazamiento, la línea tapa un foco", async ({ page }) => {
  await page.setViewportSize({ width: 1024, height: 800 });
  await entrar(page, ORIGEN);
  await page.addStyleTag({ content: ":root { scroll-padding-block-end: 0 !important; }" });
  expect((await focosTapados(page, "Tab")).tapados.length).toBeGreaterThan(0);
});

test("F1 negativo: un objetivo chico fuera de la línea fija no se descuenta", async ({ page }) => {
  await page.setViewportSize({ width: 1024, height: 800 });
  await entrar(page, ORIGEN);
  await page.locator("main#contenido").evaluate((m) => {
    const b = '<button type="button" style="all:unset;display:inline-block;width:10px;height:10px">x</button>';
    m.insertAdjacentHTML("afterbegin", `<div style="font-size:0">${b}${b}</div>`);
  });
  expect((await violacionesEnReposo(page)).some((v) => v.startsWith("target-size"))).toBe(true);
});

// --- Variante A «chasis tinta» (ADR 0046, enmienda 2026-12-23): foco, hover, colores forzados y roles ---------
/** Peor razón de los textos del elemento contra su fondo efectivo, y razón del anillo contra el fondo que lo rodea. */
const medir = (page: Page, selector: string) =>
  page.locator(selector).first().evaluate((el) => {
    const num = (s: string) => (s.match(/-?[\d.]+/g) ?? []).map(Number);
    const fondo = (x: Element | null): string => {
      if (!x) return "rgb(255, 255, 255)";
      const c = getComputedStyle(x).backgroundColor;
      return (num(c)[3] ?? 1) >= 1 ? c : fondo(x.parentElement);
    };
    const textos = [el, ...el.querySelectorAll("*")].filter((e) => [...e.childNodes].some((n) => n.nodeType === 3 && n.textContent!.trim()));
    const s = getComputedStyle(el);
    return {
      pares: textos.map((e) => [getComputedStyle(e).color, fondo(e)] as [string, string]),
      anillo: [s.outlineColor, fondo(parseFloat(s.outlineOffset) < 0 ? el : el.parentElement)] as [string, string],
      anilloPx: s.outlineStyle === "none" ? 0 : parseFloat(s.outlineWidth),
      fondo: fondo(el),
    };
  });

async function tabularHasta(page: Page, selector: string) {
  for (let i = 0; i < 60; i++) {
    await page.keyboard.press("Tab");
    if (await page.evaluate((s) => document.activeElement === document.querySelector(s), selector)) return;
  }
  throw new Error(`el foco no llegó a ${selector}`);
}

const OBJETIVOS = [
  ["elemento activo de la barra", '.barra-lateral [aria-current="page"]'],
  ["otro enlace de la barra", ".barra-lateral__filas a:not([aria-current])"],
  ["enlace de la línea de marco", ".linea-marco a"],
] as const;

for (const esquema of ["light", "dark"] as const) {
  for (const [nombre, selector] of OBJETIVOS) {
    test(`A ${esquema}: hover y foco legibles en ${nombre}`, async ({ page }) => {
      await page.emulateMedia({ colorScheme: esquema });
      await entrar(page, ORIGEN);
      const reposo = await medir(page, selector);
      await page.locator(selector).first().hover();
      await expect.poll(async () => (await medir(page, selector)).pares.length).toBeGreaterThan(0);
      const encima = await medir(page, selector);
      for (const [c, f] of [...reposo.pares, ...encima.pares]) expect(razon(c, f)).toBeGreaterThanOrEqual(4.5);
      await page.mouse.move(0, 0);
      await tabularHasta(page, selector);
      const foco = await medir(page, selector);
      expect(foco.anilloPx).toBeGreaterThanOrEqual(2);
      expect(razon(...foco.anillo)).toBeGreaterThanOrEqual(3);
      console.log(`A ${esquema} ${nombre}: texto en reposo ${Math.min(...reposo.pares.map((p) => razon(...p))).toFixed(2)}, con hover ${Math.min(...encima.pares.map((p) => razon(...p))).toFixed(2)}, anillo ${razon(...foco.anillo).toFixed(2)}`);
    });
  }

  test(`A ${esquema}: barra, franja de título y cabecera de tabla no comparten color`, async ({ page }) => {
    await page.emulateMedia({ colorScheme: esquema });
    await entrar(page, ORIGEN);
    const fondos = [];
    for (const s of [".barra-lateral", ".seccion > header", ".tabla-region thead th"]) fondos.push((await medir(page, s)).fondo);
    expect(new Set(fondos).size).toBe(3);
  });
}

test("A negativo: sin color propio en la línea de marco, axe detecta el contraste en claro", async ({ page }) => {
  await page.emulateMedia({ colorScheme: "light" });
  await entrar(page, ORIGEN);
  await page.addStyleTag({ content: ".pie-marco { color: inherit !important; }" });
  expect(await violaciones(page)).toContain("color-contrast");
});

test("A forced-colors: el activo de la barra lleva borde, los enlaces conservan anillo y el texto se lee", async ({ page }) => {
  await page.emulateMedia({ forcedColors: "active" });
  await entrar(page, ORIGEN);
  const borde = (s: string) => page.locator(s).first().evaluate((e) => `${getComputedStyle(e).borderTopStyle} ${getComputedStyle(e).borderTopWidth}`);
  expect(await borde('.barra-lateral [aria-current="page"]')).toBe("solid 1px");
  expect(await borde(".barra-lateral__filas a:not([aria-current])")).toMatch(/^none/);
  for (const [, selector] of OBJETIVOS) {
    for (const [c, f] of (await medir(page, selector)).pares) expect(razon(c, f), selector).toBeGreaterThanOrEqual(4.5);
    await tabularHasta(page, selector);
    expect((await medir(page, selector)).anilloPx, selector).toBeGreaterThanOrEqual(2);
    await page.locator("body").evaluate(() => (document.activeElement as HTMLElement).blur());
    await page.reload();
  }
  await page.screenshot({ path: `${CARPETA}/1280x800-forced-colors-resumen.png` });
});

for (const esquema of ["light", "dark"] as const)
  test(`A ${esquema}: el anillo del activo contrasta ≥ 3:1 por dentro y por fuera`, async ({ page }) => {
    const sel = '.barra-lateral [aria-current="page"]';
    await page.emulateMedia({ colorScheme: esquema });
    await entrar(page, ORIGEN);
    await tabularHasta(page, sel);
    const lados = () => page.locator(sel).first().evaluate((e) => ({
      anillo: getComputedStyle(e).outlineColor,
      dentro: getComputedStyle(e).backgroundColor,
      fuera: getComputedStyle(e.closest(".barra-lateral")!).backgroundColor,
    }));
    const l = await lados();
    expect(razon(l.anillo, l.dentro)).toBeGreaterThanOrEqual(3);
    expect(razon(l.anillo, l.fuera)).toBeGreaterThanOrEqual(3);
    if (esquema === "dark") return;
    await page.addStyleTag({ content: `${sel} { --focus: var(--primary) !important; }` });
    const n = await lados();
    expect(razon(n.anillo, n.fuera)).toBeLessThan(3);
  });

test("A forced-colors: los íconos de la barra y la línea de marco contrastan con el lienzo del sistema", async ({ page }) => {
  await page.emulateMedia({ forcedColors: "active", colorScheme: "light" });
  await entrar(page, ORIGEN);
  const peores = () =>
    page.evaluate(() => {
      const s = document.createElement("span");
      s.style.backgroundColor = "Canvas";
      document.body.append(s);
      const lienzo = getComputedStyle(s).backgroundColor;
      s.remove();
      return [".barra-lateral__estado .ico", ".linea-marco__georref .ico"].map((q) => [getComputedStyle(document.querySelector(q)!).color, lienzo] as [string, string]);
    });
  for (const [c, f] of await peores()) expect(razon(c, f)).toBeGreaterThanOrEqual(3);
  // control negativo: con el ámbar del chasis, los triángulos casi no se ven
  await page.addStyleTag({ content: ".barra-lateral .ico, .linea-marco .ico { color: var(--aviso-fg) !important; }" });
  for (const [c, f] of await peores()) expect(razon(c, f)).toBeLessThan(3);
});

test("A: la lista de Georreferencia queda unida a su franja, como un panel", async ({ page }) => {
  await entrar(page, `${ORIGEN}?pestana=georreferencia`);
  const lista = page.locator(".seccion > header + .lista-datos").first();
  const medida = () =>
    lista.evaluate((e) => {
      const s = document.createElement("span");
      s.style.backgroundColor = "var(--surface)";
      document.body.append(s);
      const panel = getComputedStyle(s).backgroundColor;
      s.remove();
      return { fondo: getComputedStyle(e).backgroundColor === panel, relleno: getComputedStyle(e).paddingTop };
    });
  expect(await medida()).toEqual({ fondo: true, relleno: "8px" });
  await page.addStyleTag({ content: ".seccion > header + .lista-datos { padding: 0 !important; }" });
  expect((await medida()).relleno).not.toBe("8px");
});

for (const esquema of ["light", "dark"] as const)
  test(`A capturas ${esquema}: Georreferencia y, en claro, el activo con foco`, async ({ page }) => {
    await page.emulateMedia({ colorScheme: esquema });
    await entrar(page, `${ORIGEN}?pestana=georreferencia`);
    await fotoCompleta(page, `${CARPETA}/1280x800-${esquema}-georreferencia.png`);
    if (esquema === "dark") return;
    await entrar(page, ORIGEN);
    await tabularHasta(page, '.barra-lateral [aria-current="page"]');
    await page.screenshot({ path: `${CARPETA}/1280x800-light-activo-con-foco.png` });
  });

// --- E41b T1 (V-01): el texto de un estado comparte línea base con el texto de su fila --------------------------
/** Diferencia máxima (px) entre la línea base de cada estado en línea y la de una celda de texto de su misma fila. */
const desajusteDeLineaBase = (page: Page, filas: string, vecina: string) =>
  page.evaluate(
    ([selFilas, selVecina]) => {
      const base = (el: Element) => {
        const marca = document.createElement("span");
        marca.style.cssText = "display:inline-block;width:0;height:0;vertical-align:baseline";
        el.prepend(marca);
        const y = marca.getBoundingClientRect().top;
        marca.remove();
        return y;
      };
      const difs: number[] = [];
      for (const fila of document.querySelectorAll(selFilas)) {
        const texto = fila.querySelector("td:not(.col-titulo) > .estado--linea > .texto");
        const vecino = fila.querySelector(selVecina);
        if (texto && vecino) difs.push(Math.abs(base(texto) - base(vecino)));
      }
      return { n: difs.length, max: Math.max(0, ...difs) };
    },
    [filas, vecina] as const,
  );

const LINEA_BASE: [string, string, string, string, string][] = [
  ["incidencias", "fx-coordinador", "/proyectos/FX-P1/seguimiento/incidencias/", ".seg-tabla tbody tr", "td.col-prio"],
  ["detalle", "fx-coordinador", "/proyectos/FX-P1/seguimiento/incidencias/1/", ".seg-tabla tbody tr", "td.col-id a"],
  ["inicio", "fx-coordinador", "/inicio/", "table tbody tr", "td.mono:last-child"],
];

for (const [nombre, usuario, ruta, filas, vecina] of LINEA_BASE) {
  for (const esquema of ["light", "dark"] as const) {
    test(`E41b T1 ${nombre} ${esquema}: la línea base del estado difiere 1 px o menos`, async ({ page }) => {
      await page.emulateMedia({ colorScheme: esquema });
      await page.setViewportSize({ width: 1440, height: 900 });
      await entrar(page, ruta, usuario);
      const d = await desajusteDeLineaBase(page, filas, vecina);
      expect(d.n, "no se midió ningún estado").toBeGreaterThan(0);
      expect(d.max).toBeLessThanOrEqual(1);
      // control negativo: con el texto centrado junto al ícono, como antes, la medida lo detecta
      await page.addStyleTag({ content: ".estado--linea > .texto { align-self: center !important; }" });
      expect((await desajusteDeLineaBase(page, filas, vecina)).max).toBeGreaterThan(1);
    });
  }
}
