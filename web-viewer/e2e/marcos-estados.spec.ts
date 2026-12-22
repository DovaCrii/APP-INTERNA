// E24b T3-T5: segmento «Marco», insignia y popover de los seis estados, y coordenadas según el permiso.
import { readFileSync } from "node:fs";
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import { aplicarVinculo } from "../src/app/vinculo";
import { formatoEsCL } from "../src/ui/formato";
import { abrir, abrirEstado, aPantalla, clicEn, tecla } from "./util";
import { tab } from "./util-v2";

const ESTADOS: Array<[string, string, string, string, string]> = [
  ["PENDIENTE_DECLARAR", "Sin declarar", "No", "No", "No"],
  ["SIN_GEOREFERENCIA", "Sin georreferencia", "No", "No", "No"],
  ["LOCAL_DECLARADO", "Local declarado", "No", "No", "No"],
  ["VINCULADO", "Vinculado", "Sí, sin validar", "No", "No"],
  ["EPSG_DECLARADO", "EPSG declarado", "Sí, sin validar", "No", "No"],
  ["EPSG_VALIDADO", "Georreferencia validada", "Sí", "Sí", "Sí"],
];

for (const [estado, etiqueta, abs, sig, mandante] of ESTADOS) {
  test(`${estado}: insignia, popover, permisos, Escape y foco`, async ({ page }) => {
    const m = await abrirEstado(page, estado);
    const b = page.locator("#estado-georef");
    await expect(b).toHaveText(new RegExp(etiqueta));
    if (estado !== "EPSG_VALIDADO") await expect(b).toHaveAttribute("aria-label", `${etiqueta}. Georreferencia NO validada`);
    await b.click();
    const d = page.getByRole("dialog", { name: etiqueta });
    await expect(d).toBeVisible();
    await expect(d.getByText("Georreferencia NO validada", { exact: true })).toHaveCount(estado === "EPSG_VALIDADO" ? 0 : 1);
    await expect(d.locator(".permisos dd")).toHaveText([abs, sig, mandante]);
    await expect(d.getByText("no una transformación geodésica rigurosa")).toHaveCount(estado === "VINCULADO" ? 1 : 0);
    await page.keyboard.press("Escape");
    await expect(d).toHaveCount(0);
    await expect(b).toBeFocused();
    expect(m.errores).toEqual([]);
  });

  for (const esquema of ["light", "dark"] as const)
    for (const [w, h, raiz] of [[1280, 800, 16], [640, 400, 24]] as const)
      test(`${estado}: axe ${esquema} ${w}x${h} raíz ${raiz}`, async ({ page }) => {
        await page.emulateMedia({ colorScheme: esquema });
        await page.setViewportSize({ width: w, height: h });
        await abrirEstado(page, estado);
        await page.evaluate((px) => (document.documentElement.style.fontSize = `${px}px`), raiz);
        await page.waitForTimeout(400);
        await page.locator("#estado-georef").click();
        expect((await page.locator("#popover-georef").boundingBox())!.y, "el popover no se sale por arriba").toBeGreaterThanOrEqual(0);
        await expect(page.getByRole("button", { name: "Cerrar", exact: true })).toBeInViewport({ ratio: 1 });
        const r = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"]).exclude("#lienzo").exclude("#viewcube").analyze();
        expect(r.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(" | ")}`)).toEqual([]);
      });
}

const MED = JSON.parse(readFileSync(new URL("../../contracts/fixtures/visor_fx/esperado_medicion_fx.json", import.meta.url), "utf-8"));
/** Todo el texto del documento, incluidos paneles ocultos y el valor de campos. */
const todoElTexto = (page: Page) => page.evaluate(() => [document.body.textContent ?? "", ...[...document.querySelectorAll<HTMLInputElement | HTMLTextAreaElement>("input, textarea")].map((e) => e.value)].join("\n"));

for (const estado of ["PENDIENTE_DECLARAR", "SIN_GEOREFERENCIA", "LOCAL_DECLARADO"]) {
  test(`${estado}: sin E ni N en barra, propiedades, sección, medición, boceto ni mensajes`, async ({ page }) => {
    await abrirEstado(page, estado);
    const limpio = async (donde: string) => {
      const t = await todoElTexto(page);
      expect(t, donde).not.toMatch(/\bE -?\d/);
      expect(t, donde).not.toMatch(/\bN -?\d/);
    };
    await tecla(page, "m");
    await clicEn(page, MED.a_m);
    await clicEn(page, MED.b_m);
    await expect(page.locator("#estado-coord")).toContainText("Local · x");
    await tab(page, "Medición").click();
    await expect(page.locator("textarea")).toHaveValue(/x\/y\/z locales en m/);
    await limpio("medición");
    await page.keyboard.press("Escape");
    await page.evaluate(() => (window as any).__jej.seleccionar(["FX-L1-S01"]));
    await tab(page, "Propiedades").click();
    await expect(page.locator("#propiedades")).toContainText("x local");
    await limpio("propiedades");
    await tab(page, "Corte").click();
    await expect(page.locator("body")).toContainText("Caja de sección (x/y/z locales, m)");
    await limpio("corte");
    await page.evaluate(() => (window as any).__jej.ejecutar("abrir-leyenda"));
    await limpio("leyenda y mensajes");
    await tecla(page, "d");
    await page.evaluate(() => {
      const j = (window as any).__jej;
      j.fijarCursorBoceto([300001, 6000002, 100]);
      j.aplicarEntrada("@1 2 3");
    });
    await limpio("boceto");
    const boceto = await page.evaluate(() => (window as any).__jej.boceto());
    expect([boceto.camara.marco, boceto.coordenadas, boceto._jej.estado_georreferencia]).toEqual(["LOCAL_M", "Local [x, y, z] en m", estado]);
  });
}

const V = JSON.parse(readFileSync(new URL("../test/datos/vinculo_kernel.json", import.meta.url), "utf-8"));
const VERTICE = [300000, 6000000, 100];

/** Cursor sobre el vértice conocido y copia desde la barra (con teclado, sin mover el puntero del lienzo). */
async function barraYCopia(page: Page) {
  const s = await aPantalla(page, VERTICE);
  await page.mouse.move(s.x - 3, s.y + 2);
  await page.mouse.move(s.x, s.y);
  await expect(page.locator("#estado-coord")).toContainText(" m");
  const barra = (await page.locator("#estado-coord").textContent())!;
  await page.locator("#estado-copiar").focus();
  await page.keyboard.press("Enter");
  return { barra, copia: await page.evaluate(() => navigator.clipboard.readText()) };
}

test("VINCULADO: barra, copia y medición muestran el vértice conocido en el marco de destino", async ({ page, context }) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await abrirEstado(page, "VINCULADO");
  const c = V.casos[0].compuesto;
  const esperado = [c.e0_m, c.n0_m, c.h0_m] as number[];
  const { barra, copia } = await barraYCopia(page);
  for (const v of esperado) expect(barra).toContain(formatoEsCL(v, 3));
  expect(barra).toContain("(sin validar)");
  expect(copia).toBe(esperado.map((v) => v.toFixed(3)).join(" "));
  await tecla(page, "m");
  await clicEn(page, MED.a_m);
  await clicEn(page, MED.b_m);
  await tab(page, "Medición").click();
  const texto = await page.locator("#med-texto").inputValue();
  const puntos = [...texto.matchAll(/[AB]=\(E (-?[\d.]+), N (-?[\d.]+), EL (-?[\d.]+)\)/g)].map((m) => m.slice(1).map(Number));
  expect(puntos).toHaveLength(2);
  [MED.a_m, MED.b_m].forEach((p, i) => aplicarVinculo(V.parametros, p).forEach((v, k) => expect(Math.abs(puntos[i][k] - v)).toBeLessThanOrEqual(0.001)));
  await page.locator("#med-copiar").click();
  await expect(page.locator("#med-estado")).toContainText("Copiadas 1 mediciones");
  expect((await page.evaluate(() => navigator.clipboard.readText())).replace(/\r\n/g, "\n")).toBe(texto);
});

test("control negativo: en EPSG_DECLARADO el mismo vértice no se transforma", async ({ page, context }) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await abrirEstado(page, "EPSG_DECLARADO");
  expect((await barraYCopia(page)).copia).toBe("300000.000 6000000.000 100.000");
});

test("datos por defecto: marco único activo y el otro sin vínculo, deshabilitado", async ({ page }) => {
  await abrir(page);
  const b = page.locator("#estado-marco button");
  await b.click();
  const validado = page.getByRole("menuitem", { name: /FX-MARCO-6/ }).or(page.getByRole("menuitemradio", { name: /FX-MARCO-6/ })).or(page.getByRole("menuitemcheckbox", { name: /FX-MARCO-6/ }));
  await expect(validado).toHaveAttribute("aria-disabled", "true");
});

test("VINCULADO: se elige el marco de destino solo con teclado, vuelve el foco y no se pide otro GLB", async ({ page }) => {
  await abrirEstado(page, "VINCULADO");
  const glb: string[] = [];
  page.on("request", (r) => r.url().endsWith(".glb") && glb.push(r.url()));
  const b = page.locator("#estado-marco button");
  await b.focus();
  await page.keyboard.press("Enter");
  await page.keyboard.press("ArrowDown");
  await page.keyboard.press("Enter");
  await expect(b).toBeFocused();
  await expect(page.locator("#estado-marco")).not.toContainText("FX-MARCO-4");
  await expect(page.locator("#estado-georef")).toHaveText(/Vinculado/);
  expect(glb).toEqual([]);
});

test("sin paquete.json: carga igual y dice «Sin declarar»", async ({ page }) => {
  await page.route("**/datos/paquete.json", (r) => r.fulfill({ status: 404, body: "no" }));
  await abrir(page);
  await expect(page.locator("#estado-georef")).toHaveText(/Sin declarar/);
  await expect(page.locator("#estado-marco")).toContainText("sin dato");
});
