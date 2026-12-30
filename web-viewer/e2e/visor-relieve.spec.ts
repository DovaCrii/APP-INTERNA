// ADR 0051, ficha N1: criterios del relieve. Paquetes FIXTURE.
import { expect, test, type Page } from "@playwright/test";
import { A, B, servirPaquete, type Opciones } from "./util-paquete";

async function abrir(page: Page, opciones: Opciones = {}): Promise<void> {
  await servirPaquete(page, "NUBE", opciones);
  await page.goto("/visor.html?paquete=fx");
  await listo(page);
}
async function listo(page: Page): Promise<void> {
  await expect(page.locator("#visor")).toHaveAttribute("data-cargando", "false");
  await expect(page.locator("#estado")).toBeHidden();
}
/** El panel parte cerrado bajo 1440 px: se abre en «Nube» si hace falta. */
async function panelNube(page: Page): Promise<void> {
  if ((await page.locator("#riel-0").getAttribute("aria-pressed")) !== "true") await page.locator("#riel-0").click();
}
const relieve = async (page: Page, nombre: "No" | "Suave" | "Fuerte") => {
  await panelNube(page);
  await page.getByRole("group", { name: "Relieve" }).getByRole("button", { name: nombre, exact: true }).click();
};
const renders = (page: Page) => page.evaluate(() => (window as any).__visorDatos.esc.renders as number);
async function enReposo(page: Page, ms: number): Promise<number> {
  const antes = await renders(page);
  await page.waitForTimeout(ms);
  return (await renders(page)) - antes;
}
async function quieto(page: Page): Promise<void> {
  await listo(page);
  await expect.poll(() => enReposo(page, 500)).toBe(0);
}
async function pixel(page: Page, local: readonly number[]): Promise<[number, number]> {
  return page.evaluate((p) => {
    const v = (window as any).__visorDatos;
    const c = v.m.caja_local_m;
    const w = v.nav.pos.clone().set(...p.map((x: number, i: number) => x * 1000 - ((c.min[i] + c.max[i]) / 2) * 1000));
    w.project(v.esc.camara);
    const r = v.esc.canvas.getBoundingClientRect();
    return [r.left + ((w.x + 1) / 2) * r.width, r.top + ((1 - w.y) / 2) * r.height] as [number, number];
  }, [...local]);
}
/** Brillo de cada píxel de una ventana de `ancho` × `alto` centrada en el punto. */
async function brillo(page: Page, local: readonly number[], ancho: number, alto: number): Promise<number[]> {
  const [x, y] = await pixel(page, local);
  return page.evaluate(([px, py, w, h]) => {
    const v = (window as any).__visorDatos;
    const gl = v.esc.renderer.getContext();
    v.esc.renderAhora();
    const r = v.esc.canvas.getBoundingClientRect();
    const b = new Uint8Array(w * h * 4);
    gl.readPixels(Math.round(px - r.left - w / 2), Math.round(gl.drawingBufferHeight - (py - r.top) - h / 2), w, h, gl.RGBA, gl.UNSIGNED_BYTE, b);
    return Array.from({ length: w * h }, (_, i) => b[i * 4] + b[i * 4 + 1] + b[i * 4 + 2]);
  }, [x, y, ancho, alto]);
}
const huella = (page: Page) =>
  page.evaluate(() => {
    const v = (window as any).__visorDatos;
    v.esc.renderAhora();
    return v.esc.canvas.toDataURL() as string;
  });
const leer = `(() => {
  const v = window.__visorDatos, gl = v.esc.renderer.getContext();
  v.esc.renderAhora();
  const b = new Uint8Array(gl.drawingBufferWidth * gl.drawingBufferHeight * 4);
  gl.readPixels(0, 0, gl.drawingBufferWidth, gl.drawingBufferHeight, gl.RGBA, gl.UNSIGNED_BYTE, b);
  return b;
})()`;
const guardarBase = (page: Page) => page.evaluate(`window.__base = ${leer}`);
/** Menor razón de brillo, píxel a píxel, contra la imagen guardada con «No». */
const razonMinima = (page: Page) =>
  page.evaluate<number>(`(() => {
    const a = window.__base, b = ${leer};
    let min = 1;
    for (let i = 0; i < a.length; i += 4) {
      const s = a[i] + a[i + 1] + a[i + 2];
      if (s) min = Math.min(min, (b[i] + b[i + 1] + b[i + 2]) / s);
    }
    return min;
  })()`);
const media = (v: number[]) => v.reduce((a, b) => a + b, 0) / v.length;

// metros locales: bordes de la grada, centro del plano y centro de la rampa. El punto está a ras de z=1.
const BORDE = [12, 16, 1] as const;
const PLANO = [6, 16, 1] as const;
const RAMPA = [27, 16, 4] as const;

async function muestras(page: Page) {
  // columna de píxeles que cruza el borde; las otras, parches de 40 × 40
  return { borde: await brillo(page, BORDE, 24, 1), plano: media(await brillo(page, PLANO, 40, 40)), rampa: media(await brillo(page, RAMPA, 40, 40)) };
}
/** Mayor oscurecimiento (0 a 1) a lo largo de la columna que cruza el borde. */
const oscurece = (sin: number[], con: number[]) => Math.max(...sin.map((v, i) => 1 - con[i] / v));

for (const proyeccion of ["perspectiva", "paralela"] as const)
  test(`relieve (${proyeccion}): oscurece el escalón, casi no toca el plano y «No» deja los píxeles iguales`, async ({ page }) => {
    await abrir(page, { escena: "escalon" });
    await relieve(page, "No");
    await page.getByRole("button", { name: "Planta" }).click();
    if (proyeccion === "paralela") {
      await page.getByRole("button", { name: "Paralela" }).click();
      await page.getByRole("button", { name: "Encuadrar" }).click();
    }
    await quieto(page);
    const sin = await muestras(page);
    const antes = await huella(page);
    await guardarBase(page);
    for (const nombre of ["Suave", "Fuerte"] as const) {
      await relieve(page, nombre);
      await quieto(page);
      const con = await muestras(page);
      const cifras = { borde: oscurece(sin.borde, con.borde), plano: 1 - con.plano / sin.plano, rampa: 1 - con.rampa / sin.rampa };
      test.info().annotations.push({ type: nombre, description: JSON.stringify(cifras) });
      console.log(proyeccion, nombre, JSON.stringify(cifras));
      expect(cifras.borde).toBeGreaterThanOrEqual(0.15);
      expect(Math.abs(cifras.plano)).toBeLessThanOrEqual(0.02);
      expect(cifras.rampa).toBeLessThanOrEqual(0.15);
      // piso de oscurecimiento (C1): ningún píxel baja del 38 % de su brillo con «No»
      expect(await razonMinima(page)).toBeGreaterThanOrEqual(0.38);
    }
    await relieve(page, "No");
    await quieto(page);
    expect(await huella(page)).toBe(antes);
    expect(await enReposo(page, 2000)).toBe(0);
  });

test("relieve: A-B mide lo mismo y elige el mismo punto en los tres estados", async ({ page }) => {
  await abrir(page);
  await page.getByRole("button", { name: "Planta" }).click();
  await listo(page);
  await page.getByRole("button", { name: "Medir" }).first().click();
  for (const nombre of ["No", "Suave", "Fuerte"] as const) {
    await relieve(page, nombre);
    await quieto(page);
    for (const p of [A, B]) await page.mouse.click(...(await pixel(page, p)));
  }
  const lista = await page.evaluate(() => (window as any).__visorDatos.mediciones.lista.map((m: any) => [m.a, m.b, m.L3d_m]));
  expect(lista).toHaveLength(3);
  expect(lista[1]).toEqual(lista[0]);
  expect(lista[2]).toEqual(lista[0]);
  for (let i = 0; i < 3; i++) expect(Math.abs(lista[0][0][i] - A[i]) * 1000).toBeLessThanOrEqual(0.01);
});

test("relieve y corte: lo cortado no deja borde", async ({ page }) => {
  await abrir(page, { escena: "escalon" });
  await page.getByRole("button", { name: "Planta" }).click();
  await page.getByRole("button", { name: "Cortar" }).click();
  await page.getByLabel("Z máximo").fill("1,500");
  await page.getByRole("button", { name: "Aplicar" }).click();
  await quieto(page);
  await relieve(page, "No");
  await quieto(page);
  const sin = await brillo(page, BORDE, 24, 1);
  await relieve(page, "Fuerte");
  await quieto(page);
  expect(oscurece(sin, await brillo(page, BORDE, 24, 1))).toBeLessThanOrEqual(0.02);
});

test("relieve: sigue tras perder la GPU", async ({ page }) => {
  await abrir(page, { escena: "escalon" });
  await page.getByRole("button", { name: "Planta" }).click();
  await quieto(page);
  const con = await brillo(page, BORDE, 24, 1);
  await page.evaluate(async () => {
    const canvas = document.querySelector<HTMLCanvasElement>("#lienzo")!;
    const ext = canvas.getContext("webgl2")!.getExtension("WEBGL_lose_context")!;
    const perdido = new Promise((ok) => canvas.addEventListener("webglcontextlost", ok, { once: true }));
    ext.loseContext();
    await perdido;
    setTimeout(() => ext.restoreContext(), 100);
  });
  await quieto(page);
  await expect.poll(async () => oscurece(con, await brillo(page, BORDE, 24, 1))).toBeLessThanOrEqual(0.02);
});

test("relieve al detenerse: se omite mientras se mueve, vuelve a los 150 ms y no queda dibujando", async ({ page }) => {
  await abrir(page, { escena: "escalon" });
  await page.getByRole("button", { name: "Planta" }).click();
  await quieto(page);
  await page.evaluate(() => (window as any).__visorDatos.calidad.bajar());
  await expect(page.getByText("Relieve solo al detenerse, para mover mejor la vista.")).toBeVisible();
  await quieto(page);
  // lado de la textura de profundidad que están leyendo los puntos: 1 = la vacía
  const lado = () =>
    page.evaluate(() => {
      let w = 0;
      (window as any).__visorDatos.mod.tiles.group.traverseVisible((o: any) => o.isPoints && (w = o.material.edlTexture.image.width));
      return w;
    });
  expect(await lado()).toBeGreaterThan(1);
  const moviendo = await page.evaluate(() => {
    const v = (window as any).__visorDatos;
    v.nav.panear(40, 0);
    v.esc.renderAhora();
    let w = 0;
    v.mod.tiles.group.traverseVisible((o: any) => o.isPoints && (w = o.material.edlTexture.image.width));
    return w;
  });
  expect(moviendo).toBe(1);
  await expect.poll(lado).toBeGreaterThan(1);
  await quieto(page);
  expect(await enReposo(page, 2000)).toBe(0);
  // con «No», el nivel no cambia nada y su aviso se retira
  await relieve(page, "No");
  await expect(page.getByText("Relieve solo al detenerse, para mover mejor la vista.")).toHaveCount(0);
});

test("relieve a 360 px con teclado", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 740 });
  await abrir(page);
  await page.getByRole("button", { name: "Panel" }).click();
  const grupo = page.getByRole("group", { name: "Relieve" });
  await expect(grupo.getByRole("button", { name: "Suave" })).toHaveAttribute("aria-pressed", "true");
  await grupo.getByRole("button", { name: "Suave" }).focus();
  await page.keyboard.press("Tab");
  await page.keyboard.press("Enter");
  await expect(grupo.getByRole("button", { name: "Fuerte" })).toHaveAttribute("aria-pressed", "true");
});

test("relieve sin EXT_color_buffer_float: deshabilitado y con motivo", async ({ page }) => {
  await page.addInitScript(() => {
    const original = WebGL2RenderingContext.prototype.getExtension;
    WebGL2RenderingContext.prototype.getExtension = function (this: WebGL2RenderingContext, nombre: any) {
      return nombre === "EXT_color_buffer_float" ? null : original.call(this, nombre);
    } as never;
  });
  await abrir(page);
  await panelNube(page);
  await expect(page.getByText("Este equipo no permite mostrar el relieve.")).toBeVisible();
  for (const n of ["No", "Suave", "Fuerte"]) await expect(page.getByRole("group", { name: "Relieve" }).getByRole("button", { name: n })).toBeDisabled();
});
