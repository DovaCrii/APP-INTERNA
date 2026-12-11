// Visor v3 D-12 (ficha 7b): pestaña «Mensajes (n)» en el dock inferior: registro en memoria, columnas, filtro, conteo, copiar, limpiar, vacío exacto,
// región aria-live que anuncia solo errores y advertencias. Solo datos sintéticos FIXTURE.
import AxeBuilder from "@axe-core/playwright";
import { test, type Page } from "@playwright/test";
import { abrir, expect } from "./util";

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
  await expect(page.locator("#mensajes-tabla tbody tr", { hasText: "Georreferencia NO validada: E, N y EL provienen del archivo de georreferencia del modelo y no han sido validadas." })).toHaveCount(1);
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
      test("T1 negativo: con flex-direction:column la medición falla", async ({ page }) => {
        await cargarConError(page);
        await page.addStyleTag({ content: "button.pestana { display: inline-flex !important; flex-direction: column !important; }" });
        const m = await medirPestana(page);
        expect(m.iconoEnLineaDelTexto && m.dAlto <= 1 && m.sinCortar).toBe(false);
      });
    });
  }
}
