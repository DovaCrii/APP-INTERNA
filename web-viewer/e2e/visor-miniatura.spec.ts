// «Usar como miniatura» (panel Datos). Paquetes sintéticos (FIXTURE); el servidor se simula con `page.route`.
import { expect, test, type Page, type Request } from "@playwright/test";
import { servirPaquete } from "./util-paquete";

const RUTA = "/visor/miniatura/fx/";
const TOKEN = "FIXTURE-token";

interface Caso {
  atributo?: string | null;
  estado?: number;
  tipo?: "NUBE" | "IFC";
  falta?: boolean;
}

async function abrir(page: Page, { atributo = RUTA, estado = 200, tipo = "NUBE", falta = false }: Caso = {}): Promise<Request[]> {
  const enviados: Request[] = [];
  await servirPaquete(page, tipo);
  await page.route(/\/visor\.html/, async (route) => {
    const r = await route.fetch();
    let html = await r.text();
    if (atributo !== null) html = html.replace('<div id="visor"', `<div id="visor" data-miniatura="${atributo}"${falta ? ' data-miniatura-falta="true"' : ""}`);
    await route.fulfill({ response: r, body: html.replace("<body>", `<body><input type="hidden" name="csrfmiddlewaretoken" value="${TOKEN}">`) });
  });
  await page.route(`**${RUTA}`, async (route) => {
    enviados.push(route.request());
    await route.fulfill({ status: estado, body: "{}" });
  });
  await page.goto("/visor.html?paquete=fx");
  await expect(page.locator("#visor")).toHaveAttribute("data-cargando", "false");
  await page.locator("#riel-3").click();
  return enviados;
}

for (const tipo of ["NUBE", "IFC"] as const)
  test(`${tipo}: envía un PNG de 960 × 540 con el token y lo confirma`, async ({ page }) => {
    const enviados = await abrir(page, { tipo });
    const boton = page.getByRole("button", { name: "Usar como miniatura" });
    await boton.click();
    await expect(page.locator("#miniatura [role=status]")).toHaveText("Miniatura guardada.");
    await expect(boton).toBeEnabled();
    expect(enviados).toHaveLength(1);
    const p = enviados[0];
    expect(p.method()).toBe("POST");
    expect(await p.headerValue("content-type")).toBe("image/png");
    expect(await p.headerValue("x-csrftoken")).toBe(TOKEN);
    const png = p.postDataBuffer()!;
    expect(png.subarray(0, 8).toString("hex")).toBe("89504e470d0a1a0a");
    expect([png.readUInt32BE(16), png.readUInt32BE(20)]).toEqual([960, 540]);
    expect(png.length).toBeLessThanOrEqual(2 * 1024 * 1024);
    expect(await p.headerValue("if-none-match")).toBeNull();
    // control negativo de la captura: no es un cuadro de un solo color
    const leido = await page.evaluate(async (b64) => {
      const imagen = new Image();
      imagen.src = `data:image/png;base64,${b64}`;
      await imagen.decode();
      const c = document.createElement("canvas");
      [c.width, c.height] = [imagen.width, imagen.height];
      const g = c.getContext("2d")!;
      g.drawImage(imagen, 0, 0);
      const d = g.getImageData(0, 0, c.width, c.height).data;
      const vistos = new Set<string>();
      for (let i = 0; i < d.length; i += 4) vistos.add(`${d[i] >> 5},${d[i + 1] >> 5},${d[i + 2] >> 5}`);
      // columnas de los dos bordes con puntos (colores saturados de la nube FIXTURE)
      let enBordes = 0;
      for (let y = 0; y < c.height; y++)
        for (const x of [0, c.width - 1]) {
          const [r, v, az] = d.slice((y * c.width + x) * 4);
          if (Math.max(r, v, az) - Math.min(r, v, az) > 120) enBordes++;
        }
      return { colores: vistos.size, enBordes, esquina: [...d.slice(0, 3)] };
    }, png.toString("base64"));
    expect(leido.colores).toBeGreaterThan(2);
    expect(leido.esquina).toEqual([0x1d, 0x1c, 0x1c]); // fondo liso, sin degradado
    // con el panel abierto el modelo no sale cortado
    if (tipo === "NUBE") expect(leido.enBordes).toBe(0);
  });

for (const [estado, mensaje] of [[401, "Su sesión venció."], [403, "No tiene permiso para guardar la miniatura."], [400, "No se pudo guardar la miniatura."]] as const)
  test(`respuesta ${estado}: no dice que se guardó`, async ({ page }) => {
    await abrir(page, { estado });
    await page.getByRole("button", { name: "Usar como miniatura" }).click();
    await expect(page.locator("#miniatura [role=status]")).toHaveText(mensaje);
  });

for (const [caso, atributo] of [["sin el atributo (no publica)", null], ["con una dirección de otro origen", "https://otro.invalid/m/"]] as const)
  test(`control negativo: ${caso} no hay botón`, async ({ page }) => {
    await abrir(page, { atributo });
    await expect(page.getByRole("button", { name: "Usar como miniatura" })).toHaveCount(0);
  });

/** Cámara, fondo y rejilla, como los ve la escena. */
const escena = (page: Page) =>
  page.evaluate(() => {
    const v = (window as any).__visorDatos;
    return { camara: [...v.nav.pos.toArray(), ...v.nav.target.toArray()], fondo: v.esc.scene.background.uuid, rejilla: v.fondo.rejilla };
  });

test("capturar no cambia cámara, fondo ni rejilla, tampoco si falla", async ({ page }) => {
  await abrir(page);
  const antes = await escena(page);
  expect(antes.rejilla).toBe(true);
  await page.getByRole("button", { name: "Usar como miniatura" }).click();
  await expect(page.locator("#miniatura [role=status]")).toHaveText("Miniatura guardada.");
  expect(await escena(page)).toEqual(antes);
  // control negativo: la captura revienta al exportar el PNG y la escena vuelve igual
  await page.evaluate(() => (HTMLCanvasElement.prototype.toDataURL = () => { throw new Error("FIXTURE"); }));
  await page.getByRole("button", { name: "Usar como miniatura" }).click();
  expect(await escena(page)).toEqual(antes);
});

test("D1: la versión sin imagen guarda la primera sola, una vez, sin pisar", async ({ page }) => {
  const enviados = await abrir(page, { falta: true });
  await expect.poll(() => enviados.length).toBe(1);
  expect(await enviados[0].headerValue("if-none-match")).toBe("*");
  expect(await enviados[0].headerValue("x-csrftoken")).toBe(TOKEN);
  await page.getByRole("button", { name: "Planta" }).click(); // vuelve a cargar detalle: no repite
  await page.waitForTimeout(2000);
  expect(enviados).toHaveLength(1);
});

test("D1 control negativo: con imagen existente, o sin permiso, no se envía nada solo", async ({ page }) => {
  const enviados = await abrir(page);
  await page.waitForTimeout(2500);
  expect(enviados).toHaveLength(0);
});
