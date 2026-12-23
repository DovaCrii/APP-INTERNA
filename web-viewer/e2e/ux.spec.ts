// Encargo 3: UX/UI del visor (ESPEC UX/UI v01): tamaño del lienzo, contraste real, objetivos, movimiento, estados, marca, tema y foco.
import { test, type Page } from "@playwright/test";
import { razon } from "../e2e-gestion/medidas";
import { abrir, expect, tecla } from "./util";

// Línea base del encargo 2 (760×692 a 1280×800, 3 columnas fijas 220/300). Visor v3 (ficha, D8): el lienzo por defecto es menor porque la cinta, el título y los docks 260/320 con dock inferior plegado ocupan más; medido: 692×644.
const LIENZO_T0 = { width: 692, height: 644 };

interface Medida {
  sel: string;
  texto: string;
  ratio: number;
}

/** Contraste WCAG 2.2 de cada elemento que cumpla el selector: color computado contra el fondo efectivo (se sube por los ancestros). */
async function contrastes(page: Page, selectores: string[]): Promise<Medida[]> {
  return page.evaluate((sels) => {
    type C = [number, number, number, number];
    const parse = (s: string): C => {
      const n = (s.match(/-?\d*\.?\d+(?:e-?\d+)?/g) ?? []).map(Number);
      if (s.startsWith("color(")) return [n[0] * 255, n[1] * 255, n[2] * 255, n[3] ?? 1];
      return [n[0], n[1], n[2], n[3] ?? 1];
    };
    const sobre = (f: C, b: C): C => {
      const a = f[3];
      return [f[0] * a + b[0] * (1 - a), f[1] * a + b[1] * (1 - a), f[2] * a + b[2] * (1 - a), 1];
    };
    const fondo = (el: Element | null): C => {
      if (!el) return [255, 255, 255, 1];
      const c = parse(getComputedStyle(el).backgroundColor);
      if (c[3] >= 1) return c;
      return sobre(c, fondo(el.parentElement));
    };
    const lum = (c: C) => {
      const [r, g, b] = c.slice(0, 3).map((v) => {
        const x = v / 255;
        return x <= 0.04045 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4;
      });
      return 0.2126 * r + 0.7152 * g + 0.0722 * b;
    };
    const out: { sel: string; texto: string; ratio: number }[] = [];
    for (const sel of sels) {
      for (const el of document.querySelectorAll(sel)) {
        if (!(el as HTMLElement).offsetParent && getComputedStyle(el).position !== "fixed") continue; // oculto
        const bg = fondo(el);
        const fg = sobre(parse(getComputedStyle(el).color), bg);
        const [a, b] = [lum(fg), lum(bg)];
        out.push({ sel, texto: (el.textContent ?? "").trim().slice(0, 40), ratio: (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05) });
      }
    }
    return out;
  }, selectores);
}

function exigir(medidas: Medida[], sels: string[], minimo = 4.5) {
  for (const s of sels) expect(medidas.some((m) => m.sel === s), `sin elementos para ${s}`).toBe(true);
  const malos = medidas.filter((m) => m.ratio < minimo).map((m) => `${m.sel} «${m.texto}» ${m.ratio.toFixed(2)}`);
  expect(malos).toEqual([]);
}

test("UX-1 (actualizado en v3 por la ficha): el lienzo por defecto mide 692×644 a 1280×800 (v2: 760×692)", async ({ page }) => {
  await abrir(page);
  const b = await page.locator("#lienzo").boundingBox();
  expect(b?.width).toBe(LIENZO_T0.width);
  expect(b?.height).toBe(LIENZO_T0.height);
});

for (const esquema of ["light", "dark"] as const) {
  test(`UX-2 (${esquema}): contraste >= 4,5 por getComputedStyle en cabecera, barra de estado, botón activo, paneles y ayuda`, async ({ page }) => {
    await page.emulateMedia({ colorScheme: esquema });
    await abrir(page);
    await tecla(page, "x"); // botón X activo (aria-pressed=true) y «· Rayos X» en la barra
    await tecla(page, "?"); // ayuda abierta
    await expect(page.locator("#ayuda")).toBeVisible();
    const sels = [
      "#cabecera", "#cabecera h1", "#barra-estado span", "#estado-georef",
      '#barra-cad button[data-cad="X"][aria-pressed="true"]', '#barra-cad button[aria-pressed="false"]',
      "#panel-izq h2", "#panel-der h2", "#panel-der p", "#ayuda", "#ayuda p", "#tema",
    ];
    exigir(await contrastes(page, sels), sels);
  });

  test(`UX-2b (${esquema}): con georreferencia validada la insignia .badge-ok también cumple`, async ({ page }) => {
    await page.emulateMedia({ colorScheme: esquema });
    await abrir(page, "linea=FX-L1&v=1&georef=validada");
    await expect(page.locator("#estado-georef")).toHaveClass(/badge-ok/);
    exigir(await contrastes(page, ["#estado-georef", "#barra-estado span"]), ["#estado-georef"]);
  });
}

for (const esquema of ["light", "dark"] as const) {
  test(`R-4 (${esquema}): «sin dato» en la barra de estado cumple >= 4,5:1 contra --header (y con --text-muted falla)`, async ({ page }) => {
    await page.emulateMedia({ colorScheme: esquema });
    // el «sin dato» con clase vive en «Georreferencia: sin dato» (sin modelo); se provoca con un 404 de scene-config
    await page.route("**/datos/scene-config-v1.json", (r) => r.fulfill({ status: 404, body: "no" }));
    await page.goto("/?linea=FX-L1&v=1");
    await expect(page.locator("#estado-georef.georef-sin-dato .sin-dato")).toBeVisible();
    expect(await page.locator("#barra-estado .sin-dato").count()).toBeGreaterThan(0);
    exigir(await contrastes(page, ["#barra-estado .sin-dato"]), ["#barra-estado .sin-dato"]);
    // control negativo (solo en claro: en oscuro --text-muted ya pasa): con el color anterior (--text-muted) la medición falla
    if (esquema === "dark") return;
    await page.addStyleTag({ content: "#barra-estado .sin-dato { color: var(--text-muted) !important; }" });
    const malos = (await contrastes(page, ["#barra-estado .sin-dato"])).filter((m) => m.ratio < 4.5);
    expect(malos.length, "con --text-muted el contraste debe quedar bajo 4,5:1").toBeGreaterThan(0);
  });
}

test("UX-2c control negativo: un nodo #58B7E6 sobre #FFF debe fallar la medición", async ({ page }) => {
  await abrir(page);
  await page.evaluate(() => {
    const d = document.createElement("div");
    d.id = "control-malo";
    d.setAttribute("style", "background:#ffffff;color:#58b7e6");
    d.textContent = "contraste insuficiente";
    document.body.append(d);
  });
  const m = await contrastes(page, ["#control-malo"]);
  expect(m).toHaveLength(1);
  expect(m[0].ratio).toBeLessThan(4.5);
  expect(m[0].ratio).toBeGreaterThan(2);
});

test("UX-4: todos los controles visibles miden al menos 24×24 px (WCAG 2.5.8), también con el boceto abierto", async ({ page }) => {
  await abrir(page);
  await tecla(page, "d"); // abre el panel de boceto: más botones, selects e inputs
  await expect(page.locator("#sel-snap")).toBeVisible();
  const chicos = await page.evaluate(() => {
    const out: string[] = [];
    for (const el of document.querySelectorAll<HTMLElement>("button, select, input")) {
      // D-15: la casilla mide 1 rem; su objetivo de puntero es la fila (label) que la contiene, que debe medir >= 24 px; una casilla sin fila se mide a sí misma
      const objetivo = el instanceof HTMLInputElement && el.type === "checkbox" ? (el.closest("label") ?? el) : el;
      const r = objetivo.getBoundingClientRect();
      if (r.width === 0 && r.height === 0) continue;
      if (r.width < 24 || r.height < 24) out.push(`${el.tagName}#${el.id || el.dataset.cad || el.dataset.bt || el.dataset.capa || ""} ${r.width}×${r.height}`);
    }
    return out;
  });
  expect(chicos).toEqual([]);
  const n = await page.locator("button, select, input").count();
  expect(n).toBeGreaterThan(20);
});

test.describe("UX-4b: pointer:coarse", () => {
  test.use({ hasTouch: true, isMobile: true });
  test("con puntero grueso los botones VISIBLES miden >= 44 px (v3: los que pasan a «Más ▾» van ocultos; solo si la emulación activa pointer:coarse)", async ({ page }) => {
    await page.goto("/?linea=FX-L1&v=1");
    const coarse = await page.evaluate(() => matchMedia("(pointer: coarse)").matches);
    test.skip(!coarse, "la emulación no activa pointer:coarse en este Chrome: queda sin verificar (límite documentado)");
    await page.waitForFunction(() => (window as any).__jej?.listo === true, undefined, { timeout: 30_000 });
    const chicos = await page.evaluate(() => [...document.querySelectorAll<HTMLElement>("#barra-cad button")].filter((b) => b.getClientRects().length > 0 && b.getBoundingClientRect().height < 44).length);
    expect(chicos).toBe(0);
  });
});

test("UX-5: con prefers-reduced-motion ninguna transición dura >= 50 ms (control: sin la preferencia, la barra de carga usa 120 ms)", async ({ page }) => {
  const maxMs = () =>
    page.evaluate(() => {
      const ms = (s: string) => Math.max(...s.split(",").map((x) => (x.trim().endsWith("ms") ? parseFloat(x) : parseFloat(x) * 1000)));
      return Math.max(...[...document.querySelectorAll("*")].map((e) => ms(getComputedStyle(e).transitionDuration)));
    });
  await page.emulateMedia({ reducedMotion: "no-preference" });
  await abrir(page);
  expect(await maxMs()).toBeGreaterThanOrEqual(100);
  await page.emulateMedia({ reducedMotion: "reduce" });
  expect(await maxMs()).toBeLessThan(50);
});

test("UX-6 (actualizado en v3, T-t3): el botón activo se distingue del inactivo sin depender del color (borde inferior de 3 px, no box-shadow) y aria-pressed es correcto", async ({ page }) => {
  await abrir(page);
  const x = page.locator('#barra-cad button[data-cad="X"]');
  const borde = () => x.evaluate((e) => getComputedStyle(e).borderBottomWidth);
  await expect(x).toHaveAttribute("aria-pressed", "false");
  const inactivo = await borde();
  expect(inactivo).toBe("1px");
  await tecla(page, "x");
  await expect(x).toHaveAttribute("aria-pressed", "true");
  expect(await borde()).toBe("3px");
  expect(await x.evaluate((e) => getComputedStyle(e).boxShadow)).toBe("none"); // la señal NO es una sombra (forced-colors la anula)
  await expect(page.locator("#estado-modo")).toContainText("Rayos X");
  await tecla(page, "x");
  await expect(x).toHaveAttribute("aria-pressed", "false");
  expect(await borde()).toBe(inactivo);
  await expect(page.locator("#estado-modo")).not.toContainText("Rayos X");
});
test("UX-6b (actualizado en v3 por la ficha): H marca «paneles ocultos» en texto y los docks vuelven a 260/320 al mostrarlos (v2: 220/300)", async ({ page }) => {
  await abrir(page);
  await tecla(page, "h");
  await expect(page.locator("#estado-modo")).toContainText("paneles ocultos");
  await expect(page.locator("#app")).toHaveAttribute("data-paneles", "ocultos");
  await expect(page.locator("#panel-izq")).toHaveAttribute("hidden", "");
  await tecla(page, "h");
  await expect(page.locator("#app")).not.toHaveAttribute("data-paneles", /.*/);
  expect((await page.locator("#panel-izq").boundingBox())?.width).toBe(260);
  expect((await page.locator("#panel-der").boundingBox())?.width).toBe(320);
});

test("UX-7: la marca y el favicon cargan y no hay peticiones fuera del origen", async ({ page, baseURL }) => {
  const fuera: string[] = [];
  const origen = new URL(baseURL!).origin;
  page.on("request", (r) => {
    if (/^(data|blob):/.test(r.url())) return;
    if (new URL(r.url()).origin !== origen) fuera.push(r.url());
  });
  const marca: number[] = [];
  page.on("response", (r) => {
    if (r.url().includes("/marca/")) marca.push(r.status());
  });
  await abrir(page);
  const logo = page.locator("#cabecera img.logo");
  await expect(logo).toHaveAttribute("src", "/marca/LD_icono_oscuro.svg");
  await expect(logo).toHaveAttribute("alt", "");
  expect(await logo.evaluate((i: HTMLImageElement) => i.complete && i.naturalWidth > 0)).toBe(true);
  const favicon = await page.locator('link[rel="icon"]').getAttribute("href");
  expect(favicon).toBe("/marca/LD_icono_claro.svg");
  const r = await page.request.get(favicon!);
  expect(r.status()).toBe(200);
  expect(r.headers()["content-type"]).toContain("svg");
  expect(marca.length).toBeGreaterThan(0);
  expect(marca.every((s) => s === 200)).toBe(true);
  await expect(page.locator("#cabecera h1")).toHaveText("Levantamiento Digital · LAB");
  expect(fuera).toEqual([]);
});

test("UX-8: el tema persiste tras recargar; un valor inválido vuelve a automático", async ({ page }) => {
  await page.emulateMedia({ colorScheme: "light" });
  await abrir(page);
  const boton = page.locator("#tema");
  await expect(boton).toHaveText("Tema: automático");
  await boton.click();
  await expect(boton).toHaveText("Tema: claro");
  await boton.click();
  await expect(boton).toHaveText("Tema: oscuro");
  await expect(page.locator("html")).toHaveAttribute("data-tema", "oscuro");
  await page.reload();
  await page.waitForFunction(() => (window as any).__jej?.listo === true);
  await expect(boton).toHaveText("Tema: oscuro");
  expect(await page.evaluate(() => localStorage.getItem("jej.tema"))).toBe("oscuro");
  await expect(page.locator("html")).toHaveAttribute("data-tema", "oscuro");
  // el tema manual manda sobre prefers-color-scheme (aquí claro): cabecera #16324A del tema oscuro (D2); sin persistir sería #14293D
  expect(await page.locator("#cabecera").evaluate((e) => getComputedStyle(e).backgroundColor)).toBe("rgb(22, 50, 74)");
  // control negativo: valor inválido
  await page.evaluate(() => localStorage.setItem("jej.tema", "rosado"));
  await page.reload();
  await page.waitForFunction(() => (window as any).__jej?.listo === true);
  await expect(boton).toHaveText("Tema: automático");
  await expect(page.locator("html")).not.toHaveAttribute("data-tema", /.*/);
  expect(await page.locator("#cabecera").evaluate((e) => getComputedStyle(e).backgroundColor)).toBe("rgb(20, 41, 61)"); // #14293D, claro D2
});

test("UX-9: con Tab el foco es visible (contorno >= 2 px) en cada control, incluido el lienzo", async ({ page }) => {
  await abrir(page);
  await page.locator("body").click({ position: { x: 5, y: 5 } }); // foco inicial fuera de los controles
  const vistos: string[] = [];
  for (let i = 0; i < 40; i++) {
    await page.keyboard.press("Tab");
    const f = await page.evaluate(() => {
      const e = document.activeElement as HTMLElement;
      const s = getComputedStyle(e);
      return { id: e.id || e.tagName, estilo: s.outlineStyle, ancho: parseFloat(s.outlineWidth), tag: e.tagName };
    });
    if (f.tag === "BODY") break;
    expect(f.estilo, `${f.id}: sin contorno`).not.toBe("none");
    expect(f.ancho, `${f.id}: contorno < 2 px`).toBeGreaterThanOrEqual(2);
    vistos.push(f.id);
  }
  expect(vistos).toContain("lienzo");
  expect(vistos.length).toBeGreaterThan(15);
});

// Trasladada desde e2e-gestion (encargo 28, variante A): los colores de datos solo se usan en el visor.
test("E28 oscuro: las categorías y la comparación mantienen ≥ 3:1 sobre las superficies del visor", async ({ page }) => {
  await page.emulateMedia({ colorScheme: "dark" });
  await abrir(page);
  const datos = [...Array.from({ length: 8 }, (_, i) => `cat-${i + 1}`), "cat-sin-dato", "cmp-agregado", "cmp-quitado", "cmp-desplazado", "cmp-modificado", "cmp-sin-cambio"];
  const bajos = async () => {
    const c = await page.evaluate((nombres) => {
      const s = document.createElement("span");
      document.body.append(s);
      const r = nombres.map((n) => { s.style.color = `var(--${n})`; return [n, getComputedStyle(s).color] as const; });
      s.remove();
      return Object.fromEntries(r);
    }, [...datos, "bg", "surface", "surface-2"]);
    return ["bg", "surface", "surface-2"].flatMap((f) => datos.filter((d) => razon(c[d], c[f]) < 3).map((d) => `${d}/${f}`));
  };
  expect(await bajos()).toEqual([]);
  // negativo: con el panel oscuro de gestión, cat-3 no llega a 3
  await page.addStyleTag({ content: ":root:root:root { --surface: #25303c; }" });
  expect(await bajos()).toContain("cat-3/surface");
});
