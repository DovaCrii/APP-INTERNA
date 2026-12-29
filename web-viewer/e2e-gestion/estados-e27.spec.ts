// E2E del encargo 27 (ficha docs/ux/FICHA_E27_ESTADOS_GESTION.md): fondo calculado por nivel de estado, tarjetas de cifras en Control
// y forced-colors, con control negativo. Es emulación de Chrome (no lector de pantalla ni alto contraste real); no prueba cumplimiento de WCAG.
import { expect, test, type Page } from "@playwright/test";
import { desborde, paresNoTexto, razon } from "./medidas";

// Este archivo usa addStyleTag y una imagen data: propia, que la CSP bloquearía. La CSP real se exige en `e2e-prod`.
test.use({ bypassCSP: true });

const ORIGEN = "/proyectos/FX-P1/topografia/2/"; // «Nube FX patio norte»: vinculado, 4 puntos, derivados en 4 estados
const CARPETA = "capturas/gestion";
const FONDOS: Record<string, string> = {
  error: "--error-bg",
  advertencia: "--aviso-bg",
  correcto: "--ok-bg",
  informacion: "--info-bg",
  fixture: "--surface",
  "sin-dato": "--surface-2",
};

async function entrar(page: Page, ruta: string) {
  await page.goto(`/_e2e/login/fx-topografo/?next=${encodeURIComponent(ruta)}`);
  await expect(page.locator("main#contenido")).toBeVisible();
}

/** Por cada estado visible: su nivel, su fondo calculado y el borde. */
function medirEstados(page: Page) {
  return page.evaluate((fondos) => {
    const resolver = (propiedad: "backgroundColor" | "color", valor: string) => {
      const s = document.createElement("span");
      s.style[propiedad] = valor;
      document.body.append(s);
      const c = getComputedStyle(s)[propiedad];
      s.remove();
      return c;
    };
    return [...document.querySelectorAll<HTMLElement>(".estado")]
      .filter((e) => e.getClientRects().length > 0)
      .map((e) => {
        const nivel = e.dataset.nivel!;
        const s = getComputedStyle(e);
        return {
          nivel,
          fondo: s.backgroundColor,
          esperado: resolver("backgroundColor", `var(${fondos[nivel]})`),
          borde: s.borderTopStyle,
          bordeColor: s.borderTopColor,
          fuerte: resolver("color", "var(--border-strong)"),
          peso: s.fontWeight,
          color: s.color,
          atenuado: resolver("color", "var(--text-muted)"),
        };
      });
  }, FONDOS);
}

for (const esquema of ["light", "dark"] as const) {
  test(`E27 ${esquema}: cada nivel de estado pinta su fondo y «sin dato» es neutro y discontinuo`, async ({ page }) => {
    await page.emulateMedia({ colorScheme: esquema });
    const vistos = new Set<string>();
    for (const pestana of ["resumen", "derivados"]) {
      await entrar(page, `${ORIGEN}?pestana=${pestana}`);
      for (const e of await medirEstados(page)) {
        vistos.add(e.nivel);
        expect(e.fondo, `${pestana} ${e.nivel}`).toBe(e.esperado);
        if (e.nivel === "sin-dato") {
          expect(e.borde).toBe("dashed");
          expect(e.bordeColor).toBe(e.fuerte);
          expect(e.peso).toBe("400");
          expect(e.color).toBe(e.atenuado);
        }
      }
    }
    expect([...vistos].sort()).toEqual(Object.keys(FONDOS).sort());
  });
}

for (const [ancho, filas] of [
  [360, 4],
  [1280, 2],
] as const) {
  for (const esquema of ["light", "dark"] as const) {
    test(`E27 ${ancho} ${esquema}: 7 tarjetas antes de la tabla en ${filas} filas, sin desborde`, async ({ page }) => {
      await page.setViewportSize({ width: ancho, height: 800 });
      await page.emulateMedia({ colorScheme: esquema });
      await entrar(page, `${ORIGEN}?pestana=control`);
      const m = await page.evaluate(() => {
        const tarjetas = [...document.querySelectorAll(".cifras > dl > div")];
        const tabla = document.querySelector("table")!.getBoundingClientRect();
        const cajas = tarjetas.map((t) => t.getBoundingClientRect());
        const s = getComputedStyle(tarjetas[0]);
        return {
          n: tarjetas.length,
          filas: new Set(cajas.map((c) => Math.round(c.top))).size,
          antes: cajas.every((c) => c.bottom <= tabla.top),
          primeraDoble: cajas[0].width / cajas[1].width,
          sombra: s.boxShadow,
          // ninguna cifra ni texto se sale de su tarjeta
          salidas: tarjetas.filter((t) => t.scrollWidth > t.clientWidth).map((t) => t.querySelector("dt")!.textContent),
        };
      });
      expect(m.n).toBe(7);
      expect(m.filas).toBe(filas);
      expect(m.antes).toBe(true);
      expect(m.primeraDoble).toBeGreaterThan(1.9);
      expect(m.sombra).toBe("none");
      expect(m.salidas).toEqual([]);
      const d = await desborde(page);
      expect(d.scrollWidth).toBeLessThanOrEqual(d.innerWidth);
    });
  }
}

test("E27 negativo: con la abreviada `background` en un estado con franja, la detección de franja falla", async ({ page }) => {
  await entrar(page, `${ORIGEN}?pestana=resumen`);
  const franjas = () =>
    page.evaluate(() =>
      [...document.querySelectorAll(".estado.no-verificado")]
        .filter((e) => !e.parentElement!.closest(".no-verificado"))
        .map((e) => getComputedStyle(e).backgroundImage.includes("repeating-linear-gradient")),
    );
  const antes = await franjas();
  expect(antes.length).toBeGreaterThanOrEqual(1);
  expect(antes.every(Boolean)).toBe(true);
  const propias = (await paresNoTexto(page)).filter((p) => p.que.startsWith("franja-propia span.estado"));
  expect(propias.length).toBeGreaterThanOrEqual(1);
  for (const p of propias) expect(razon(p.fg, p.bg), p.que).toBeGreaterThanOrEqual(3);

  await page.addStyleTag({ content: ".estado.no-verificado { background: var(--aviso-bg) !important; }" });
  const despues = await franjas();
  expect(despues.length).toBe(antes.length);
  expect(despues.some(Boolean)).toBe(false);
});

// --- revisión de diseño de Opus: la tabla de control del vínculo mantiene cada estado en una línea ----------------------
/** Alto de la fila FX-C1, separación entre las tarjetas y la tabla, y el estado con la región desplazada al final. */
function medirFila(page: Page) {
  return page.evaluate(() => {
    const region = document.querySelector<HTMLElement>(".tabla-region--una-linea")!;
    const fila = [...region.querySelectorAll("tbody tr")].find((f) => f.querySelector("th")!.textContent!.trim() === "FX-C1")!;
    region.scrollLeft = region.scrollWidth;
    const estado = fila.querySelector(".estado")!.getBoundingClientRect();
    const id = fila.querySelector("th")!.getBoundingClientRect();
    const caja = region.getBoundingClientRect();
    const tarjetas = document.querySelector(".cifras")!.getBoundingClientRect();
    fila.scrollIntoView({ block: "center" });
    const e2 = fila.querySelector(".estado")!.getBoundingClientRect();
    const y = e2.top + e2.height / 2;
    const libre = [e2.left + 3, e2.right - 3].every((x) => document.elementFromPoint(x, y)?.closest("tr") === fila && document.elementFromPoint(x, y)?.closest(".estado") != null);
    return {
      alto: fila.getBoundingClientRect().height,
      separacion: caja.top - tarjetas.bottom,
      completo: estado.right <= caja.right + 0.5 && estado.left >= caja.left - 0.5,
      sobreId: estado.left >= id.right - 0.5,
      libre,
      desborda: region.scrollWidth > region.clientWidth,
      densidad: document.documentElement.dataset.densidad ?? "compacta",
    };
  });
}

for (const ancho of [360, 1280] as const) {
  test(`E27 C1 ${ancho}: la fila FX-C1 mide ≤ 30 px, el estado se ve completo y hay 16 px entre tarjetas y tabla`, async ({ page }) => {
    await page.setViewportSize({ width: ancho, height: 800 });
    await entrar(page, `${ORIGEN}?pestana=control`);
    const m = await medirFila(page);
    expect(m.densidad).toBe("compacta");
    if (ancho === 360) expect(m.desborda, "la región debe desplazarse para que la medida pruebe algo").toBe(true);
    expect(m.alto).toBeLessThanOrEqual(30);
    expect(Math.abs(m.separacion - 16)).toBeLessThanOrEqual(1);
    expect(m.completo, "estado completo dentro de la región").toBe(true);
    expect(m.sobreId, "estado a la derecha de la columna ID").toBe(true);
    expect(m.libre, "nada tapa los extremos del estado").toBe(true);
    const d = await desborde(page);
    expect(d.scrollWidth).toBeLessThanOrEqual(d.innerWidth);
  });
}

test("E27 C1 negativo 360: si el estado puede partirse, la fila FX-C1 supera 30 px", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 800 });
  await entrar(page, `${ORIGEN}?pestana=control`);
  await page.addStyleTag({ content: ".tabla-region--una-linea .estado { flex-wrap: wrap !important; white-space: normal !important; }" });
  expect((await medirFila(page)).alto).toBeGreaterThan(30);
});

/** Color (rgb) del píxel (x, y) de un PNG, decodificado en la página. */
function pixel(page: Page, png: Buffer, x: number, y: number): Promise<string> {
  return page.evaluate(
    async ({ b64, x, y }) => {
      const img = new Image();
      img.src = `data:image/png;base64,${b64}`;
      await img.decode();
      const c = document.createElement("canvas");
      c.width = img.width;
      c.height = img.height;
      const g = c.getContext("2d")!;
      g.drawImage(img, 0, 0);
      const d = g.getImageData(x, y, 1, 1).data;
      return `rgb(${d[0]}, ${d[1]}, ${d[2]})`;
    },
    { b64: png.toString("base64"), x, y },
  );
}

/** Fondo calculado y punto de fondo (sin texto ni borde) de la cabecera y del estado correcto; colores de referencia resueltos. */
function medirFondos(page: Page) {
  return page.evaluate(() => {
    const resolver = (valor: string) => {
      const s = document.createElement("span");
      s.style.backgroundColor = valor;
      document.body.append(s);
      const c = getComputedStyle(s).backgroundColor;
      s.remove();
      return c;
    };
    const cab = document.querySelector(".cabecera")!;
    const est = document.querySelector(".cifras .estado--correcto")!;
    const c = cab.getBoundingClientRect();
    const e = est.getBoundingClientRect();
    return {
      forzado: matchMedia("(forced-colors: active)").matches,
      canvas: resolver("Canvas"),
      header: resolver("var(--header)"),
      ok: resolver("var(--ok-bg)"),
      cabecera: { x: Math.floor(c.left) + 3, y: Math.floor(c.top) + 3, fondo: getComputedStyle(cab).backgroundColor },
      estado: { x: Math.floor(e.left) + 4, y: Math.round(e.top + e.height / 2), fondo: getComputedStyle(est).backgroundColor },
    };
  });
}

test("E27 forced-colors: tarjetas con borde CanvasText, «sin dato» visible y franja en borde doble", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 1400 });
  await page.emulateMedia({ forcedColors: "active" });
  await entrar(page, `${ORIGEN}?pestana=control`);
  const m = await page.evaluate(() => {
    const s = document.createElement("span");
    s.style.color = "CanvasText";
    document.body.append(s);
    const texto = getComputedStyle(s).color;
    s.remove();
    return { texto, bordes: [...document.querySelectorAll(".cifras > dl > div")].map((e) => getComputedStyle(e).borderTopColor) };
  });
  expect(m.bordes.length).toBe(7);
  expect(m.bordes.every((b) => b === m.texto)).toBe(true);
  // sin fullPage: la captura de página completa no conserva la emulación de colores forzados
  const png = await page.screenshot({ path: `${CARPETA}/e27-1280x1400-forced-colors-control.png` });
  const f = await medirFondos(page);
  expect(f.forzado).toBe(true);
  expect(f.cabecera.fondo, "fondo calculado de la cabecera").toBe(f.canvas);
  expect(await pixel(page, png, f.cabecera.x, f.cabecera.y), "fondo de la cabecera").toBe(f.canvas);
  expect(await pixel(page, png, f.estado.x, f.estado.y), "fondo del estado correcto").toBe(f.canvas);

  // negativo 1 (valor calculado): una exclusión en la cabecera se detecta; el píxel no la refleja en Chrome (informe 27)
  const estilo = await page.addStyleTag({ content: ".cabecera { forced-color-adjust: none !important; }" });
  expect((await medirFondos(page)).cabecera.fondo).not.toBe(f.canvas);
  await estilo.evaluate((e) => (e as HTMLStyleElement).remove());

  // negativo 2 (píxel): si la captura pierde la emulación, los mismos puntos muestran los colores del tema
  await page.emulateMedia({ forcedColors: "none" });
  await entrar(page, `${ORIGEN}?pestana=control`);
  const n = await medirFondos(page);
  expect(n.forzado).toBe(false);
  expect(n.header).not.toBe(n.canvas);
  expect(n.ok).not.toBe(n.canvas);
  const pngN = await page.screenshot();
  expect(await pixel(page, pngN, n.cabecera.x, n.cabecera.y), "negativo: cabecera").toBe(n.header);
  expect(await pixel(page, pngN, n.estado.x, n.estado.y), "negativo: estado correcto").toBe(n.ok);
  await page.emulateMedia({ forcedColors: "active" });

  await entrar(page, `${ORIGEN}?pestana=resumen`);
  await expect(page.locator(".estado--sin-dato .palabra").first()).toBeVisible();
  const franja = await page.locator(".tabla-region .estado.no-verificado").first().evaluate((e) => getComputedStyle(e).borderLeftStyle);
  expect(franja).toBe("double");
});

// --- encargo 28 (P1): sin máximo, «sin dato» no toma el tamaño de una cifra (DOM alterado en la prueba) ----------------------
test("E28 P1: en las cifras, «sin dato» mide 14 px y peso 400; una cifra real sigue en 24 px y 600", async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 800 });
  await entrar(page, `${ORIGEN}?pestana=control`);
  const cifras = page.locator(".cifras dd.num");
  const estilo = (e: Element) => {
    const s = getComputedStyle(e);
    return `${s.fontSize} ${s.fontWeight}`;
  };
  await cifras.first().evaluate((e) => (e.innerHTML = '<span class="sin-dato">sin dato</span>'));
  expect(await cifras.first().locator(".sin-dato").evaluate(estilo)).toBe("14px 400");
  expect(await cifras.nth(1).evaluate(estilo)).toBe("24px 600"); // control negativo: la cifra real no cambia
});
