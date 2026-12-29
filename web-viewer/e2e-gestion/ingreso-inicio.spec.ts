// E2E del ingreso, Inicio y Resumen (encargo 31, T8). Ingreso REAL con las cuentas FIXTURE de `sembrar_acceso_fx` (clave al azar por corrida);
// las demás pantallas entran con la ruta de prueba. Mide desborde, axe en ambos temas, solicitudes externas y movimiento, cada una con control negativo.
// No prueba lector de pantalla ni cumplimiento global de WCAG: solo lo medido aquí.
import { execFileSync } from "node:child_process";
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import { desborde } from "./medidas";

// Este archivo usa addStyleTag (controles negativos), que la CSP bloquearía. La CSP real se exige en `e2e-prod`.
test.use({ bypassCSP: true });

const BASE = "http://127.0.0.1:8791";
const CLAVE = process.env.JEJ_FX_CLAVE ?? "";
const CARPETA = "capturas/gestion/e31";
const ETIQUETAS_AXE = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"];
const ANCHOS = [360, 640, 1024, 1280];
const ESQUEMAS = ["light", "dark"] as const;

/** [nombre, usuario (null: sin sesión), ruta] */
const PANTALLAS: [string, string | null, string][] = [
  ["ingreso", null, "/ingresar/"],
  ["inicio-topografo", "fx-dos-proyectos", "/inicio/"],
  ["inicio-mandante", "fx-mandante", "/inicio/"],
  ["inicio-sin-proyectos", "fx-sin-proyectos", "/inicio/"],
  ["resumen", "fx-topografo", "/proyectos/FX-P1/"],
  ["resumen-mandante", "fx-mandante", "/proyectos/FX-P1/"],
  ["404", "fx-topografo", "/proyectos/FX-NO-EXISTE/"],
];

async function abrir(page: Page, usuario: string | null, ruta: string) {
  await page.goto(usuario ? `/_e2e/login/${usuario}/?next=${encodeURIComponent(ruta)}` : ruta);
  await expect(page.locator("main#contenido")).toBeVisible();
}

async function ingresar(page: Page, usuario: string, clave: string) {
  await page.locator("#us").focus();
  await page.keyboard.press("Control+A");
  await page.keyboard.type(usuario);
  await page.keyboard.press("Tab");
  await page.keyboard.type(clave);
  await page.keyboard.press("Enter");
}

const violaciones = async (page: Page) => {
  const r = await new AxeBuilder({ page }).withTags(ETIQUETAS_AXE).analyze();
  expect(r.passes.length, "axe no evaluó nada").toBeGreaterThan(5);
  return r.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(" | ")}`);
};

const animaciones = (page: Page) => page.evaluate(() => document.getAnimations().filter((a) => a.playState !== "finished").length);

test.describe("recorrido real", () => {
  test.beforeAll(() => expect(CLAVE.length, "falta JEJ_FX_CLAVE").toBeGreaterThan(10));

  test("ingreso con teclado, Inicio, levantamiento y salida; «Atrás» no muestra Inicio", async ({ page }) => {
    await page.goto("/");
    await ingresar(page, "fx-dos-proyectos", CLAVE);
    await expect(page).toHaveURL(`${BASE}/inicio/`);
    await expect(page.getByRole("heading", { level: 1 })).toHaveText("Inicio");
    const enlace = page.getByRole("region", { name: "Levantamientos registrados recientemente" }).getByRole("link", { name: "Nube FX patio norte" });
    await enlace.focus();
    await page.keyboard.press("Enter");
    await expect(page).toHaveURL(/\/proyectos\/FX-P1\/topografia\/\d+\/$/);
    await page.locator(".menu-usuario summary").click();
    await page.getByRole("button", { name: "Cerrar sesión" }).click();
    await expect(page).toHaveURL(`${BASE}/ingresar/`);
    await expect(page.getByText("Sesión cerrada.")).toBeVisible();
    for (let i = 0; i < 2; i++) {
      await page.goBack();
      await expect(page.getByRole("heading", { level: 1 })).toHaveText("Ingresar");
    }
  });

  test("sin JavaScript también se ingresa", async ({ browser }) => {
    const ctx = await browser.newContext({ javaScriptEnabled: false, baseURL: BASE });
    const page = await ctx.newPage();
    await page.goto("/ingresar/");
    await expect(page.getByRole("button", { name: "Mostrar contraseña" })).toBeHidden();
    await page.locator("#us").fill("fx-dos-proyectos");
    await page.locator("#cl").fill(CLAVE);
    await page.getByRole("button", { name: "Ingresar" }).click();
    await expect(page).toHaveURL(`${BASE}/inicio/`);
    await ctx.close();
  });

  test("tras un error el foco va a la contraseña; «Mostrar» alterna sin perder lo escrito", async ({ page }) => {
    await page.goto("/ingresar/");
    await ingresar(page, "fx-dos-proyectos", "clave-equivocada-0000");
    await expect(page.getByRole("alert")).toContainText("Usuario o contraseña incorrectos.");
    await expect(page.locator("#cl")).toBeFocused();
    await expect(page.locator("#cl")).toHaveValue("");
    await expect(page.locator("#us")).toHaveValue("fx-dos-proyectos");
    await page.locator("#cl").fill("abc");
    await page.getByRole("button", { name: "Mostrar contraseña" }).click();
    await expect(page.locator("#cl")).toHaveAttribute("type", "text");
    await page.getByRole("button", { name: "Ocultar contraseña" }).click();
    await expect(page.locator("#cl")).toHaveAttribute("type", "password");
    await expect(page.locator("#cl")).toHaveValue("abc");
  });
});

for (const [nombre, usuario, ruta] of PANTALLAS) {
  test(`${nombre}: sin desborde a ${ANCHOS.join(", ")} px`, async ({ page }) => {
    await abrir(page, usuario, ruta);
    for (const ancho of ANCHOS) {
      await page.setViewportSize({ width: ancho, height: 800 });
      const d = await desborde(page);
      expect(d.scrollWidth, `${ancho} px`).toBeLessThanOrEqual(d.innerWidth);
    }
  });

  for (const esquema of ESQUEMAS) {
    test(`${nombre} ${esquema}: axe sin violaciones, sin solicitudes externas, y capturas`, async ({ page }) => {
      const externas: string[] = [];
      page.on("request", (r) => {
        if (!r.url().startsWith(BASE) && !r.url().startsWith("data:")) externas.push(r.url());
      });
      await page.emulateMedia({ colorScheme: esquema, reducedMotion: "reduce" });
      for (const ancho of [360, 1280]) {
        await page.setViewportSize({ width: ancho, height: 800 });
        await abrir(page, usuario, ruta);
        expect(await violaciones(page)).toEqual([]);
        await page.screenshot({ path: `${CARPETA}/${ancho}x800-${esquema}-${nombre}.png`, fullPage: true });
      }
      expect(externas).toEqual([]);
    });
  }

  test(`${nombre}: movimiento de una sola vez, sin saltos, y ninguno con movimiento reducido`, async ({ page }) => {
    await page.addInitScript(() => {
      const w = window as unknown as { cls: number; movidos: string[] };
      w.cls = 0;
      w.movidos = [];
      new PerformanceObserver((l) => {
        type Salto = { value: number; hadRecentInput: boolean; sources: { node: Node | null; previousRect: DOMRect; currentRect: DOMRect }[] };
        for (const e of l.getEntries() as unknown as Salto[]) {
          if (e.hadRecentInput) continue;
          w.cls += e.value;
          for (const s of e.sources) {
            const n = s.node instanceof Element ? s.node : s.node?.parentElement;
            const caja = (r: DOMRect) => `${r.x.toFixed(1)},${r.y.toFixed(1)},${r.width.toFixed(1)}x${r.height.toFixed(1)}`;
            w.movidos.push(`${n?.tagName}.${n?.className} ${caja(s.previousRect)} -> ${caja(s.currentRect)}`);
          }
        }
      }).observe({ type: "layout-shift", buffered: true });
    });
    await page.emulateMedia({ reducedMotion: "no-preference" });
    await abrir(page, usuario, ruta);
    expect(await page.evaluate(() => document.getAnimations().length)).toBeLessThanOrEqual(15);
    await page.waitForTimeout(2500);
    expect(await animaciones(page), "animaciones a los 2500 ms").toBe(0);
    expect(await page.evaluate(() => (window as unknown as { cls: number }).cls), `CLS: ${await page.evaluate(() => (window as unknown as { movidos: string[] }).movidos.join(" | "))}`).toBe(0);
    await page.emulateMedia({ reducedMotion: "reduce" });
    await page.reload();
    expect(await page.evaluate(() => document.getAnimations().length)).toBe(0);
  });
}

test("negativos: una animación infinita y un nodo de 2000 px se detectan", async ({ page }) => {
  await abrir(page, null, "/ingresar/");
  await page.evaluate(() => {
    const n = document.createElement("div");
    n.style.cssText = "width:2000px;height:4px";
    document.querySelector("main")!.append(n);
    n.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 100, iterations: Infinity });
  });
  await page.waitForTimeout(2500);
  expect(await animaciones(page)).toBeGreaterThan(0);
  const d = await desborde(page);
  expect(d.scrollWidth).toBeGreaterThan(d.innerWidth);
});

test("1280×800 con la barra desplegada: la cadena cabe en sus cuatro columnas", async ({ page }) => {
  await abrir(page, "fx-dos-proyectos", "/inicio/");
  const medidas = await page.evaluate(() =>
    [document.querySelector(".cadena")!, ...document.querySelectorAll(".cadena__etapa")].map((n) => [n.scrollWidth, n.clientWidth]),
  );
  expect(medidas.length).toBe(5);
  for (const [s, c] of medidas) expect(s).toBeLessThanOrEqual(c);
  const tops = await page.locator(".cadena__etapa").evaluateAll((n) => n.map((e) => Math.round(e.getBoundingClientRect().top)));
  expect(new Set(tops).size, "en una sola fila").toBe(1);
});

for (const esquema of ESQUEMAS) {
  test(`capturas ${esquema}: ingreso con error y bloqueado, y 403 con una respuesta de prueba`, async ({ page }) => {
    await page.emulateMedia({ colorScheme: esquema, reducedMotion: "reduce" });
    // ninguna ruta real produce 403 hoy: se dibuja la plantilla en el proceso de pruebas y se sirve desde una ruta interceptada
    const codigo = [
      "import sys",
      "from accounts.models import User",
      "from django.test import RequestFactory",
      "from portal.acceso import pagina_403",
      "r = RequestFactory().get('/')",
      "r.user = User(username='fx-modelador')", // sin guardar: solo para dibujar la cabecera real
      "sys.stdout.buffer.write(pagina_403(r).content)",
    ].join("; ");
    const externas: string[] = [];
    page.on("request", (q) => {
      if (!q.url().startsWith(BASE) && !q.url().startsWith("data:")) externas.push(q.url());
    });
    const html = execFileSync(
      "python",
      ["manage.py", "shell", "-v", "0", "-c", codigo],
      { cwd: "../server", env: { ...process.env, DJANGO_SETTINGS_MODULE: "config.settings.e2e", JEJ_E2E_LOGIN: "1", PYTHONPATH: "." } },
    ).toString("utf8");
    await page.route("**/_captura403/", (r) => r.fulfill({ status: 403, contentType: "text/html; charset=utf-8", body: html }));
    for (const ancho of [360, 1280]) {
      await page.setViewportSize({ width: ancho, height: 800 });
      await page.goto("/_captura403/");
      await expect(page.getByText("Su rol no permite abrir esta sección.")).toBeVisible();
      await expect(page.locator(".barra-lateral, .pie-marco, #boton-menu")).toHaveCount(0);
      expect(externas).toEqual([]);
      expect(await violaciones(page)).toEqual([]);
      await page.screenshot({ path: `${CARPETA}/${ancho}x800-${esquema}-403.png`, fullPage: true });

      const nombre = `fx-captura-${esquema}-${ancho}`; // nombre inexistente: no bloquea ninguna cuenta real
      await page.goto("/ingresar/");
      await ingresar(page, nombre, "clave-equivocada-0000");
      await expect(page.getByRole("alert")).toContainText("Usuario o contraseña incorrectos.");
      expect(await violaciones(page)).toEqual([]);
      await page.screenshot({ path: `${CARPETA}/${ancho}x800-${esquema}-ingreso-error.png`, fullPage: true });
      for (let i = 0; i < 4; i++) {
        const respuesta = page.waitForResponse((r) => r.request().method() === "POST" && r.url().endsWith("/ingresar/"));
        await ingresar(page, nombre, "clave-equivocada-0000");
        await respuesta;
        await page.waitForLoadState("load");
      }
      await expect(page.getByRole("alert")).toContainText("Demasiados intentos fallidos");
      expect(await violaciones(page)).toEqual([]);
      await page.screenshot({ path: `${CARPETA}/${ancho}x800-${esquema}-ingreso-bloqueado.png`, fullPage: true });
    }
  });
}

/** Fondo de los dos paneles del último levantamiento, comparado con el color que resuelve `--surface`. */
const fondosDePanel = (page: Page) =>
  page.evaluate(() => {
    const sonda = document.body.appendChild(document.createElement("div"));
    sonda.style.background = "var(--surface)";
    const surface = getComputedStyle(sonda).backgroundColor;
    sonda.remove();
    const paneles = [...document.querySelectorAll(".ultimo > .seccion")].map((e) => getComputedStyle(e).backgroundColor);
    return { surface, paneles };
  });

for (const esquema of ESQUEMAS) {
  test(`Inicio ${esquema}: «Último levantamiento» y «Puntos de control» son paneles sobre --surface`, async ({ page }) => {
    await page.emulateMedia({ colorScheme: esquema });
    await abrir(page, "fx-dos-proyectos", "/inicio/");
    const antes = await fondosDePanel(page);
    expect(antes.paneles).toEqual([antes.surface, antes.surface]);
    // control negativo: sin la regla del panel, el contenido queda sobre el fondo de la página
    await page.addStyleTag({ content: ".ultimo > .seccion { background: transparent !important; }" });
    const sin = await fondosDePanel(page);
    expect(sin.paneles).not.toEqual([sin.surface, sin.surface]);
  });
}

for (const esquema of ESQUEMAS) {
  test(`«Entorno de prueba» ${esquema}: a 360 solo en el menú de usuario; a 1280 solo en la cabecera`, async ({ page }) => {
    await page.emulateMedia({ colorScheme: esquema, reducedMotion: "reduce" });
    const cabecera = page.locator(".cabecera > .entorno");
    const enMenu = page.locator(".entorno-menu");
    await page.setViewportSize({ width: 360, height: 800 });
    await abrir(page, "fx-dos-proyectos", "/inicio/");
    await expect(cabecera).toBeHidden();
    await expect(enMenu).toBeHidden();
    await page.locator(".menu-usuario > summary").click();
    await expect(enMenu).toBeVisible();
    expect(await violaciones(page)).toEqual([]);
    await page.screenshot({ path: `${CARPETA}/360x800-${esquema}-menu-usuario.png` });
    await page.setViewportSize({ width: 1280, height: 800 });
    await expect(cabecera).toBeVisible();
    await expect(enMenu).toBeHidden();
  });

  test(`captura ${esquema}: levantamiento a 1024 con la barra plegada`, async ({ page }) => {
    await page.emulateMedia({ colorScheme: esquema, reducedMotion: "reduce" });
    await page.setViewportSize({ width: 1024, height: 800 });
    await abrir(page, "fx-topografo", "/proyectos/FX-P1/topografia/2/");
    await expect(page.locator(".barra-lateral__cerrar")).toBeHidden();
    await page.screenshot({ path: `${CARPETA}/1024x800-${esquema}-levantamiento.png` });
  });
}

// --- E41b T3 (V-02): a 360 la georreferencia y el control de cada levantamiento se ven sin desplazar ------------
const REGION_LEV = "Levantamientos registrados recientemente";

for (const ancho of [360, 1280]) {
  test(`E41b T3 Inicio ${ancho}: georreferencia y control de cada levantamiento sin desplazar ni duplicar`, async ({ page }) => {
    await page.setViewportSize({ width: ancho, height: 800 });
    await abrir(page, "fx-dos-proyectos", "/inicio/");
    const region = page.getByRole("region", { name: REGION_LEV });
    // control negativo: un nombre de 200 caracteres y el estado más largo no cortan texto
    await region.evaluate((r) => {
      r.querySelector("tbody td a")!.textContent = "Levantamiento FIXTURE de nombre largo ".repeat(6).slice(0, 200);
      for (const t of r.querySelectorAll("tbody tr:first-child .estado--linea .texto")) t.textContent = "EPSG declarado, NO validada";
    });
    const medida = await region.evaluate((r) => ({ s: r.scrollWidth, c: r.clientWidth }));
    const d = await desborde(page);
    expect(d.scrollWidth).toBeLessThanOrEqual(d.innerWidth);
    if (ancho === 360) {
      expect(medida.s).toBeLessThanOrEqual(medida.c);
      const fila = region.locator("tbody tr").first();
      await expect(fila.locator(".seg-angosta .estado--linea")).toHaveCount(2);
      for (const estado of await fila.locator(".seg-angosta .estado--linea .texto").all()) await expect(estado).toBeInViewport();
    } else {
      await expect(region.locator(".seg-angosta").first()).toBeHidden();
      await expect(region.locator("thead th", { hasText: "Georreferencia" })).toBeVisible();
    }
    // la fecha de Registro no se parte
    const alturas = await region.locator(".sin-corte").evaluateAll((els) => els.filter((e) => e.getClientRects().length).map((e) => e.getClientRects().length));
    expect(alturas.length).toBeGreaterThan(0);
    expect(alturas.every((n) => n === 1)).toBe(true);
  });
}

// --- E41b T5 (V-10 a V-12): franja agrupada, sin separadores sueltos, leyenda acorde al ancho y rótulos legibles ---
const ADVERTENCIA_GEORREF = "El control en tolerancia no valida la georreferencia.";

for (const ancho of [360, 768, 1440]) {
  test(`E41b T5 Inicio ${ancho}: leyenda acorde al ancho, línea de marco sin bordes y rótulos con contorno`, async ({ page }) => {
    await page.setViewportSize({ width: ancho, height: 900 });
    await abrir(page, "fx-dos-proyectos", "/inicio/");
    // control negativo: la advertencia sobre la georreferencia se ve en los tres anchos
    await expect(page.locator(".cadena__leyenda")).toContainText(ADVERTENCIA_GEORREF);
    await expect(page.locator(".cadena__leyenda")).toBeVisible();
    const lineas = page.getByText("Línea continua:", { exact: false });
    if (ancho < 1024) await expect(lineas).toBeHidden();
    else await expect(lineas).toBeVisible();
    const bordes = await page.locator(".ultimo__marco .linea-marco li").evaluateAll((els) =>
      els.map((e) => {
        const s = getComputedStyle(e);
        return [s.borderInlineEndWidth, s.paddingLeft, s.paddingRight].join(" ");
      }),
    );
    expect(bordes.length).toBe(5);
    expect(new Set(bordes)).toEqual(new Set(["0px 0px 0px"]));
    const contorno = await page.locator(".plano .plano__id").first().evaluate((e) => {
      const s = getComputedStyle(e);
      return [s.strokeWidth, s.paintOrder, s.stroke === "none"].join(" ");
    });
    expect(contorno).toBe("3px stroke false");
    // el enlace del último levantamiento queda al extremo derecho y lo demás agrupado a la izquierda
    const franja = await page.locator(".ultimo header").first().evaluate((h) => {
      const cajas = [...h.children].map((c) => c.getBoundingClientRect());
      const r = h.getBoundingClientRect();
      const margen = parseFloat(getComputedStyle(h).paddingRight);
      return { derecha: Math.abs(r.right - margen - cajas.at(-1)!.right), hueco: cajas[1].left - cajas[0].right, gap: parseFloat(getComputedStyle(h).columnGap) };
    });
    expect(franja.derecha).toBeLessThanOrEqual(1);
    if (ancho === 1440) expect(Math.abs(franja.hueco - franja.gap)).toBeLessThanOrEqual(1);
  });
}
