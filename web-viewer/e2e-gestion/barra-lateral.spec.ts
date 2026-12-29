// E2E de la barra lateral de gestión (encargo 28, S2 y S3; ficha docs/ux/FICHA_E28_CONSOLIDADA.md).
// Es emulación de Chrome: no prueba cumplimiento de WCAG.
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import { desborde } from "./medidas";

// Este archivo usa addStyleTag (controles negativos), que la CSP bloquearía. La CSP real se exige en `e2e-prod`.
test.use({ bypassCSP: true });

const ORIGEN = "/proyectos/FX-P1/topografia/2/"; // «Nube FX patio norte»
const NOMBRES = ["Nube FX patio norte", "Ortomosaico FX acceso"];
const ETIQUETAS_AXE = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"];
const LARGOS = ["Nube FX estacionamiento poniente, primera campaña", "Nube FX estacionamiento poniente, segunda campaña"];

async function entrar(page: Page, ruta = ORIGEN, usuario = "fx-topografo") {
  await page.goto(`/_e2e/login/${usuario}/?next=${encodeURIComponent(ruta)}`);
  await expect(page.locator("main#contenido")).toBeVisible();
  await page.evaluate(() => document.fonts.ready);
}

/** Nombres de la barra que se cortan (desborde horizontal o vertical de su caja). */
const cortados = (page: Page) =>
  page.locator(".barra-lateral__nombre").evaluateAll((els) =>
    els.filter((e) => e.scrollWidth > e.clientWidth || e.scrollHeight > e.clientHeight).map((e) => e.textContent ?? ""),
  );

test("1280: la barra mide 208 px y los nombres de la siembra se leen completos", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 800 });
  await entrar(page);
  expect((await page.locator(".barra-lateral").boundingBox())!.width).toBe(208);
  const nombres = await page.locator(".barra-lateral__nombre").allTextContents();
  expect([...nombres].sort()).toEqual([...NOMBRES].sort());
  expect(await cortados(page)).toEqual([]);
  await expect(page.locator('.barra-lateral [aria-current="page"]')).toHaveCount(1);
  // los de la siembra caben en una línea; un nombre largo (inyectado, no se cambia la siembra) baja de línea sin cortarse
  await page.locator(".barra-lateral__nombre").first().evaluate((e) => (e.textContent = "Nube FX estacionamiento poniente, segunda campaña"));
  expect(await cortados(page)).toEqual([]);
  // control negativo: en una sola línea, ese nombre se corta
  await page.addStyleTag({ content: ".barra-lateral__nombre { display: block !important; white-space: nowrap !important; }" });
  expect((await cortados(page)).length).toBeGreaterThan(0);
});

// --- S3: plegado, panel móvil y teclado ------------------------------------------------------------------------
/** Las cuatro secciones de cortes futuros y dos nombres largos: solo en el DOM de la prueba, no en la siembra. */
async function inyectar(page: Page) {
  await page.evaluate((largos) => {
    const secciones = [
      ["file-text", "Resumen"],
      ["mountain", "Topografía"],
      ["cube", "Visor 3D"],
      ["users", "Personas"],
    ];
    const ul = document.createElement("ul");
    ul.className = "barra-lateral__enlaces barra-lateral__grupo barra-lateral__secciones";
    ul.setAttribute("aria-label", "Secciones del proyecto");
    ul.innerHTML = secciones
      .map(([i, t]) => `<li><a href="#"><svg class="ico" aria-hidden="true" focusable="false"><use href="/static/ui/iconos.svg#${i}"></use></svg><span>${t}</span></a></li>`)
      .join("");
    document.querySelector(".barra-lateral__levantamientos")!.before(ul);
    document.querySelectorAll(".barra-lateral__nombre").forEach((e, i) => (e.textContent = largos[i] ?? e.textContent));
  }, LARGOS);
}

const anchoBarra = async (page: Page) => (await page.locator(".barra-lateral").boundingBox())!.width;

/** Ítems visibles de la barra cuyo contenido no cabe en su caja o se sale de la barra. */
const rotulosCortados = (page: Page) =>
  page.locator(".barra-lateral").evaluate((barra) => {
    const borde = barra.getBoundingClientRect();
    return [...barra.querySelectorAll<HTMLElement>("a, button")]
      .filter((e) => e.getClientRects().length > 0)
      .filter((e) => {
        const texto = document.createRange();
        texto.selectNodeContents(e);
        const r = texto.getBoundingClientRect();
        return e.scrollWidth > e.clientWidth || r.left < borde.left - 0.5 || r.right > borde.right + 0.5;
      })
      .map((e) => e.textContent ?? "");
  });

/** Ítems visibles sin nombre accesible (ni `aria-label` ni texto). */
const sinNombre = (page: Page) =>
  page.locator(".barra-lateral").evaluate((barra) =>
    [...barra.querySelectorAll<HTMLElement>("a, button")]
      .filter((e) => e.getClientRects().length > 0)
      .filter((e) => !(e.getAttribute("aria-label") || e.textContent || "").trim()).length,
  );

for (const ancho of [360, 640, 1024, 1280]) {
  // 640×400 equivale a 1280×800 con zoom de 200 %
  test(`S3 ${ancho}: sin desborde con nombres largos y cuatro secciones, ni en la página ni en la barra`, async ({ page }) => {
    await page.setViewportSize({ width: ancho, height: ancho === 640 ? 400 : 800 });
    await entrar(page);
    await inyectar(page);
    if (ancho < 960) await page.locator("#boton-menu").click();
    await expect(page.locator(".barra-lateral")).toBeVisible();
    const d = await desborde(page);
    expect(d.scrollWidth).toBeLessThanOrEqual(d.innerWidth);
    expect(await cortados(page)).toEqual([]);
    expect(await rotulosCortados(page)).toEqual([]);
  });
}

test("S3 1024: Inicio sin secciones no se pliega; el levantamiento parte plegado y recuerda que se desplegó", async ({ page }) => {
  await page.setViewportSize({ width: 1024, height: 800 });
  const boton = page.locator(".barra-lateral__plegar");
  await entrar(page, "/inicio/");
  expect(await anchoBarra(page)).toBe(208);
  await expect(boton).toBeHidden();

  await entrar(page);
  expect(await anchoBarra(page)).toBe(72); // con secciones y sin preferencia, 960 a 1279 px parte plegada
  await expect(boton).toHaveAttribute("aria-expanded", "false");
  await expect(boton).toHaveAccessibleName("Desplegar menú");
  await expect(page.locator(".barra-lateral__cerrar")).toBeHidden();
  expect(await rotulosCortados(page)).toEqual([]);
  expect(await page.evaluate(() => localStorage.getItem("jej.menu/1"))).toBeNull();

  await boton.click();
  expect(await anchoBarra(page)).toBe(208);
  await page.reload();
  expect(await anchoBarra(page)).toBe(208);

  // control negativo: plegada de preferencia pero sin secciones, la barra no se pliega ni ofrece «Plegar»
  await page.evaluate(() => {
    document.documentElement.setAttribute("data-menu", "plegado");
    document.querySelector(".barra-lateral__secciones")!.remove();
  });
  expect(await anchoBarra(page)).toBe(208);
  await expect(boton).toBeHidden();
});

test("S3 1280: plegar deja 72 px, se recuerda al recargar y los rótulos no se cortan (Plex y respaldo)", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 800 });
  await entrar(page);
  await inyectar(page);
  expect(await anchoBarra(page)).toBe(208);
  const boton = page.locator(".barra-lateral__plegar");
  await expect(boton).toHaveAttribute("aria-expanded", "true");
  await boton.click();
  expect(await anchoBarra(page)).toBe(72);
  await expect(boton).toHaveAttribute("aria-expanded", "false");
  await expect(boton).toHaveAccessibleName("Desplegar menú");
  expect(await rotulosCortados(page)).toEqual([]);
  expect(await sinNombre(page)).toBe(0);
  await page.addStyleTag({ content: ".barra-lateral, .barra-lateral * { font-family: Arial, sans-serif !important; }" });
  expect(await rotulosCortados(page)).toEqual([]);
  await page.reload();
  await expect(page.locator("html")).toHaveAttribute("data-menu", "plegado");
  await inyectar(page);
  expect(await anchoBarra(page)).toBe(72);
  // control negativo: un ícono sin rótulo se detecta
  await page.locator(".barra-lateral__secciones a span").first().evaluate((e) => e.remove());
  expect(await sinNombre(page)).toBe(1);
});

test("S3: un valor inválido en localStorage no rompe la página", async ({ page }) => {
  const errores: string[] = [];
  page.on("pageerror", (e) => errores.push(e.message));
  await page.addInitScript(() => window.localStorage.setItem("jej.menu/1", "{roto"));
  await page.setViewportSize({ width: 1280, height: 800 });
  await entrar(page);
  await expect(page.locator("html")).toHaveAttribute("data-menu", "desplegado");
  expect(await anchoBarra(page)).toBe(208);
  expect(errores).toEqual([]);
});

test("S3: dos nombres que solo difieren al final se distinguen en tres líneas", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 800 });
  await entrar(page);
  await inyectar(page);
  expect(await cortados(page)).toEqual([]);
  // control negativo: en una línea el final, que los distingue, queda fuera
  await page.addStyleTag({ content: ".barra-lateral__nombre { -webkit-line-clamp: 1 !important; }" });
  expect((await cortados(page)).length).toBe(2);
});

/** Tras `n` tabulaciones, cuántas veces el foco quedó en la cabecera o en el contenido. */
async function fugas(page: Page, n = 12) {
  let total = 0;
  for (let i = 0; i < n; i++) {
    await page.keyboard.press("Tab");
    total += await page.evaluate(() => (document.activeElement?.closest("main, header") ? 1 : 0));
  }
  return total;
}

test("S3 360: «Menú» abre el panel modal, Tab no llega al contenido y Esc devuelve el foco", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 800 });
  await entrar(page);
  const menu = page.locator("#boton-menu");
  await expect(page.locator(".barra-lateral")).toBeHidden();
  await expect(menu).toHaveAttribute("aria-expanded", "false");
  await menu.click();
  await expect(menu).toHaveAttribute("aria-expanded", "true");
  await expect(page.locator("#menu-dialogo")).toHaveJSProperty("open", true);
  expect((await page.locator("#menu-dialogo").boundingBox())!.width).toBe(306); // min(20rem, 85vw)
  expect(await fugas(page)).toBe(0);
  await page.keyboard.press("Escape");
  await expect(page.locator("#menu-dialogo")).toHaveJSProperty("open", false);
  await expect(menu).toHaveAttribute("aria-expanded", "false");
  await expect(menu).toBeFocused();
  // control negativo: con el panel no modal, Tab sí llega al contenido
  await page.locator("#menu-dialogo").evaluate((d: HTMLDialogElement) => d.show());
  await page.locator(".barra-lateral a").last().focus();
  expect(await fugas(page)).toBeGreaterThan(0);
});

for (const esquema of ["light", "dark"] as const) {
  test(`S3 ${esquema}: axe sin violaciones con la barra plegada, desplegada y en el panel`, async ({ page }) => {
    await page.emulateMedia({ colorScheme: esquema });
    await page.setViewportSize({ width: 1280, height: 800 });
    await entrar(page);
    const violaciones = async () => (await new AxeBuilder({ page }).withTags(ETIQUETAS_AXE).analyze()).violations.map((v) => v.id);
    expect(await violaciones()).toEqual([]);
    await inyectar(page);
    await page.locator(".barra-lateral__plegar").click();
    expect(await violaciones()).toEqual([]);
    await page.setViewportSize({ width: 360, height: 800 });
    await page.locator("#boton-menu").click();
    expect(await violaciones()).toEqual([]);
  });
}

test("S3 forced-colors: la página actual se distingue por su borde", async ({ page }) => {
  await page.emulateMedia({ forcedColors: "active" });
  await page.setViewportSize({ width: 1280, height: 800 });
  await entrar(page);
  const borde = (e: Element) => getComputedStyle(e).borderTopWidth;
  expect(await page.locator('.barra-lateral [aria-current="page"]').evaluate(borde)).toBe("1px");
  expect(await page.locator(".barra-lateral__filas a:not([aria-current])").first().evaluate(borde)).toBe("0px");
});

test.describe("S3 táctil", () => {
  test.use({ hasTouch: true, isMobile: true, viewport: { width: 360, height: 800 } });
  test("las filas del panel miden al menos 44 px", async ({ page }) => {
    await entrar(page);
    await page.locator("#boton-menu").click();
    const altos = await page.locator(".barra-lateral a, .barra-lateral button:visible").evaluateAll((els) => els.map((e) => e.getBoundingClientRect().height));
    expect(altos.length).toBeGreaterThanOrEqual(3);
    expect(Math.min(...altos)).toBeGreaterThanOrEqual(44);
  });
});

test.describe("S3 sin JavaScript", () => {
  test.use({ javaScriptEnabled: false, viewport: { width: 360, height: 800 } });
  test("la barra queda desplegada y apilada sobre el contenido, sin «Menú» ni «Plegar»", async ({ page }) => {
    await page.goto(`/_e2e/login/fx-topografo/?next=${encodeURIComponent(ORIGEN)}`);
    const barra = (await page.locator(".barra-lateral").boundingBox())!;
    const main = (await page.locator("main#contenido").boundingBox())!;
    expect(barra.y + barra.height).toBeLessThanOrEqual(main.y + 0.5);
    await expect(page.locator("#boton-menu")).toBeHidden();
    await expect(page.locator(".barra-lateral__plegar")).toBeHidden();
  });
});
