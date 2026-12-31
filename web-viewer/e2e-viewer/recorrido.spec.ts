// Recorrido completo de SOFOS Viewer (ADR 0054) con datos FIXTURE: invitar, publicar, guardar miniaturas, emitir,
// revisar, reemplazar una versión y cerrar. Los paquetes (patio sintético: una nube y dos IFC) salen de
// `python -m jej_worker.preparar` vía `scripts/viewer_fx.py paquetes`.
import { execFileSync } from "node:child_process";
import { createHmac } from "node:crypto";
import { existsSync, mkdirSync, writeFileSync } from "node:fs";
import { delimiter, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { expect, test, type Browser, type BrowserContext, type Page } from "@playwright/test";

const RAIZ = fileURLToPath(new URL("../..", import.meta.url));
const PAQUETES = process.env.JEJ_VIEWER_PAQUETES;
const CAPTURAS = process.env.JEJ_CAPTURAS;
const CLAVE = process.env.JEJ_FX_CLAVE!;
const PROYECTO = "FX-P1";
const BASE = `/proyectos/${PROYECTO}`;
const CARPETA = "01 Patio FX";
const NUBE = { carpeta: "nube", nombre: "Nube norte", modo: "puntos" } as const;
const ESTANQUES = { carpeta: "estanques", nombre: "Estanques", modo: "triangulos" } as const;
const RACK = { carpeta: "rack", nombre: "Rack de tuberías", modo: "triangulos" } as const;
const ARCHIVOS = [NUBE, ESTANQUES, RACK] as const;
const REVISORES = [
  { usuario: "fx-revisor", nombre: "Ana Soto FX" },
  { usuario: "fx-revisor2", nombre: "Luis Rojas FX" },
  { usuario: "fx-revisor3", nombre: "Sofía Reyes FX" },
] as const;
// FIXTURE: la nube trae 1 000 000 de puntos; los modelos, cientos de sólidos (una caja ya son 12 triángulos)
const MINIMO = { puntos: 1000, triangulos: 12 };
const MENSAJE = "Revisar el encuentro del rack con los estanques (FIXTURE).";
const COMENTARIO = "Observación FIXTURE: revisar la esquina norte.";

test.skip(!PAQUETES || !existsSync(resolve(PAQUETES, "nube/paquete.json")), "faltan los paquetes FIXTURE (JEJ_VIEWER_PAQUETES)");

function visor(...args: string[]): void {
  execFileSync(process.env.JEJ_PYTHON ?? "python", ["manage.py", "visor", ...args], {
    cwd: resolve(RAIZ, "server"),
    env: { ...process.env, DJANGO_SETTINGS_MODULE: "config.settings.viewer_fx", PYTHONUTF8: "1", PYTHONDONTWRITEBYTECODE: "1", PYTHONPATH: [resolve(RAIZ, "server"), resolve(RAIZ, "worker")].join(delimiter) },
    stdio: "pipe",
  });
}
const PUBLICA = ["--proyecto", PROYECTO, "--usuario", "fx-publicador"];
const publicar = (a: (typeof ARCHIVOS)[number], ...extra: string[]) =>
  visor("publicar", resolve(PAQUETES!, a.carpeta), ...PUBLICA, "--carpeta", CARPETA, "--nombre", a.nombre, ...extra);

// --- segundo factor (RFC 6238, el mismo de accounts.totp) ---

function codigoDe(secreto: string, paso: number): string {
  const alfabeto = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";
  const bits = [...secreto].map((c) => alfabeto.indexOf(c).toString(2).padStart(5, "0")).join("");
  const clave = Buffer.from(bits.match(/.{8}/g)!.map((b) => parseInt(b, 2)));
  const contador = Buffer.alloc(8);
  contador.writeBigUInt64BE(BigInt(paso));
  const mac = createHmac("sha1", clave).update(contador).digest();
  return String((mac.readUInt32BE(mac[19] & 0x0f) & 0x7fffffff) % 1_000_000).padStart(6, "0");
}
const pasoActual = () => Math.floor(Date.now() / 30_000);

interface Persona {
  contexto: BrowserContext;
  page: Page;
  secreto: string;
  paso: number;
}

/** Contexto propio que cuenta lo que se envía a la GPU: puntos y triángulos. */
async function persona(browser: Browser): Promise<Persona> {
  const contexto = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  await contexto.addInitScript(() => {
    const cuenta = { puntos: 0, triangulos: 0 };
    Object.assign(window, { __dibujado: cuenta });
    const gl = WebGL2RenderingContext.prototype as any;
    for (const [nombre, i] of [["drawArrays", 2], ["drawElements", 1], ["drawArraysInstanced", 2], ["drawElementsInstanced", 1]] as const) {
      const original = gl[nombre];
      gl[nombre] = function (this: WebGL2RenderingContext, ...a: number[]) {
        if (a[0] === 0) cuenta.puntos = Math.max(cuenta.puntos, a[i]);
        if (a[0] === 4) cuenta.triangulos = Math.max(cuenta.triangulos, a[i] / 3);
        return original.apply(this, a);
      };
    }
  });
  return { contexto, page: await contexto.newPage(), secreto: "", paso: 0 };
}

/** Capturas a 390 y 1440; a 390, además, el final de las páginas que se desplazan. */
async function captura(page: Page, nombre: string): Promise<void> {
  if (!CAPTURAS) return;
  mkdirSync(CAPTURAS, { recursive: true });
  for (const [ancho, alto] of [[390, 844], [1440, 900]]) {
    await page.setViewportSize({ width: ancho, height: alto });
    await page.waitForTimeout(700);
    await page.screenshot({ path: resolve(CAPTURAS, `${nombre}_${ancho}.png`) });
    if (ancho !== 390) continue;
    const desplazo = await page.evaluate(() => {
      const caja = document.querySelector("#mundo, #ingreso");
      if (!caja || caja.scrollHeight <= caja.clientHeight + 1) return false;
      caja.scrollTop = caja.scrollHeight;
      return true;
    });
    if (desplazo) {
      await page.waitForTimeout(200);
      await page.screenshot({ path: resolve(CAPTURAS, `${nombre}_${ancho}_fin.png`) });
      await page.evaluate(() => (document.querySelector("#mundo, #ingreso")!.scrollTop = 0));
    }
  }
}

async function activarSegundoFactor(p: Persona, nombre = ""): Promise<void> {
  await expect(p.page).toHaveURL(/segundo-factor/);
  if (nombre) await captura(p.page, nombre);
  p.secreto = (await p.page.locator("[data-copia-nombre=clave]").getAttribute("data-copia"))!;
  p.paso = pasoActual();
  await p.page.locator("#codigo").fill(codigoDe(p.secreto, p.paso));
  await p.page.getByRole("button", { name: "Activar" }).click();
  await expect(p.page).not.toHaveURL(/segundo-factor/);
}

async function ingresar(p: Persona, usuario: string): Promise<void> {
  await p.page.goto("/ingresar/");
  await p.page.locator("#us").fill(usuario);
  await p.page.locator("#cl").fill(CLAVE);
  await p.page.getByRole("button", { name: "Ingresar" }).click();
}

async function invitar(admin: Page, nombre: string, usuario: string, rol: string, capturas = false): Promise<string> {
  await admin.goto(`${BASE}/personas/`);
  await admin.getByRole("link", { name: "Invitar persona" }).click();
  await admin.locator("#nombre").fill(nombre);
  await admin.locator("#usuario").fill(usuario);
  await admin.locator("#rol").selectOption(rol);
  if (capturas) await captura(admin, "02_invitar");
  await admin.getByRole("button", { name: "Crear enlace" }).click();
  await expect(admin.locator("#enlace")).toBeVisible();
  if (capturas) await captura(admin, "03_enlace_creado");
  return admin.locator("#enlace").inputValue();
}

async function aceptar(p: Persona, enlace: string): Promise<void> {
  await p.page.goto(enlace);
  await p.page.locator("#password").fill(CLAVE);
  await p.page.locator("#repetir").fill(CLAVE);
  await p.page.getByRole("button", { name: "Crear cuenta" }).click();
}

/** Abre el visor y exige que la geometría llegue a la GPU. */
async function visorConContenido(page: Page, modo: "puntos" | "triangulos"): Promise<number> {
  await expect(page.locator("#visor")).toHaveAttribute("data-cargando", "false", { timeout: 90_000 });
  await expect(page.locator("#estado")).toBeHidden();
  await expect.poll(() => page.evaluate((m) => (window as any).__dibujado[m] as number, modo)).toBeGreaterThan(MINIMO[modo]);
  return page.evaluate((m) => (window as any).__dibujado[m] as number, modo);
}

const esMiniatura = (r: { url(): string; request(): { method(): string } }) => r.url().includes("/visor/miniatura/") && r.request().method() === "POST";
const detalleDe = async (page: Page, nombre: string) => {
  await page.goto(`${BASE}/visor/`);
  await page.locator("summary", { hasText: `de ${nombre}` }).click(); // «Más»
  await page.getByRole("link", { name: `Detalle de ${nombre}` }).click();
  await page.waitForURL(/\/detalle\//); // sin esperar, `page.url()` puede devolver todavía la lista
  return page.url();
};
const pesos: number[] = [];

/** Caja de lo que no es fondo liso, como fracción de la imagen. */
const medirModelo = (page: Page, png: Buffer) =>
  page.evaluate(async (b64) => {
    const imagen = await createImageBitmap(new Blob([Uint8Array.from(atob(b64), (c) => c.charCodeAt(0))], { type: "image/png" }));
    const c = new OffscreenCanvas(imagen.width, imagen.height);
    const g = c.getContext("2d")!;
    g.drawImage(imagen, 0, 0);
    const d = g.getImageData(0, 0, c.width, c.height).data;
    let [x0, y0, x1, y1] = [c.width, c.height, -1, -1];
    for (let i = 0; i < d.length; i += 4) {
      if (Math.abs(d[i] - 29) <= 4 && Math.abs(d[i + 1] - 28) <= 4 && Math.abs(d[i + 2] - 28) <= 4) continue;
      const [x, y] = [(i / 4) % c.width, Math.floor(i / 4 / c.width)];
      [x0, y0, x1, y1] = [Math.min(x0, x), Math.min(y0, y), Math.max(x1, x), Math.max(y1, y)];
    }
    return { ancho: (x1 - x0 + 1) / c.width, alto: (y1 - y0 + 1) / c.height, dx: (x0 + x1 + 1) / 2 / c.width - 0.5, dy: (y0 + y1 + 1) / 2 / c.height - 0.5, borde: x0 === 0 || y0 === 0 || x1 === c.width - 1 || y1 === c.height - 1 };
  }, png.toString("base64"));

/**
 * C1: donde la imagen es fondo liso, la página se ve como sin imagen (rejilla incluida). Devuelve la mayor diferencia
 * por canal en esa zona y la fracción de píxeles del modelo que cambian más de 9 respecto de mezclar normal.
 */
async function medirRejilla(page: Page): Promise<{ fondo: number; modelo: number; normal: number }> {
  const img = page.locator(".vista img").first();
  await img.evaluate((i: HTMLImageElement) => i.decode());
  const clip = await img.evaluate((i) => {
    const r = i.getBoundingClientRect();
    const escala = Math.min(r.width / 960, r.height / 540);
    const [w, h] = [960 * escala, 540 * escala];
    const [x, y] = [r.left + (r.width - w) / 2, r.top + (r.height - h) / 2];
    return { x: Math.ceil(x), y: Math.ceil(y), width: Math.floor(Math.min(w, innerWidth - x) - 1), height: Math.floor(Math.min(h, innerHeight - y) - 1) };
  });
  // «sin» oculta solo el <img>: la composición de la página queda igual y no cambia el suavizado de la rejilla
  const foto = async (donde: "vista" | "img", clave: string, valor: string) => {
    const poner = (v: string) => img.evaluate((i, [d, k, v]) => ((d === "img" ? i : i.closest<HTMLElement>(".vista")!).style as any)[k] = v, [donde, clave, v]);
    await poner(valor);
    const b = (await page.screenshot({ clip, animations: "disabled" })).toString("base64");
    await poner("");
    return b;
  };
  const con = await foto("img", "visibility", "");
  const normal = await foto("vista", "mixBlendMode", "normal");
  const sin = await foto("img", "visibility", "hidden");
  const natural = await img.evaluate(async (i: HTMLImageElement) => {
    const r = i.getBoundingClientRect();
    const escala = Math.min(r.width / 960, r.height / 540);
    return { dx: Math.ceil(r.left + (r.width - 960 * escala) / 2) - (r.left + (r.width - 960 * escala) / 2), dy: Math.ceil(r.top + (r.height - 540 * escala) / 2) - (r.top + (r.height - 540 * escala) / 2), escala };
  });
  return img.evaluate(async (i: HTMLImageElement, [a, n, s, ancho, alto, dx, dy, escala]) => {
    const leer = (fuente: CanvasImageSource, x = 0, y = 0, w = ancho as number, h = alto as number) => {
      const c = new OffscreenCanvas(ancho as number, alto as number);
      const g = c.getContext("2d")!;
      g.drawImage(fuente, x, y, w, h);
      return g.getImageData(0, 0, c.width, c.height).data;
    };
    const png = async (b64: unknown) => leer(await createImageBitmap(new Blob([Uint8Array.from(atob(b64 as string), (c) => c.charCodeAt(0))], { type: "image/png" })));
    const [con, normal, sin] = [await png(a), await png(n), await png(s)];
    const e = escala as number;
    const dibujo = leer(i, -(dx as number), -(dy as number), 960 * e, 540 * e);
    const w = ancho as number;
    const liso = (p: number) => Math.abs(dibujo[p * 4] - 29) <= 1 && Math.abs(dibujo[p * 4 + 1] - 28) <= 1 && Math.abs(dibujo[p * 4 + 2] - 28) <= 1;
    const dif = (u: Uint8ClampedArray, v: Uint8ClampedArray, p: number) => Math.max(Math.abs(u[p * 4] - v[p * 4]), Math.abs(u[p * 4 + 1] - v[p * 4 + 1]), Math.abs(u[p * 4 + 2] - v[p * 4 + 2]));
    let [fondo, peorNormal, modelo, cambiados] = [0, 0, 0, 0];
    for (let y = 2; y < (alto as number) - 2; y++)
      for (let x = 2; x < w - 2; x++) {
        const p = y * w + x;
        let alrededor = true;
        for (let j = -2; j <= 2 && alrededor; j++) for (let k = -2; k <= 2; k++) if (!liso(p + j * w + k)) { alrededor = false; break; }
        if (alrededor) {
          fondo = Math.max(fondo, dif(con, sin, p));
          peorNormal = Math.max(peorNormal, dif(normal, sin, p));
        } else if (!liso(p)) {
          modelo++;
          if (dif(con, normal, p) > 9) cambiados++;
        }
      }
    return { fondo, normal: peorNormal, modelo: modelo ? cambiados / modelo : 0 };
  }, [con, normal, sin, clip.width, clip.height, natural.dx, natural.dy, natural.escala] as const);
}

/** C1 a 1440 y 390, con su control negativo. */
async function rejillaContinua(page: Page, nombre: string): Promise<void> {
  for (const [ancho, alto] of [[1440, 900], [390, 844]]) {
    await page.setViewportSize({ width: ancho, height: alto });
    await page.waitForTimeout(500);
    const m = await medirRejilla(page);
    console.log(`rejilla ${nombre} ${ancho}: fondo ${m.fondo}, sin mezcla ${m.normal}, modelo cambiado ${(m.modelo * 100).toFixed(1)} %`);
    expect(m.fondo, `${nombre} ${ancho}`).toBeLessThanOrEqual(9);
    if (ancho === 1440) expect(m.normal, `${nombre}: control negativo`).toBeGreaterThan(9);
  }
  await page.setViewportSize({ width: 1440, height: 900 });
}

/** I1: la etiqueta «Georreferencia» del panel Datos ocupa una sola línea a 1280, 1440 y 390. */
async function georreferenciaEnUnaLinea(page: Page): Promise<void> {
  for (const [ancho, alto] of [[1280, 800], [1440, 900], [390, 844]]) {
    await page.setViewportSize({ width: ancho, height: alto });
    await page.reload();
    await expect(page.locator("#visor")).toHaveAttribute("data-cargando", "false", { timeout: 90_000 });
    if (ancho === 390) await page.getByRole("button", { name: "Panel", exact: true }).click();
    await page.locator("#riel-3").click();
    const celda = page.locator("td:first-child, th:first-child").filter({ hasText: /^Georreferencia$/ }).first();
    await expect(celda).toBeVisible();
    const lineas = await celda.evaluate((c) => {
      const r = document.createRange();
      r.selectNodeContents(c);
      return r.getClientRects().length;
    });
    expect(lineas, `${ancho}`).toBe(1);
  }
  await page.setViewportSize({ width: 1440, height: 900 });
}

/** C2: en el centro de cada opción del menú de usuario del visor está la propia opción. */
async function menuSinTapar(page: Page): Promise<void> {
  for (const [ancho, alto] of [[1280, 800], [1440, 900]]) {
    await page.setViewportSize({ width: ancho, height: alto });
    await page.locator("header .menu-usuario > summary").click();
    const tapadas = await page.locator("header .menu-usuario__panel").locator("a, button").evaluateAll((opciones) =>
      opciones.filter((o) => o.getBoundingClientRect().width > 0).map((o) => {
        const r = o.getBoundingClientRect();
        const arriba = document.elementFromPoint(r.x + r.width / 2, r.y + r.height / 2);
        return o === arriba || o.contains(arriba) ? "" : (o.textContent ?? "").trim();
      }),
    );
    expect(tapadas.length).toBeGreaterThan(0);
    expect(tapadas.filter(Boolean), `${ancho}`).toEqual([]);
    if (ancho === 1440 && CAPTURAS) await page.screenshot({ path: resolve(CAPTURAS, "29_visor_menu_de_usuario_1440.png") });
    await page.locator("header .menu-usuario > summary").click();
  }
}

/**
 * La versión sin imagen la guarda sola (D1); después se deja la vista de la demostración (nube en Altura, IFC en Iso)
 * y se pulsa «Usar como miniatura» contra el servidor real (R9: CSRF y 200).
 */
async function guardarMiniatura(page: Page, a: (typeof ARCHIVOS)[number], abrir: () => Promise<void>): Promise<void> {
  const primera = page.waitForResponse(esMiniatura, { timeout: 120_000 });
  await abrir();
  await visorConContenido(page, a.modo);
  const sola = await primera;
  expect(sola.status()).toBe(200);
  expect((await sola.request().allHeaders())["if-none-match"]).toBe("*");
  if (a.modo === "puntos") await page.getByRole("radio", { name: "Altura" }).check({ force: true });
  else await page.getByRole("button", { name: "Isométrica" }).click();
  await expect(page.locator("#visor")).toHaveAttribute("data-cargando", "false", { timeout: 90_000 });
  await page.locator("#riel-3").click();
  const manual = page.waitForResponse(esMiniatura);
  await page.getByRole("button", { name: "Usar como miniatura" }).click();
  const r = await manual;
  expect(r.status()).toBe(200);
  expect((await r.request().allHeaders())["x-csrftoken"]).toBeTruthy();
  await expect(page.locator("#miniatura [role=status]")).toHaveText("Miniatura guardada.");
  const png = r.request().postDataBuffer()!;
  expect([png.readUInt32BE(16), png.readUInt32BE(20)]).toEqual([960, 540]);
  pesos.push(png.length);
  // C3: el PNG real queda junto a los paquetes; `viewer_fx.py servir` lo carga en la demostración
  mkdirSync(resolve(PAQUETES!, "miniaturas"), { recursive: true });
  writeFileSync(resolve(PAQUETES!, "miniaturas", `${a.carpeta}.png`), png);
  if (a.modo === "triangulos") {
    // I3: el modelo llena 70 % o más y queda centrado (5 %)
    const m = await medirModelo(page, png);
    console.log(`encuadre ${a.nombre}: ancho ${m.ancho.toFixed(2)}, alto ${m.alto.toFixed(2)}, centro ${m.dx.toFixed(3)} ${m.dy.toFixed(3)}, toca borde ${m.borde}`);
    expect(m.borde).toBe(false);
    expect(Math.max(m.ancho, m.alto)).toBeGreaterThanOrEqual(0.7);
    expect(Math.max(Math.abs(m.dx), Math.abs(m.dy))).toBeLessThanOrEqual(0.05);
  }
  console.log(`miniatura ${a.nombre}: ${png.length} bytes`);
  // control negativo: el mismo envío sin el token de CSRF se rechaza
  const url = r.url().replace(/^https?:\/\/[^/]+/, "");
  expect(await page.evaluate(async (u) => (await fetch(u, { method: "POST", headers: { "Content-Type": "image/png" }, body: "x" })).status, url)).toBe(403);
}

/** La ruta superior parte en «Proyecto» y nada del visor dice «Levantamiento Digital» (B3). */
async function sinRutaDeLaPlataforma(page: Page): Promise<void> {
  await expect(page.locator("#volver")).toHaveAttribute("aria-label", `Volver a Proyecto / ${PROYECTO} / ${CARPETA}`);
  expect(await page.content()).not.toContain("Levantamiento Digital");
}

/** Caja ya asentada: `.cuadro` entra desplazado 6 px (animación `entra`) y medir antes da la posición de paso. */
const caja = async (page: Page, s: string) => {
  const elemento = page.locator(s).first();
  await elemento.evaluate((e) => Promise.all(e.getAnimations().map((a) => a.finished)));
  return (await elemento.boundingBox())!;
};

test("recorrido completo con datos FIXTURE", async ({ browser }) => {
  test.setTimeout(900_000);
  const [admin, publicador, revisor, revisor2, revisor3] = [await persona(browser), await persona(browser), await persona(browser), await persona(browser), await persona(browser)];
  const errores: string[] = [];
  for (const p of [admin, publicador, revisor]) p.page.on("pageerror", (e) => errores.push(e.message));

  await test.step("el administrador invita a quien publica y a tres revisores", async () => {
    await admin.page.goto("/ingresar/");
    await captura(admin.page, "01_ingreso");
    await ingresar(admin, "fx-admin");
    await activarSegundoFactor(admin, "01b_segundo_factor");
    const enlacePublicador = await invitar(admin.page, "Publicadora FIXTURE", "fx-publicador", "COORDINADOR");
    const enlaces: string[] = [];
    for (const [i, r] of REVISORES.entries()) enlaces.push(await invitar(admin.page, r.nombre, r.usuario, "REVISOR", i === 0));
    await aceptar(publicador, enlacePublicador);
    await activarSegundoFactor(publicador);
    for (const [i, p] of [revisor, revisor2, revisor3].entries()) {
      await aceptar(p, enlaces[i]);
      await activarSegundoFactor(p);
    }
    await revisor.page.goto("/inicio/");
    await captura(revisor.page, "01c_inicio_revisor_vacio");
    await revisor.page.context().clearCookies(); // vuelve a ingresar más adelante, con su código
    await admin.page.goto(`${BASE}/personas/`);
    await captura(admin.page, "04_personas");
    // M2: el cuadro parte en y = 124 a 1440, como en Archivos
    await admin.page.setViewportSize({ width: 1440, height: 900 });
    expect(Math.round((await caja(admin.page, ".c-pers")).y)).toBe(124);
    await admin.page.getByRole("link", { name: `Accesos de ${REVISORES[0].nombre}` }).click();
    await captura(admin.page, "05_accesos");
    await admin.page.setViewportSize({ width: 1440, height: 900 });
    const volver = await caja(admin.page, ".volver-p");
    expect((await caja(admin.page, ".c-acc")).y).toBeGreaterThanOrEqual(volver.y + volver.height);
    await admin.page.goto("/inicio/");
    await captura(admin.page, "06_inicio_administrador");
    await admin.page.locator("details.cuenta > summary").click();
    await captura(admin.page, "07_menu_de_usuario");
  });

  await test.step("el publicador publica la nube y los dos IFC", async () => {
    await publicador.page.goto(`${BASE}/visor/`);
    await captura(publicador.page, "08_archivos_vacio");
    visor("carpeta", ...PUBLICA, "--ruta", CARPETA);
    for (const a of ARCHIVOS) publicar(a);
    await publicador.page.goto(`${BASE}/visor/`);
    for (const a of ARCHIVOS) await expect(publicador.page.getByText(a.nombre, { exact: true }).first()).toBeVisible();
    // el estado sin miniatura se captura aparte, antes de abrir nada
    await detalleDe(publicador.page, ESTANQUES.nombre);
    await captura(publicador.page, "09_sin_miniatura_detalle");
    await publicador.page.getByRole("link", { name: "Emitir", exact: true }).click();
    await captura(publicador.page, "09_sin_miniatura_emitir");
    // M8: la etiqueta arriba a la izquierda, a 12 px, dentro de la vista, a 360 y 390
    for (const ancho of [360, 390]) {
      await publicador.page.setViewportSize({ width: ancho, height: 844 });
      const [vista, etiqueta, pie] = [await caja(publicador.page, ".col-vista .vista"), await caja(publicador.page, ".sin-mini"), await caja(publicador.page, ".pie-vista")];
      expect([Math.round(etiqueta.x - vista.x), Math.round(etiqueta.y - vista.y)], `${ancho}`).toEqual([12, 12]);
      expect(etiqueta.y + etiqueta.height).toBeLessThanOrEqual(pie.y);
      expect(etiqueta.x + etiqueta.width).toBeLessThanOrEqual(vista.x + vista.width);
    }
    await publicador.page.setViewportSize({ width: 1440, height: 900 });
  });

  await test.step("el publicador abre cada uno (no vacío) y quedan las miniaturas", async () => {
    const page = publicador.page;
    for (const a of ARCHIVOS) {
      const detalle = await detalleDe(page, a.nombre);
      // control negativo: con los datos bloqueados el mismo visor no llega a dibujar geometría ni guarda imagen
      const datos = a.modo === "puntos" ? /\/visor\/datos\/.*octree\.bin/ : /\/visor\/datos\/.*\.glb/;
      let bloqueados = 0;
      let enviadas = 0;
      const contar = (r: { url(): string; method(): string }) => void (r.url().includes("/visor/miniatura/") && r.method() === "POST" && enviadas++);
      page.on("request", contar);
      await page.route(datos, (ruta) => (bloqueados++, ruta.abort()));
      // si el visor no llega a pedir los datos, el fallo dice por qué (un error del guion no deja otra huella)
      const errores: string[] = [];
      const anotar = (e: Error) => void errores.push(e.message);
      page.on("pageerror", anotar);
      await page.getByRole("link", { name: "Abrir", exact: true }).click();
      // el mismo plazo que se le da al visor para abrir (`visorConContenido`): con SwiftShader en un equipo
      // cargado el primer pedido de datos puede tardar más que el plazo por defecto
      await expect.poll(() => (errores.length ? errores.join(" | ") : bloqueados > 0), { timeout: 90_000 }).toBe(true);
      page.off("pageerror", anotar);
      await page.waitForTimeout(3000);
      expect(await page.evaluate((m) => (window as any).__dibujado[m] as number, a.modo)).toBeLessThanOrEqual(MINIMO[a.modo]);
      expect(enviadas).toBe(0);
      if (a === NUBE) await captura(page, "10_error_de_datos");
      page.off("request", contar);
      await page.setViewportSize({ width: 1440, height: 900 });
      await page.unroute(datos);
      await page.goto(detalle);
      await guardarMiniatura(page, a, () => page.getByRole("link", { name: "Abrir", exact: true }).click());
      await expect(page.locator("#marca-agua")).toHaveCount(0); // control: quien publica no lleva marca
      await expect(page.locator("#responder")).toHaveCount(0); // ni responde desde el visor
      if (a === NUBE) await georreferenciaEnUnaLinea(page);
      await sinRutaDeLaPlataforma(page);
      await captura(page, `11_visor_publicador_${a.carpeta}`);
      await page.setViewportSize({ width: 1440, height: 900 });
    }
    await page.goto(`${BASE}/visor/`);
    await expect(page.locator(".arch img.m160")).toHaveCount(ARCHIVOS.length); // ninguna «Sin miniatura»
    await captura(page, "12_archivos_publicados");
    await page.goto("/inicio/");
    await captura(page, "13_inicio_publicador");
  });

  await test.step("el publicador emite a los tres, con mensaje; el rack lleva una versión nueva", async () => {
    const page = publicador.page;
    const emitir = async (nombre: string, mensaje: string, foto: string) => {
      const detalle = await detalleDe(page, nombre);
      await page.goto(detalle);
      // M3: un solo principal, «Emitir»
      await expect(page.locator(".acciones .principal")).toHaveText(["Emitir"]);
      await expect(page.locator(".acciones a")).toHaveText(["Emitir", "Abrir"]); // I4
      if (foto) {
        await captura(page, "14_detalle_por_emitir");
        await page.setViewportSize({ width: 1440, height: 900 });
        await rejillaContinua(page, "Detalle");
      }
      await page.getByRole("link", { name: "Emitir", exact: true }).click();
      for (const r of REVISORES) await page.getByRole("checkbox", { name: new RegExp(r.nombre) }).check();
      await page.locator("#msg").fill(mensaje);
      if (foto) {
        await captura(page, foto);
        await rejillaContinua(page, "Emitir");
      }
      await page.getByRole("button", { name: "Emitir a 3 personas" }).click();
      await expect(page.getByRole("link", { name: "Cerrar revisión" })).toBeVisible();
      await expect(page.locator(".acciones .principal")).toHaveText(["Abrir"]);
    };
    await emitir(NUBE.nombre, MENSAJE, "15_emitir");
    await emitir(RACK.nombre, "Líneas 201 a 204 del rack (FIXTURE).", "");
    publicar(RACK, "--nueva-version");
    await detalleDe(page, RACK.nombre);
    await guardarMiniatura(page, RACK, () => page.getByRole("link", { name: "Abrir", exact: true }).click());
    await emitir(RACK.nombre, "Se cambió la línea 203 (FIXTURE).", "");
    await expect(page.getByText("Reemplazada por la versión 2")).toBeVisible();
    await page.getByRole("link", { name: "Compartir con más personas" }).click();
    await captura(page, "16_compartir");
  });

  await test.step("el revisor ingresa, abre con marca de agua y responde desde el visor", async () => {
    const page = revisor.page;
    await ingresar(revisor, "fx-revisor");
    await expect(page).toHaveURL(/ingresar\/codigo/);
    await captura(page, "17_codigo");
    // el servidor no acepta dos veces el mismo paso de 30 s y tolera uno de adelanto
    await page.locator("#codigo").fill(codigoDe(revisor.secreto, Math.max(pasoActual(), revisor.paso + 1)));
    await page.locator("#codigo").press("Enter");
    await expect(page).toHaveURL(/inicio/);
    await captura(page, "18_inicio_revisor");
    await page.goto(`${BASE}/visor/`);
    await expect(page.locator(".arch img.m160")).toHaveCount(2); // solo lo emitido
    await captura(page, "19_archivos_revisor");
    // I2: «Abrir» y «Responder» en la misma línea a 1440
    await page.setViewportSize({ width: 1440, height: 900 });
    for (const fila of await page.locator(".arch .a-acc").all()) {
      const botones = await fila.locator("a").evaluateAll((a) => a.map((e) => Math.round(e.getBoundingClientRect().y)));
      expect(botones).toHaveLength(2);
      expect(botones[0]).toBe(botones[1]);
    }
    for (const a of [NUBE, RACK]) {
      await page.setViewportSize({ width: 1440, height: 900 });
      await page.goto(`${BASE}/visor/`);
      await page.getByRole("link", { name: `Abrir ${a.nombre}` }).click();
      const dibujado = await visorConContenido(page, a.modo);
      console.log(`${a.nombre}: ${dibujado} ${a.modo} en el dibujo más grande`);
      await expect(page.locator("#marca-agua")).toBeVisible();
      await expect(page.locator("#marca-agua text").first()).toContainText("fx-revisor");
      await sinRutaDeLaPlataforma(page);
      await captura(page, `20_visor_revisor_${a.carpeta}`);
      if (a === NUBE) await menuSinTapar(page);
      await page.setViewportSize({ width: 390, height: 844 });
      await page.locator("#btn-mas").click();
      await expect(page.locator("#mas #responder")).toBeVisible();
      if (CAPTURAS) await page.screenshot({ path: resolve(CAPTURAS, `21_visor_mas_${a.carpeta}_390.png`) });
      await page.locator("#btn-mas").click();
      await page.setViewportSize({ width: 1440, height: 900 });
      const [responder, copiar] = [await caja(page, "#seg-enlace #responder"), await caja(page, "#seg-enlace button")];
      expect(Math.abs(responder.y + responder.height / 2 - (copiar.y + copiar.height / 2))).toBeLessThanOrEqual(2);
      expect(responder.x + responder.width).toBeLessThanOrEqual(copiar.x);
      await page.locator("#seg-enlace #responder").click();
      await expect(page).toHaveURL(/revision/);
      if (a === NUBE) {
        await page.getByRole("button", { name: /Enviar respuesta/ }).click();
        await expect(page.getByRole("alert")).toBeVisible();
        await captura(page, "22_error_al_responder");
        await rejillaContinua(page, "Responder");
        // C4: al corregir se retira el aviso; enviar vacío otra vez lo muestra de nuevo
        await page.locator(".segmentos label", { hasText: "Con observaciones" }).click();
        await expect(page.locator("#resp-error")).toBeHidden();
        await expect(page.locator("input[name=resultado][aria-invalid], input[name=resultado][aria-describedby]")).toHaveCount(0);
        await page.getByRole("button", { name: /Enviar respuesta/ }).click();
        await expect(page.locator("#texto-error")).toBeVisible();
        await page.locator("#texto").fill("x");
        await expect(page.locator("#texto-error")).toBeHidden();
        await expect(page.locator("#texto")).toHaveAttribute("aria-describedby", "texto-nota");
        await expect(page.locator("#texto[aria-invalid]")).toHaveCount(0);
        await expect(page.locator(".campo.mal")).toHaveCount(0);
        await page.reload();
        await page.locator(".segmentos label", { hasText: "Con observaciones" }).click();
        await page.locator("#texto").fill("");
        await page.getByRole("button", { name: /Enviar respuesta/ }).click();
        await expect(page.locator("#texto-error")).toBeVisible();
      }
      await page.locator(".segmentos label", { hasText: "Con observaciones" }).click();
      await page.locator("#texto").fill(COMENTARIO);
      if (a === NUBE) await captura(page, "23_responder");
      await page.getByRole("button", { name: /Enviar respuesta/ }).click();
      await expect(page.getByRole("status")).toContainText("Respuesta enviada.");
    }
    expect((await page.goto(`${BASE}/visor/999999/detalle/`))!.status()).toBe(403);
    await captura(page, "24_403_archivo_ajeno");
    expect((await page.goto("/no-existe/"))!.status()).toBe(404);
    await captura(page, "24_404");
  });

  await test.step("el publicador ve la respuesta, cierra y revisa retirar", async () => {
    const page = publicador.page;
    await page.setViewportSize({ width: 1440, height: 900 });
    for (const a of [NUBE, RACK]) {
      await detalleDe(page, a.nombre);
      await expect(page.getByText("Con observaciones").first()).toBeVisible();
      await expect(page.getByText(COMENTARIO)).toBeVisible();
      if (a === NUBE) {
        await captura(page, "25_detalle_con_respuesta");
        await page.setViewportSize({ width: 1440, height: 900 });
        // B7: 8 px o más a la línea de arriba, con y sin respuesta
        const holguras = await page.locator(".p-fila").evaluateAll((filas) => filas.map((f) => Math.round(f.querySelector(".persona")!.getBoundingClientRect().top - f.getBoundingClientRect().top)));
        expect(holguras).toHaveLength(3);
        for (const h of holguras) expect(h).toBeGreaterThanOrEqual(8);
      }
      await page.getByRole("link", { name: "Cerrar revisión" }).click();
      if (a === NUBE) await captura(page, "26_cerrar");
      await page.getByRole("button", { name: "Cerrar revisión" }).click();
      await expect(page.getByRole("link", { name: "Reabrir" })).toBeVisible();
      await expect(page.getByText(/Cerrada el \d\d-\d\d-\d{4}/)).toBeVisible();
      if (a === NUBE) await captura(page, "27_detalle_cerrado");
    }
    await detalleDe(page, ESTANQUES.nombre);
    await page.getByRole("link", { name: "Retirar versión" }).click();
    await captura(page, "28_retirar");
    await rejillaContinua(page, "Retirar");
  });

  await test.step("Archivos con seis filas: peso de la página", async () => {
    const page = publicador.page;
    for (const a of ARCHIVOS) {
      const copia = `${a.nombre} (copia)`;
      visor("publicar", resolve(PAQUETES!, a.carpeta), ...PUBLICA, "--carpeta", CARPETA, "--nombre", copia);
      await detalleDe(page, copia);
      const guardada = page.waitForResponse(esMiniatura, { timeout: 120_000 });
      await page.getByRole("link", { name: "Abrir", exact: true }).click();
      expect((await guardada).status()).toBe(200);
    }
    // contexto sin caché: lo que baja quien entra por primera vez
    const limpio = await browser.newContext({ viewport: { width: 1440, height: 900 }, storageState: await publicador.contexto.storageState() });
    const otra = await limpio.newPage();
    const cuerpos: Promise<{ url: string; bytes: number }>[] = [];
    otra.on("response", (r) => void cuerpos.push(r.body().then((b) => ({ url: r.url(), bytes: b.length }), () => ({ url: r.url(), bytes: 0 }))));
    await otra.goto(`${BASE}/visor/`, { waitUntil: "networkidle" });
    await expect(otra.locator(".arch img.m160")).toHaveCount(6);
    const todo = await Promise.all(cuerpos);
    const suma = (f: (u: string) => boolean) => todo.filter((r) => f(r.url)).reduce((n, r) => n + r.bytes, 0);
    console.log(`Archivos, 6 filas: ${suma(() => true)} bytes en total, ${suma((u) => u.includes("/miniatura/"))} en miniaturas`);
    await limpio.close();
  });

  console.log(`miniaturas: ${pesos.join(", ")} bytes`);
  expect(errores).toEqual([]);
});
