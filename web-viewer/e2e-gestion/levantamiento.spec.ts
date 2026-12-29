// E2E de la pantalla piloto «detalle del levantamiento» (ADR 0035, ficha G-V1 T7). Mide: desborde horizontal, axe (serious y critical),
// contraste por nodo de texto (≥ 4,5) y de objetos no textuales (≥ 3), recorrido con Tab, forced-colors y reduced-motion; cada criterio con control negativo.
// No prueba lector de pantalla ni cumplimiento global de WCAG: solo lo medido aquí. Inicio de sesión: ruta de prueba de config.settings.e2e (usuarios fx-*).
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import { auditar } from "../e2e/legibilidad";
import { desborde, paradaActual, paresNoTexto, razon } from "./medidas";

// Este archivo usa addStyleTag y atributos style (controles negativos), que la CSP bloquearía. La CSP real se exige en `e2e-prod`.
test.use({ bypassCSP: true });

const RAIZ = "/proyectos/FX-P1/topografia";
const ORIGEN = `${RAIZ}/2/`; // «Nube FX patio norte»: vinculado, 4 puntos, derivados en 4 estados
const DESTINO = `${RAIZ}/1/`; // «Ortomosaico FX acceso»: EPSG declarado, sin puntos
const PESTANAS = ["resumen", "georreferencia", "control", "derivados"] as const;
const PESOS_GESTION = ["400", "500", "600"]; // ADR 0046
const ETIQUETAS_AXE = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"];
const CARPETA = "capturas/gestion";

async function entrar(page: Page, ruta: string, usuario = "fx-topografo") {
  await page.goto(`/_e2e/login/${usuario}/?next=${encodeURIComponent(ruta)}`);
  await expect(page.locator("main#contenido")).toBeVisible();
}

const MATRIZ = [
  { ancho: 360, alto: 800 },
  { ancho: 1280, alto: 800 },
];

for (const { ancho, alto } of MATRIZ) {
  for (const esquema of ["light", "dark"] as const) {
    for (const pestana of PESTANAS) {
      test(`${ancho}×${alto} ${esquema} · ${pestana}: sin desborde, axe, contraste de texto y de no texto`, async ({ page }) => {
        await page.setViewportSize({ width: ancho, height: alto });
        await page.emulateMedia({ colorScheme: esquema });
        await entrar(page, `${ORIGEN}?pestana=${pestana}`);
        await expect(page.locator("html")).toHaveAttribute("lang", "es-CL");

        const d = await desborde(page);
        expect(d.scrollWidth, "desborde horizontal de la página").toBeLessThanOrEqual(d.innerWidth);

        const r = await new AxeBuilder({ page }).withTags(ETIQUETAS_AXE).analyze();
        expect(r.passes.length, "axe no evaluó nada").toBeGreaterThan(10);
        const graves = r.violations.filter((v) => v.impact === "serious" || v.impact === "critical");
        expect(graves.map((v) => `${v.id} (${v.impact}): ${v.nodes.map((n) => n.target.join(" ")).join(" | ")}`)).toEqual([]);
        // E41 T8: `landmark-unique` es moderada, así que no entra en «graves» y se exige aparte
        const repetidas = r.violations.filter((v) => v.id === "landmark-unique");
        expect(repetidas.map((v) => v.nodes.map((n) => n.target.join(" ")).join(" | ")), "regiones con nombre repetido").toEqual([]);

        const a = await auditar(page, { pesos: PESOS_GESTION });
        expect(a.nodos).toBeGreaterThan(15);
        expect(a.contraste, "contraste de texto ≥ 4,5").toEqual([]);
        expect(a.tamano, "tamaño ≥ 12 px").toEqual([]);
        expect(a.peso, "pesos 400, 500 y 600").toEqual([]);

        const pares = await paresNoTexto(page);
        expect(pares.length).toBeGreaterThan(3);
        const bajos = pares.map((p) => ({ ...p, r: razon(p.fg, p.bg) })).filter((p) => p.r < 3);
        expect(bajos.map((p) => `${p.que} ${p.r.toFixed(2)}`), "no texto ≥ 3:1").toEqual([]);

        await page.screenshot({ path: `${CARPETA}/${ancho}x${alto}-${esquema}-${pestana}.png`, fullPage: true });
      });
    }
  }
}

test("1280×800 al 200 % (640×400 CSS): sin desborde horizontal de la página", async ({ browser }) => {
  const ctx = await browser.newContext({ viewport: { width: 640, height: 400 }, deviceScaleFactor: 2, baseURL: "http://127.0.0.1:8791" });
  const page = await ctx.newPage();
  for (const pestana of PESTANAS) {
    await entrar(page, `${ORIGEN}?pestana=${pestana}`);
    const d = await desborde(page);
    expect(d.scrollWidth, pestana).toBeLessThanOrEqual(d.innerWidth);
  }
  await entrar(page, `${ORIGEN}?pestana=control`);
  await page.screenshot({ path: `${CARPETA}/1280x800-200pct-control.png`, fullPage: true });
  await ctx.close();
});

// --- controles negativos de las medidas ---------------------------------------------------------------------
test("negativos: un nodo de 2000 px, un texto gris, un par de 2,85:1 y un control con borde pálido se detectan", async ({ page }) => {
  await entrar(page, `${ORIGEN}?pestana=resumen`);
  await page.evaluate(() => {
    const ancho = document.createElement("div");
    ancho.id = "ancho-neg";
    ancho.style.cssText = "width:2000px;height:4px;background:#000";
    const c = document.createElement("div");
    c.style.cssText = "background:#fff;padding:8px";
    c.innerHTML = '<span id="gris-neg" style="color:#bbb">texto pálido</span> <button id="borde-neg" style="border:1px solid #999;background:#fff">Control pálido</button>';
    document.body.append(ancho, c);
  });
  const d = await desborde(page);
  expect(d.scrollWidth).toBeGreaterThan(d.innerWidth);
  expect((await auditar(page)).contraste.join()).toContain("span#gris-neg");
  const pares = await paresNoTexto(page);
  const neg = pares.find((p) => p.que.includes("button#borde-neg"))!;
  expect(razon(neg.fg, neg.bg)).toBeLessThan(3);
  expect(razon(neg.fg, neg.bg)).toBeCloseTo(2.85, 1);
});

// --- cabecera D (encargo 28) --------------------------------------------------------------------------------
test("1280×800: la cabecera mide 44 px, lleva las migas y su foco contrasta ≥ 3:1 con --on-header", async ({ page }) => {
  await entrar(page, ORIGEN);
  expect((await page.locator("header.cabecera").boundingBox())!.height).toBe(44);
  await expect(page.locator("header.cabecera .migas")).toBeVisible();
  // E41c C3: las migas enlazan Inicio y el proyecto antes del menú de usuario
  for (const esperado of ["Ir al contenido", "Inicio", "FX-P1"]) {
    await page.keyboard.press("Tab");
    expect((await paradaActual(page)).etiqueta).toBe(esperado);
  }
  await page.keyboard.press("Tab");
  const p = await paradaActual(page);
  expect(p.etiqueta).toContain("Usuario:");
  expect(razon(p.outlineColor, p.fondo)).toBeGreaterThanOrEqual(3);
  const onHeader = await page.locator(".cabecera .marca").evaluate((e) => getComputedStyle(e).color);
  expect(p.outlineColor).toBe(onHeader);
});

test("negativo: un peso 700 inyectado se detecta también con los pesos de gestión", async ({ page }) => {
  await entrar(page, ORIGEN);
  expect((await auditar(page, { pesos: PESOS_GESTION })).peso).toEqual([]);
  await page.addStyleTag({ content: ".cabecera .marca { font-weight: 700 !important; }" });
  expect((await auditar(page, { pesos: PESOS_GESTION })).peso.join()).toContain("peso 700");
});

// --- recorrido con Tab -----------------------------------------------------------------------------------
for (const { ancho, alto } of MATRIZ) {
  test(`${ancho}×${alto}: recorrido con Tab: saltar al contenido, visor, filtros, copiar y regiones; foco ≥ 2 px, visible y sin tapar`, async ({ page }) => {
    await page.setViewportSize({ width: ancho, height: alto });
    await entrar(page, `${ORIGEN}?pestana=derivados`);
    const paradas: string[] = [];
    for (let i = 0; i < 40; i++) {
      await page.keyboard.press("Tab");
      const p = await paradaActual(page);
      if (p.etiqueta === "BODY") break;
      paradas.push(p.etiqueta);
      expect(p.outlineEstilo, `${p.etiqueta}: estilo del anillo`).not.toBe("none");
      expect(p.outlinePx, `${p.etiqueta}: ancho del anillo`).toBeGreaterThanOrEqual(2);
      expect(razon(p.outlineColor, p.fondo), `${p.etiqueta}: contraste del anillo`).toBeGreaterThanOrEqual(3);
      expect(p.visible, `${p.etiqueta}: visible`).toBe(true);
      expect(p.tapado, `${p.etiqueta}: tapado`).toBe(false);
    }
    expect(paradas[0]).toBe("Ir al contenido");
    if (ancho < 960) expect(paradas[1]).toBe("Menú"); // bajo 60rem la cabecera abre la barra (encargo 28, S3)
    // E41c C3: tras «Menú» (bajo 960 px) van «Inicio» (sobre 640 px), el código y «Usuario»
    const antes = ["Ir al contenido", ...(ancho < 960 ? ["Menú"] : []), ...(ancho > 640 ? ["Inicio"] : []), "FX-P1"];
    expect(paradas.slice(0, antes.length)).toEqual(antes);
    expect(paradas[antes.length]).toContain("Usuario: fx-topografo");
    for (const esperado of ["Abrir en el visor", "Copiar SHA-256", "Resumen", "Derivados", "Todos", "Filtrar"]) {
      expect(paradas.some((x) => x.startsWith(esperado)), `falta la parada «${esperado}» en ${paradas.join(" | ")}`).toBe(true);
    }
    expect(paradas.some((x) => x === "Tabla de derivados"), "región de la tabla alcanzable").toBe(true);
  });
}

test("Enter en «Ir al contenido» mueve el foco al contenido; el botón del visor está deshabilitado con el motivo a la vista", async ({ page }) => {
  await entrar(page, ORIGEN);
  await page.keyboard.press("Tab");
  await page.keyboard.press("Enter");
  expect(await page.evaluate(() => document.activeElement?.id)).toBe("contenido");
  const visor = page.getByRole("button", { name: "Abrir en el visor" });
  await expect(visor).toHaveAttribute("aria-disabled", "true");
  await expect(page.locator("#motivo-visor")).toBeVisible();
  await expect(page.locator("#motivo-visor")).toHaveText("Sin derivados para el visor: procese el MDT.");
});

test("360×800: la región de la tabla de control se desplaza con el teclado y la primera columna queda fija", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 800 });
  await entrar(page, `${ORIGEN}?pestana=control`);
  const region = page.getByRole("region", { name: "Puntos de control del vínculo" });
  await region.focus();
  const antes = await region.evaluate((e) => ({ sw: e.scrollWidth, cw: e.clientWidth, sl: e.scrollLeft }));
  expect(antes.sw).toBeGreaterThan(antes.cw);
  for (let i = 0; i < 6; i++) await page.keyboard.press("ArrowRight");
  await expect.poll(() => region.evaluate((e) => e.scrollLeft), { message: "el desplazamiento suave termina" }).toBeGreaterThan(antes.sl);
  const id = page.locator("th.col-id", { hasText: "FX-P1" });
  const x0 = (await id.boundingBox())!.x;
  expect(x0).toBeLessThan(120); // sigue a la izquierda aunque se haya desplazado
  const d = await desborde(page);
  expect(d.scrollWidth).toBeLessThanOrEqual(d.innerWidth);
});

// --- colores forzados y movimiento reducido -----------------------------------------------------------------
test("forced-colors: la palabra de estado es visible y .no-verificado tiene borde doble", async ({ page }) => {
  await page.emulateMedia({ forcedColors: "active" });
  await entrar(page, `${ORIGEN}?pestana=resumen`);
  const r = await page.evaluate(() => {
    const palabras = [...document.querySelectorAll(".estado .palabra")].map((e) => ({
      texto: e.textContent!.trim(),
      visible: e.getClientRects().length > 0 && getComputedStyle(e).visibility === "visible",
    }));
    const franjas = [...document.querySelectorAll(".cajetin > .no-verificado")].map((e) => {
      const s = getComputedStyle(e);
      return { estilo: s.borderLeftStyle, ancho: parseFloat(s.borderLeftWidth) };
    });
    const estados = [...document.querySelectorAll(".estado")].map((e) => getComputedStyle(e).borderTopStyle);
    return { palabras, franjas, estados, forzado: matchMedia("(forced-colors: active)").matches };
  });
  expect(r.forzado).toBe(true);
  expect(r.palabras.length).toBeGreaterThan(3);
  expect(r.palabras.every((p) => p.visible && p.texto !== "")).toBe(true);
  expect(r.franjas.length).toBeGreaterThanOrEqual(2);
  expect(r.franjas.every((f) => f.estilo === "double" && f.ancho >= 6)).toBe(true);
  expect(r.estados.every((e) => e === "solid")).toBe(true);
  await page.screenshot({ path: `${CARPETA}/1280x800-forced-colors-resumen.png`, fullPage: true });
});

test("reduced-motion: 0 animaciones activas y transition-duration de 0 s", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await entrar(page, `${ORIGEN}?pestana=derivados`);
  await page.waitForTimeout(300);
  const r = await page.evaluate(() => ({
    animaciones: document.getAnimations().length,
    duraciones: [...document.querySelectorAll("button, a, select")].map((e) => getComputedStyle(e).transitionDuration),
  }));
  expect(r.animaciones).toBe(0);
  expect(r.duraciones.length).toBeGreaterThan(3);
  expect(r.duraciones.every((d) => d.split(",").every((x) => parseFloat(x) === 0))).toBe(true);
});

test("sin reduced-motion los botones sí tienen una transición de hover (control negativo de la medida)", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "no-preference" });
  await entrar(page, `${ORIGEN}?pestana=derivados`);
  const d = await page.evaluate(() => getComputedStyle(document.querySelector("main button, main .boton")!).transitionDuration);
  expect(parseFloat(d)).toBeGreaterThan(0);
});

// --- tema, acceso y copia --------------------------------------------------------------------------------
test("el tema usa la clave jej.tema del visor y el botón alterna automático, claro y oscuro", async ({ page }) => {
  await page.emulateMedia({ colorScheme: "light" });
  await entrar(page, ORIGEN);
  const boton = page.locator("#boton-tema");
  await expect(boton).toBeHidden(); // dentro del menú de usuario cerrado
  await page.locator(".menu-usuario > summary").click();
  await expect(boton).toHaveText("Tema: automático");
  await boton.click();
  await expect(boton).toHaveText("Tema: claro");
  await boton.click();
  await expect(boton).toHaveText("Tema: oscuro");
  await expect(page.locator("html")).toHaveAttribute("data-tema", "oscuro");
  expect(await page.evaluate(() => localStorage.getItem("jej.tema"))).toBe("oscuro");
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("data-tema", "oscuro");
});

test("copiar entrega el SHA completo y los puntos exactos; la lectura de coordenadas no lleva separador de miles (D-NUM)", async ({ page, context }) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await entrar(page, `${ORIGEN}?pestana=control`);
  await page.locator("button[data-copia-nombre='SHA-256']").click();
  const sha = await page.evaluate(() => navigator.clipboard.readText());
  expect(sha).toMatch(/^[0-9a-f]{64}$/);
  await expect(page.locator("#estado-copia")).toHaveText("Copiado: SHA-256");
  await page.getByRole("button", { name: /Copiar puntos de control/ }).click();
  const tsv = await page.evaluate(() => navigator.clipboard.readText());
  expect(tsv).toContain("1099.128494934"); // exacto, punto decimal, sin miles
  const celdas = await page.locator("table td.num").allTextContents();
  expect(celdas.some((c) => c === "1099,128")).toBe(true);
  expect(celdas.some((c) => /\d\.\d{3},/.test(c))).toBe(false); // ninguna cifra agrupa miles
});

test("Mandante: 404 sin datos del levantamiento; sin sesión: 302 a ingresar", async ({ page, browser }) => {
  const r = await page.goto(`/_e2e/login/fx-mandante/?next=${encodeURIComponent(ORIGEN)}`);
  expect(r!.status()).toBe(404);
  await expect(page.locator("body")).toContainText("Página no encontrada.");
  await expect(page.locator("body")).not.toContainText("Nube FX patio norte");
  const ctx = await browser.newContext();
  const sin = await ctx.request.get(`http://127.0.0.1:8791${ORIGEN}`, { maxRedirects: 0 });
  expect(sin.status()).toBe(302);
  expect(sin.headers()["location"]).toBe(`/ingresar/?next=${ORIGEN}`);
  await ctx.close();
});

test("el destino sin puntos muestra el estado vacío y no hay solicitudes a dominios externos", async ({ page }) => {
  const externas: string[] = [];
  page.on("request", (q) => {
    if (!q.url().startsWith("http://127.0.0.1:8791")) externas.push(q.url());
  });
  await entrar(page, `${DESTINO}?pestana=control`);
  await expect(page.getByText("Sin puntos de control").first()).toBeVisible();
  await entrar(page, `${ORIGEN}?pestana=resumen`);
  expect(externas).toEqual([]);
});

// --- E41c C2 (V-04): hasta 40rem cada tabla de Topografía avisa que se desplaza; en pantallas mayores no --------
const AVISO_TABLA = "Si la tabla no cabe, deslícela hacia el lado.";

for (const pestana of PESTANAS) {
  test(`E41c C2 ${pestana}: el aviso de la tabla se ve a 360 y no a 768`, async ({ page }) => {
    await page.setViewportSize({ width: 360, height: 800 });
    await entrar(page, `${ORIGEN}?pestana=${pestana}`);
    await expect(page.getByText(AVISO_TABLA)).toHaveCount(await page.locator(".tabla-region").count());
    await expect(page.getByText(AVISO_TABLA).first()).toBeVisible();
    await page.setViewportSize({ width: 768, height: 900 });
    await expect(page.getByText(AVISO_TABLA).first()).toBeHidden();
  });
}

// --- E41b T7 (V-19): migas con enlaces; en angosto «Inicio» se oculta y la cabecera no crece --------------------
for (const [ancho, conInicio] of [
  [360, false],
  [768, true],
  [1280, true],
] as const) {
  test(`E41b T7 ${ancho}: migas del levantamiento`, async ({ page }) => {
    await page.setViewportSize({ width: ancho, height: 800 });
    await entrar(page, `${ORIGEN}?pestana=georreferencia`);
    const migas = page.getByRole("navigation", { name: "Migas de pan" });
    await expect(migas.getByRole("link", { name: "FX-P1" })).toBeVisible();
    if (conInicio) await expect(migas.getByRole("link", { name: "Inicio" })).toBeVisible();
    else {
      await expect(migas.getByText("Inicio")).toBeHidden();
      expect(await migas.locator("li").nth(1).evaluate((li) => getComputedStyle(li, "::before").content)).toBe("none");
      expect((await page.locator("header.cabecera").boundingBox())!.height).toBeLessThanOrEqual(72);
    }
  });
}

// --- E41c R2: en ancho normal la tabla queda pegada al encabezado de su sección ----------------------------------
// «Puntos de comprobación» no tiene fixture sembrada (marco sin vínculo con puntos): se arma en la página la misma
// estructura de `_control.html` (header, aviso y región) y se mide igual que las otras dos.
function medirBajoCabecera(tabla: HTMLElement) {
  const s = getComputedStyle(tabla);
  const cabecera = tabla.parentElement!.querySelector(":scope > header")!;
  return { hueco: tabla.getBoundingClientRect().top - cabecera.getBoundingClientRect().bottom, margen: s.marginTop, borde: s.borderTopWidth };
}

for (const ancho of [768, 1280, 1440] as const) {
  test(`E41c R2 ${ancho}: las tres tablas quedan sin margen ni borde bajo su encabezado`, async ({ page }) => {
    await page.setViewportSize({ width: ancho, height: 900 });
    const medidas: Record<string, ReturnType<typeof medirBajoCabecera>> = {};
    await entrar(page, `${ORIGEN}?pestana=resumen`);
    medidas.resumen = await page.getByRole("region", { name: "Etapas del levantamiento" }).evaluate(medirBajoCabecera);
    await entrar(page, `${ORIGEN}?pestana=georreferencia`);
    medidas.historial = await page.getByRole("region", { name: "Tabla de versiones del marco" }).evaluate(medirBajoCabecera);
    await entrar(page, `${ORIGEN}?pestana=control`);
    await page.evaluate((aviso) => {
      document.querySelector("main")!.insertAdjacentHTML(
        "beforeend",
        `<section class="seccion"><header><h2>Puntos de control</h2></header><p class="aviso-tabla">${aviso}</p><div class="tabla-region" role="region" tabindex="0" aria-label="Puntos de comprobación"><table><thead><tr><th scope="col" class="col-id">ID</th></tr></thead><tbody><tr><th scope="row">FIXTURE</th></tr></tbody></table></div></section>`,
      );
    }, AVISO_TABLA);
    medidas.comprobacion = await page.getByRole("region", { name: "Puntos de comprobación" }).evaluate(medirBajoCabecera);
    for (const [nombre, m] of Object.entries(medidas)) {
      expect(Math.abs(m.hueco), `${nombre}: hueco ${m.hueco} px`).toBeLessThanOrEqual(0.5);
      expect([m.margen, m.borde], nombre).toEqual(["0px", "0px"]);
    }
  });
}
