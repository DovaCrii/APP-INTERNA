// E2E del encargo 27 (ficha docs/ux/FICHA_E27_ESTADOS_GESTION.md): fondo calculado por nivel de estado, tarjetas de cifras en Control
// y forced-colors, con control negativo. Es emulación de Chrome (no lector de pantalla ni alto contraste real); no prueba cumplimiento de WCAG.
import { expect, test, type Page } from "@playwright/test";
import { desborde, paresNoTexto, razon } from "./medidas";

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

test("E27 forced-colors: tarjetas con borde CanvasText, «sin dato» visible y franja en borde doble", async ({ page }) => {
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
  await page.screenshot({ path: `${CARPETA}/e27-1280x800-forced-colors-control.png`, fullPage: true });

  await entrar(page, `${ORIGEN}?pestana=resumen`);
  await expect(page.locator(".estado--sin-dato .palabra").first()).toBeVisible();
  const franja = await page.locator(".tabla-region .estado.no-verificado").first().evaluate((e) => getComputedStyle(e).borderLeftStyle);
  expect(franja).toBe("double");
});
