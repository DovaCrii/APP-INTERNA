// Marca en el ingreso (ADR 0050, enmienda de ingreso), sin sesión, contra el servidor FIXTURE.
// No necesita paquetes.
import { expect, test, type Page } from "@playwright/test";

const LOGO = 690 / 214; // proporción del SVG de SOFOS

/** Abre /ingresar/ anotando errores de consola y de CSP. */
async function abrir(page: Page, ancho: number, alto: number): Promise<string[]> {
  const errores: string[] = [];
  page.on("pageerror", (e) => errores.push(e.message));
  page.on("console", (m) => void (m.type() === "error" && errores.push(m.text())));
  await page.addInitScript(() => {
    const w = window as any;
    w.__csp = [];
    addEventListener("securitypolicyviolation", (e) => w.__csp.push(`${e.violatedDirective} ${e.blockedURI}`));
  });
  await page.setViewportSize({ width: ancho, height: alto });
  await page.goto("/ingresar/", { waitUntil: "load" });
  // el panel entra desplazándose 6 px: medir cuando ya está quieto
  await page.evaluate(() => Promise.all(document.getAnimations().map((x) => x.finished)));
  return errores;
}

const caja = async (page: Page, selector: string) => (await page.locator(selector).first().boundingBox())!;

for (const [ancho, alto, conNombre] of [[1440, 900, true], [1024, 768, false], [390, 844, false], [320, 640, false]] as const) {
  test(`ingreso a ${ancho}×${alto}: marca, orden, ilustración y sin desborde`, async ({ page }) => {
    const errores = await abrir(page, ancho, alto);
    await expect(page.locator(".arte-nombre")).toBeVisible({ visible: conNombre });

    for (const sel of [".marca img", ".area img"]) {
      expect(await page.locator(sel).evaluate((i: HTMLImageElement) => i.complete && i.naturalWidth > 0), sel).toBe(true);
    }
    const ld = await caja(page, ".area img");
    expect([ld.width, ld.height]).toEqual([32, 32]);

    const logo = await caja(page, ".marca img");
    expect(Math.abs(logo.width / logo.height / LOGO - 1), "proporción del logo").toBeLessThanOrEqual(0.01);
    const panel = await caja(page, ".tarjeta");
    const viewer = await caja(page, ".marca b");
    expect(viewer.x).toBeGreaterThanOrEqual(panel.x);
    expect(viewer.x + viewer.width).toBeLessThanOrEqual(panel.x + panel.width);

    // «Viewer» apoyado en la base de las letras SOFOS (y = 154 de 214 en el SVG)
    const base = await page.locator(".marca b").evaluate((b) => {
      const marca = document.createElement("span");
      marca.style.display = "inline-block";
      b.append(marca);
      const y = marca.getBoundingClientRect().bottom;
      marca.remove();
      return y;
    });
    expect(Math.abs(base - (logo.y + (logo.height * 154) / 214)), "línea base de «Viewer»").toBeLessThanOrEqual(1);

    const orden: number[] = [];
    for (const sel of [".marca", ".tarjeta h1", ".tarjeta input:not([type=hidden])", ".tarjeta button[type=submit]", ".area"]) {
      orden.push((await caja(page, sel)).y);
    }
    expect(orden).toEqual([...orden].sort((a, b) => a - b));

    // esquinas como fondo del panel, no como elementos que se desplazan con el contenido
    const esquinas = await page.locator(".tarjeta").evaluate((t) => [getComputedStyle(t, "::after").content, getComputedStyle(t).backgroundImage]);
    expect(esquinas[0]).toBe("none");
    expect(esquinas[1].split("linear-gradient(").length - 1).toBe(4);

    expect(await page.locator("#ingreso").evaluate((e) => e.scrollWidth - e.clientWidth)).toBeLessThanOrEqual(0);
    expect(errores).toEqual([]);
    expect(await page.evaluate(() => (window as any).__csp as string[])).toEqual([]);
  });
}

for (const [ancho, alto] of [[1280, 720], [1366, 650]] as const) {
  test(`ingreso con error a ${ancho}×${alto}: el panel cabe sin desplazarse`, async ({ page }) => {
    await abrir(page, ancho, alto);
    // usuario distinto en cada corrida: repetir fallos con el mismo lo bloquea y cambia el aviso
    await page.locator("#us").fill(`fx-nadie-${ancho}-${Date.now()}`);
    await page.locator("#cl").fill("clave-equivocada-FIXTURE");
    await page.getByRole("button", { name: "Ingresar" }).click();
    await expect(page.locator(".tarjeta .error")).toBeVisible();
    expect(await page.locator(".tarjeta").evaluate((e) => e.scrollHeight - e.clientHeight)).toBeLessThanOrEqual(0);
  });
}
