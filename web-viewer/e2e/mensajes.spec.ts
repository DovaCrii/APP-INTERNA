// Visor v3 D-12 (ficha 7b): pestaña «Mensajes (n)» en el dock inferior: registro en memoria, columnas, filtro, conteo, copiar, limpiar, vacío exacto,
// región aria-live que anuncia solo errores y advertencias. Solo datos sintéticos FIXTURE.
import AxeBuilder from "@axe-core/playwright";
import { test, type Page } from "@playwright/test";
import { abrir, angostarHasta, expect } from "./util";

const tab = (page: Page) => page.locator("#tab-mensajes");
const abrirPanel = async (page: Page) => {
  await tab(page).click(); // la pestaña abre el dock plegado
  await expect(page.locator("#mensajes")).toBeVisible();
};

test("D-12: con un layout guardado inválido aparece 1 advertencia de Diseño y la pestaña dice «Mensajes (1)»", async ({ page }) => {
  await page.addInitScript(() => localStorage.setItem("jej.layout/1", "{no es json"));
  await abrir(page);
  const lista = await page.evaluate(() => (window as any).__jej.mensajes().lista);
  expect(lista.filter((m: any) => m.origen === "Diseño")).toHaveLength(1);
  expect(lista.find((m: any) => m.origen === "Diseño")).toMatchObject({ nivel: "aviso", texto: "La disposición guardada no era válida; se restableció la disposición por defecto." });
  // además de la advertencia de georreferencia (FIXTURE no validada)
  await expect(tab(page)).toHaveText("Mensajes (3)"); // R-5: total de entradas = carga (info) + georreferencia + Diseño
});

test("D-12 negativo: con el layout válido (o ausente) no hay advertencia de Diseño", async ({ page }) => {
  await abrir(page);
  const lista = await page.evaluate(() => (window as any).__jej.mensajes().lista);
  expect(lista.filter((m: any) => m.origen === "Diseño")).toHaveLength(0);
  await expect(tab(page)).toHaveText("Mensajes (2)"); // R-5: carga (info) + georreferencia NO validada
});

test("D-12: columnas Hora · Nivel (ícono + palabra) · Origen · Mensaje, conteo «n de N» y filtro por nivel", async ({ page }) => {
  await abrir(page);
  await abrirPanel(page);
  expect(await page.locator("#mensajes-tabla thead th").allInnerTexts()).toEqual(["Hora", "Nivel", "Origen", "Mensaje"]);
  const fila = page.locator("#mensajes-tabla tbody tr").first();
  await expect(fila.locator("td").first()).toHaveText(/^\d{2}:\d{2}:\d{2}$/);
  await expect(page.locator("#mensajes-tabla tbody tr", { hasText: "Georreferencia NO validada (Sin declarar): se muestran coordenadas locales." })).toHaveCount(1);
  await expect(page.locator('#mensajes-tabla tr[data-nivel="info"] svg')).not.toHaveCount(0);
  await expect(page.locator('#mensajes-tabla tr[data-nivel="info"] td').nth(1)).toContainText("Información");
  await expect(page.locator("#mensajes-conteo")).toHaveText(/^2 de 2 mensajes$/);
  await page.locator("#mensajes-filtro").selectOption("aviso");
  await expect(page.locator("#mensajes-conteo")).toHaveText("1 de 2 mensajes");
  await page.locator("#mensajes-filtro").selectOption("error");
  await expect(page.locator("#mensajes-conteo")).toHaveText("0 de 2 mensajes");
  expect(await page.locator("#mensajes-filtro option").allInnerTexts()).toEqual(["Todos", "Errores", "Advertencias", "Información"]);
});

test("D-12: Limpiar deja el texto exacto «Sin mensajes en esta sesión.» y el contador en 0", async ({ page }) => {
  await abrir(page);
  await abrirPanel(page);
  await page.locator("#mensajes-limpiar").click();
  await expect(page.locator("#mensajes-vacio")).toHaveText("Sin mensajes en esta sesión.");
  await expect(tab(page)).toHaveText("Mensajes (0)");
  await expect(page.locator("#mensajes-conteo")).toHaveText("0 de 0 mensajes");
});

test("D-12/R-5: «Mensajes (n)» cuenta todas las entradas; con errores sin leer lleva ícono de error, que se va al leerlos", async ({ page }) => {
  await abrir(page);
  await expect(tab(page)).toHaveText("Mensajes (2)");
  await expect(tab(page).locator("svg.pestana-icono-error")).toHaveCount(0);
  await page.evaluate(() => (window as any).__jej.registrarMensaje("error", "Prueba", "falla uno"));
  await page.evaluate(() => (window as any).__jej.registrarMensaje("info", "Prueba", "solo información"));
  await expect(tab(page)).toContainText("Mensajes (4)");
  await expect(tab(page).locator("svg.pestana-icono-error")).toHaveCount(1);
  await abrirPanel(page);
  await expect(tab(page)).toHaveText("Mensajes (4)");
  await expect(tab(page).locator("svg.pestana-icono-error")).toHaveCount(0);
  await expect(page.locator("#mensajes-conteo")).toHaveText("4 de 4 mensajes"); // n de la pestaña = filas con «Todos»
  expect(await page.locator("#mensajes-tabla tbody tr").count()).toBe(4);
  // con la pestaña a la vista un error nuevo se lee al instante
  await page.evaluate(() => (window as any).__jej.registrarMensaje("error", "Prueba", "falla dos"));
  await expect(tab(page)).toHaveText("Mensajes (5)");
});

test("R-5: en error de carga la pestaña cuenta la entrada de error (no dice (0)) y muestra el ícono", async ({ page }) => {
  await page.route("**/datos/scene-config-v1.json", (r) => r.fulfill({ status: 404, body: "no" }));
  await page.goto("/?linea=FX-L1&v=1");
  await expect(page.locator("#carga-error .carga-tarjeta")).toBeVisible();
  await expect(tab(page)).toContainText(/Mensajes \(1\)/);
  await expect(tab(page).locator("svg.pestana-icono-error")).toHaveCount(1);
  await page.locator("#carga-ver-mensajes").click();
  await page.locator("#mensajes-filtro").selectOption("todos");
  await expect(page.locator("#mensajes-tabla tbody tr")).toHaveCount(1);
});

test("D-12: la región aria-live anuncia errores y advertencias, no información, y nunca más de una vez por segundo", async ({ page }) => {
  await abrir(page);
  await page.waitForTimeout(1200);
  const vivo = page.locator("#mensajes-vivo");
  await expect(vivo).toHaveAttribute("aria-live", "polite");
  await page.evaluate(() => (window as any).__jej.registrarMensaje("info", "Prueba", "no se anuncia"));
  await page.waitForTimeout(1200);
  await expect(vivo).not.toContainText("no se anuncia");
  const t0 = await page.evaluate(
    () =>
      new Promise<number[]>((res) => {
        const el = document.getElementById("mensajes-vivo")!;
        const marcas: number[] = [];
        new MutationObserver(() => marcas.push(performance.now())).observe(el, { childList: true, characterData: true, subtree: true });
        for (let i = 0; i < 5; i++) (window as any).__jej.registrarMensaje("error", "Prueba", `ráfaga ${i}`);
        setTimeout(() => res(marcas), 2600);
      }),
  );
  expect(t0.length).toBeGreaterThanOrEqual(1);
  for (let i = 1; i < t0.length; i++) expect(t0[i] - t0[i - 1]).toBeGreaterThanOrEqual(900);
  await expect(vivo).toContainText("Error: ráfaga");
});

test("D-12: «Copiar mensajes» copia el texto visible y el panel pasa axe sin violaciones", async ({ page, context }) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await abrir(page);
  await abrirPanel(page);
  await page.locator("#mensajes-filtro").selectOption("aviso");
  await page.locator("#mensajes-copiar").click();
  const copiado = await page.evaluate(() => navigator.clipboard.readText());
  expect(copiado).toMatch(/^\d{2}:\d{2}:\d{2} · Advertencia · Georreferencia · Georreferencia NO validada/);
  expect(copiado.split("\n")).toHaveLength(1);
  const r = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"]).exclude("#lienzo").exclude("#viewcube").analyze();
  expect(r.violations.map((v) => v.id)).toEqual([]);
});

// T1 (7f): cabecera del dock inferior sin cortes con el ícono de error, a 1280×800-200 (640×400, dsf 2) y a 640×400 con raíz de 24 px
for (const raiz of [null, 24] as const) {
  test.describe(`T1 (7f) cabecera #dock-inf-cab a 640×400 dsf 2${raiz ? ` con raíz ${raiz}` : ""}`, () => {
    test.use({ viewport: { width: 640, height: 400 }, deviceScaleFactor: 2 });
    test("alternar y pestañas sin cortar y dentro de la cabecera", async ({ page }) => {
      await page.route("**/datos/scene-config-v1.json", (r) => r.fulfill({ status: 404, body: "no" }));
      await page.goto("/?linea=FX-L1&v=1");
      await expect(page.locator("#carga-error .carga-tarjeta")).toBeVisible();
      await expect(tab(page).locator("svg.pestana-icono-error")).toHaveCount(1);
      if (raiz) {
        await page.evaluate((px) => (document.documentElement.style.fontSize = `${px}px`), raiz);
        await page.waitForTimeout(400);
      }
      const m = await medirCabecera(page);
      expect(m.length).toBeGreaterThanOrEqual(2);
      expect(m.filter((x) => x.cortado || !x.dentro)).toEqual([]);
    });
  });
}

// T1b (7f): degradación de la cabecera del dock inferior (orden: 1 «Panel inferior» solo ícono; 2 pestañas no activas al «⋯» desde el final, las de error al final; 3 activa y Comando intactos)
const cargarConErrorRaiz = async (page: Page, raiz: number | null) => {
  await page.route("**/datos/scene-config-v1.json", (r) => r.fulfill({ status: 404, body: "no" }));
  await page.goto("/?linea=FX-L1&v=1");
  await expect(page.locator("#carga-error .carga-tarjeta")).toBeVisible();
  await expect(tab(page).locator("svg.pestana-icono-error")).toHaveCount(1);
  if (raiz) {
    await page.evaluate((px) => (document.documentElement.style.fontSize = `${px}px`), raiz);
    await page.waitForTimeout(400);
  }
};
const cab = (page: Page) => page.locator("#dock-inf-cab");
const ocultas = (page: Page) => page.locator("#tabs-inf button.pestana[hidden]");
/** Nombres de los ítems del grupo «Más pestañas» del «⋯» inferior (abre y cierra el menú). */
const masPestanas = async (page: Page): Promise<string[]> => {
  await page.locator("#menu-inf").click();
  const nombres = await page.locator("#menu-dock-inf").evaluate((m) => {
    const out: string[] = [];
    let dentro = false;
    for (const h of m.children) {
      if (h.getAttribute("role") === "separator") dentro = h.getAttribute("aria-label") === "Más pestañas";
      else if (dentro) out.push((h.textContent ?? "").trim());
    }
    return out;
  });
  await page.keyboard.press("Escape");
  return nombres;
};
const anchoEntrada = (page: Page) => page.locator("#entrada-num").evaluate((e) => e.getBoundingClientRect().width / parseFloat(getComputedStyle(document.documentElement).fontSize));

/** Orden en que las pestañas pasan al «⋯» (las de error, al final): las ocultas deben ser un prefijo. */
const ORDEN_OCULTAR = ["resultados", "leyenda", "tabla"];
const esPrefijo = (ids: string[]) => ids.length > 0 && ids.length <= ORDEN_OCULTAR.length && ORDEN_OCULTAR.slice(0, ids.length).every((id) => ids.includes(id));
const idsOcultas = (page: Page) => ocultas(page).evaluateAll((es) => es.map((e) => e.id.replace("tab-", "")));
const hastaOcultarLeyenda = (page: Page) => angostarHasta(page, () => page.locator("#tab-leyenda").isHidden());

test.describe("T1b (7f) degradación de la cabecera inferior, dsf 2 (desde 640×400)", () => {
  test.use({ viewport: { width: 640, height: 400 }, deviceScaleFactor: 2 });

  // Historia: la ficha estimaba Leyenda oculta; una medición con solo la geometría la dejó visible con #entrada-num a 3,98 rem; el criterio de 4 rem prevaleció (decisión del coordinador) y Leyenda pasa al «⋯»
  test("a 640 con raíz 24: compacta; las pestañas ocultas son un prefijo de Resultados, Leyenda, Tabla; Mensajes visible; nada cortado", async ({ page }) => {
    await cargarConErrorRaiz(page, 24);
    await expect(cab(page)).toHaveAttribute("data-compacto", "");
    await expect(ocultas(page)).not.toHaveCount(0);
    const ids = await idsOcultas(page);
    expect(esPrefijo(ids), `ocultas: ${ids.join(", ")}`).toBe(true);
    await expect(tab(page)).toBeVisible();
    await expect(tab(page).locator("svg.pestana-icono-error")).toHaveCount(1);
    const m = await medirCabecera(page);
    expect(m.filter((x) => x.cortado || !x.dentro)).toEqual([]);
    expect(await anchoEntrada(page)).toBeGreaterThanOrEqual(4);
    // negativo: con Resultados visible y Leyenda oculta a la fuerza, las ocultas dejan de ser un prefijo
    const forzadas = await page.evaluate(() => {
      document.getElementById("tab-resultados")!.hidden = false;
      document.getElementById("tab-leyenda")!.hidden = true;
      return [...document.querySelectorAll("#tabs-inf button.pestana[hidden]")].map((e) => e.id.replace("tab-", ""));
    });
    expect(forzadas).toContain("leyenda");
    expect(esPrefijo(forzadas)).toBe(false);
  });

  test("(a) raíz 24, angostando hasta ocultar Leyenda: compacta; Tabla y Mensajes (con error) visibles; Leyenda y Resultados en el «⋯»; todo dentro y Comando >= 4 rem", async ({ page }) => {
    await cargarConErrorRaiz(page, 24);
    await hastaOcultarLeyenda(page);
    await expect(cab(page)).toHaveAttribute("data-compacto", "");
    for (const id of ["leyenda", "resultados"]) await expect(page.locator(`#tab-${id}`)).toBeHidden();
    for (const id of ["tabla", "mensajes"]) await expect(page.locator(`#tab-${id}`)).toBeVisible();
    await expect(tab(page).locator("svg.pestana-icono-error")).toHaveCount(1);
    expect((await masPestanas(page)).sort()).toEqual(["Leyenda", "Resultados"]);
    await expect(page.locator("#dock-inf-alternar .alternar-texto")).toBeHidden();
    await expect(page.locator("#dock-inf-alternar")).toHaveAttribute("aria-label", "Panel inferior");
    const m = await medirCabecera(page);
    expect(m.map((x) => x.id)).toEqual(expect.arrayContaining(["dock-inf-alternar", "linea-comandos", "entrada-num", "menu-inf", "tab-tabla", "tab-mensajes"]));
    expect(m.filter((x) => x.cortado || !x.dentro)).toEqual([]);
    expect(await anchoEntrada(page)).toBeGreaterThanOrEqual(4);
  });

  test("(b) raíz 24, angostando hasta ocultar Leyenda: elegir Leyenda desde el «⋯» la deja activa y visible y desplaza a la última no activa sin error (Tabla) al menú", async ({ page }) => {
    await cargarConErrorRaiz(page, 24);
    await hastaOcultarLeyenda(page);
    await page.locator("#menu-inf").click();
    await page.getByRole("menu").getByRole("menuitem", { name: "Leyenda" }).click();
    await expect(page.locator("#tab-leyenda")).toBeVisible();
    await expect(page.locator("#tab-leyenda")).toHaveAttribute("aria-selected", "true");
    await expect(page.locator("#tab-tabla")).toBeHidden();
    await expect(page.locator("#tab-mensajes")).toBeVisible();
    expect(await masPestanas(page)).toContain("Tabla");
    const m = await medirCabecera(page);
    expect(m.filter((x) => x.cortado || !x.dentro)).toEqual([]);
    expect(await anchoEntrada(page)).toBeGreaterThanOrEqual(4);
  });

  test("(c) volver de raíz 24 a 16: en 400 ms vuelven las pestañas ocultas (0 ocultas), #entrada-num >= 4 rem y sin errores de consola", async ({ page }) => {
    const consola: string[] = [];
    page.on("console", (c) => c.type() === "error" && consola.push(c.text()));
    page.on("pageerror", (e) => consola.push(`pageerror: ${e.message}`));
    await page.addInitScript(() => window.addEventListener("error", (e) => console.error(`window.error: ${e.message}`)));
    await cargarConErrorRaiz(page, 24);
    await expect(cab(page)).toHaveAttribute("data-compacto", "");
    await expect(ocultas(page)).not.toHaveCount(0);
    await page.evaluate(() => (document.documentElement.style.fontSize = "16px"));
    await page.waitForTimeout(400);
    await expect(ocultas(page)).toHaveCount(0); // A1: a raíz 16 puede seguir compacta (el campo Comando prevalece), pero no quedan pestañas en el «⋯»
    expect(await anchoEntrada(page)).toBeGreaterThanOrEqual(4);
    expect(consola.filter((t) => !/scene-config|404|Failed to load resource/i.test(t))).toEqual([]);
    expect(consola.some((t) => /ResizeObserver loop/i.test(t))).toBe(false);
  });

  test("(d) raíz 24 compacta: axe sin violaciones", async ({ page }) => {
    await cargarConErrorRaiz(page, 24);
    await expect(cab(page)).toHaveAttribute("data-compacto", "");
    const r = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"]).exclude("#lienzo").exclude("#viewcube").analyze();
    expect(r.violations.map((v) => v.id)).toEqual([]);
  });

  test("N1 (negativo): sin compactar ni ocultar a raíz 24 la cabecera SÍ se sale del rect (la prueba prueba algo)", async ({ page }) => {
    await cargarConErrorRaiz(page, 24);
    const fuera = await page.evaluate(() => {
      const c = document.getElementById("dock-inf-cab")!;
      c.removeAttribute("data-compacto");
      for (const b of document.querySelectorAll<HTMLButtonElement>("#tabs-inf button.pestana")) b.hidden = false;
      const r = c.getBoundingClientRect();
      const els = [document.getElementById("dock-inf-alternar")!, document.getElementById("linea-comandos")!, document.getElementById("entrada-num")!, document.getElementById("menu-inf")!, ...document.querySelectorAll<HTMLElement>("#tabs-inf button.pestana")];
      return els.filter((e) => {
        const b = e.getBoundingClientRect();
        return b.left < r.left - 0.5 || b.right > r.right + 0.5 || e.scrollWidth > e.clientWidth + 1;
      }).length;
    });
    expect(fuera).toBeGreaterThan(0);
  });

  test("N2a (negativo): a raíz 16 con error de carga puede haber data-compacto, pero 0 pestañas ocultas y #entrada-num >= 4 rem", async ({ page }) => {
    await cargarConErrorRaiz(page, null);
    await expect(ocultas(page)).toHaveCount(0);
    expect(await anchoEntrada(page)).toBeGreaterThanOrEqual(4);
    const m = await medirCabecera(page);
    expect(m.filter((x) => x.cortado || !x.dentro)).toEqual([]);
  });
});

test.describe("T1b (7f) N2b: a 1024×768 con error de carga no se degrada nada", () => {
  test.use({ viewport: { width: 1024, height: 768 }, deviceScaleFactor: 1 });
  test("sin data-compacto y sin pestañas ocultas", async ({ page }) => {
    await cargarConErrorRaiz(page, null);
    await expect(cab(page)).not.toHaveAttribute("data-compacto", /.*/);
    await expect(ocultas(page)).toHaveCount(0);
  });
});

// T1 (7e): pestaña «Mensajes (1)» con ícono de error, en los 6 estados «error-carga» (2 temas × 3 configuraciones de las capturas tipo)
const CONFIGS_T1 = [
  { id: "1920x1080", viewport: { width: 1920, height: 1080 }, dsf: 1 },
  { id: "1024x768", viewport: { width: 1024, height: 768 }, dsf: 1 },
  { id: "1280x800-200", viewport: { width: 640, height: 400 }, dsf: 2 },
] as const;

const medirPestana = (page: Page) =>
  page.evaluate(() => {
    const b = document.getElementById("tab-mensajes")!;
    const tabla = document.getElementById("tab-tabla")!;
    const t = b.querySelector<HTMLElement>(".pestana-texto")!;
    const ic = b.querySelector("svg.pestana-icono-error")!.getBoundingClientRect();
    const rt = t.getBoundingClientRect();
    const cy = ic.top + ic.height / 2;
    return {
      iconoEnLineaDelTexto: cy >= rt.top && cy <= rt.bottom,
      dAlto: Math.abs(b.getBoundingClientRect().height - tabla.getBoundingClientRect().height),
      sinCortar: t.scrollHeight <= t.clientHeight + 1 && t.scrollWidth <= t.clientWidth + 1,
      nombre: b.getAttribute("aria-label"),
    };
  });

// T1 (7f): el ícono queda pegado al texto (separación entre 0 y el column-gap calculado + 1 px) y la pestaña solo crece lo que ocupa el ícono + el gap
const medirSeparacion = (page: Page) =>
  page.evaluate(() => {
    const b = document.getElementById("tab-mensajes")!;
    const t = b.querySelector<HTMLElement>(".pestana-texto")!;
    const svg = b.querySelector("svg.pestana-icono-error")!;
    const ic = svg.getBoundingClientRect();
    const gap = parseFloat(getComputedStyle(b).columnGap) || 0;
    const conIcono = b.getBoundingClientRect().width;
    const sep = t.getBoundingClientRect().left - ic.right;
    // misma etiqueta sin ícono: se mide quitando el svg del DOM (la pestaña vuelve a la rejilla sin ícono)
    const marcador = document.createComment("ic");
    svg.replaceWith(marcador);
    const sinIcono = b.getBoundingClientRect().width;
    marcador.replaceWith(svg);
    return { sep, gap, crece: conIcono - sinIcono, icAncho: ic.width };
  });

// T1 (7f): la cabecera del dock inferior no corta nada (alternar y cada pestaña: scrollWidth <= clientWidth+1 y rect dentro de #dock-inf-cab)
const medirCabecera = (page: Page) =>
  page.evaluate(() => {
    const cab = document.getElementById("dock-inf-cab")!.getBoundingClientRect();
    const elementos = [
      document.getElementById("dock-inf-alternar")!,
      document.getElementById("linea-comandos")!,
      document.getElementById("entrada-num")!,
      document.getElementById("menu-inf")!,
      ...document.querySelectorAll<HTMLElement>("#dock-inf-cab button.pestana"),
    ].filter((e) => e.getClientRects().length > 0);
    return elementos.map((e) => {
      const r = e.getBoundingClientRect();
      return { id: e.id, cortado: e.scrollWidth > e.clientWidth + 1, dentro: r.left >= cab.left - 0.5 && r.right <= cab.right + 0.5 && r.top >= cab.top - 0.5 && r.bottom <= cab.bottom + 0.5 };
    });
  });

for (const esquema of ["light", "dark"] as const) {
  for (const cfg of CONFIGS_T1) {
    test.describe(`T1 error-carga (${esquema}, ${cfg.id})`, () => {
      test.use({ colorScheme: esquema, viewport: cfg.viewport, deviceScaleFactor: cfg.dsf });
      const cargarConError = async (page: Page) => {
        await page.route("**/datos/scene-config-v1.json", (r) => r.fulfill({ status: 404, body: "no" }));
        await page.goto("/?linea=FX-L1&v=1");
        await expect(page.locator("#carga-error .carga-tarjeta")).toBeVisible();
        await expect(tab(page).locator("svg.pestana-icono-error")).toHaveCount(1);
      };
      test("T1: ícono y texto en una línea, alto = «Tabla» ±1 px, texto sin cortar y nombre accesible", async ({ page }) => {
        await cargarConError(page);
        const m = await medirPestana(page);
        expect(m.iconoEnLineaDelTexto).toBe(true);
        expect(m.dAlto).toBeLessThanOrEqual(1);
        expect(m.sinCortar).toBe(true);
        expect(m.nombre).toBe("Mensajes (1), con errores sin leer");
        await expect(page.getByRole("tab", { name: "Mensajes (1), con errores sin leer" })).toHaveCount(1);
      });
      test("T1 (7f): ícono pegado al texto y la pestaña solo crece ícono + gap", async ({ page }) => {
        await cargarConError(page);
        const m = await medirSeparacion(page);
        expect(m.sep).toBeGreaterThanOrEqual(0);
        expect(m.sep).toBeLessThanOrEqual(m.gap + 1);
        expect(m.crece).toBeLessThanOrEqual(m.icAncho + m.gap + 1);
      });
      test("T1 (7f) negativo: con ::after{grid-column:1 / -1} la separación o el crecimiento fallan", async ({ page }) => {
        await cargarConError(page);
        await page.addStyleTag({ content: "button.pestana::after, button.pestana:has(> .pestana-icono-error)::after { grid-column: 1 / -1 !important; }" });
        const m = await medirSeparacion(page);
        expect(m.sep <= m.gap + 1 && m.crece <= m.icAncho + m.gap + 1).toBe(false);
      });
      test("T1 negativo: con flex-direction:column la medición falla", async ({ page }) => {
        await cargarConError(page);
        await page.addStyleTag({ content: "button.pestana { display: inline-flex !important; flex-direction: column !important; }" });
        const m = await medirPestana(page);
        expect(m.iconoEnLineaDelTexto && m.dAlto <= 1 && m.sinCortar).toBe(false);
      });
    });
  }
}
