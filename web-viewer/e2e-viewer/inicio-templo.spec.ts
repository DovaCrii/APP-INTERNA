// E61 T5: Inicio con el templo de fondo, contra el servidor FIXTURE (`viewer_fx.py servir --vacio`).
// Usa una cuenta y un proyecto propios (FX-TPL), para no alterar los de `recorrido.spec.ts`; publica en él la nube
// FIXTURE, así Inicio trae ficha destacada con botones. Sin paquetes la prueba se omite.
import { execFileSync } from "node:child_process";
import { createHmac } from "node:crypto";
import { existsSync, mkdirSync } from "node:fs";
import { delimiter, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { expect, test, type Browser, type BrowserContextOptions, type Page } from "@playwright/test";

const RAIZ = fileURLToPath(new URL("../..", import.meta.url));
const PAQUETES = process.env.JEJ_VIEWER_PAQUETES;
const CLAVE = process.env.JEJ_FX_CLAVE!;
const USUARIO = "fx-templo";
const ADMINISTRA = "fx-templo-admin";
const SIN_PROYECTO = "fx-templo-nueva";
const CAPTURAS = process.env.JEJ_CAPTURAS_INICIO;
const ANCHOS = [[1440, 900], [1280, 800], [390, 844]] as const;
const DATOS = /templo[^/]*\.bin/;

test.skip(!PAQUETES || !existsSync(resolve(PAQUETES, "nube/paquete.json")), "faltan los paquetes FIXTURE (JEJ_VIEWER_PAQUETES)");

function manage(...args: string[]): void {
  execFileSync(process.env.JEJ_PYTHON ?? "python", ["manage.py", ...args], {
    cwd: resolve(RAIZ, "server"),
    env: { ...process.env, DJANGO_SETTINGS_MODULE: "config.settings.viewer_fx", PYTHONUTF8: "1", PYTHONDONTWRITEBYTECODE: "1", PYTHONPATH: [resolve(RAIZ, "server"), resolve(RAIZ, "worker")].join(delimiter) },
    stdio: "pipe",
  });
}

const SIEMBRA = `
import os
from accounts import servicios
from accounts.models import User
from projects import services
p = services.crear("FX-TPL", "Templo FX", unidad="METRO", fuente="FIXTURE", usuario_so="viewer-fx")
u = servicios.crear_con_clave("${USUARIO}", os.environ["JEJ_FX_CLAVE"], nombre="Templo FX", usuario_so="viewer-fx")
servicios.asignar(u, p, "COORDINADOR", usuario_so="viewer-fx")
a = servicios.crear_con_clave("${ADMINISTRA}", os.environ["JEJ_FX_CLAVE"], nombre="Administra Templo FX", usuario_so="viewer-fx")
servicios.asignar(a, p, "ADMIN", usuario_so="viewer-fx")
servicios.nombrar_administrador(a, usuario_so="viewer-fx")  # atiende las cuentas por asignar (ADR 0055)
# cuenta del registro libre: sin tipo ni proyecto («por asignar»)
n = User(username="${SIN_PROYECTO}", first_name="Cuenta Nueva FIXTURE", tipo=None)
n.set_password(os.environ["JEJ_FX_CLAVE"])
n.save()
`;

/** Segundo factor (RFC 6238, el mismo de accounts.totp). */
function codigoDe(secreto: string): string {
  const alfabeto = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";
  const bits = [...secreto].map((c) => alfabeto.indexOf(c).toString(2).padStart(5, "0")).join("");
  const clave = Buffer.from(bits.match(/.{8}/g)!.map((b) => parseInt(b, 2)));
  const contador = Buffer.alloc(8);
  contador.writeBigUInt64BE(BigInt(Math.floor(Date.now() / 30_000)));
  const mac = createHmac("sha1", clave).update(contador).digest();
  return String((mac.readUInt32BE(mac[19] & 0x0f) & 0x7fffffff) % 1_000_000).padStart(6, "0");
}

let sesion: BrowserContextOptions["storageState"];
let base = "";

test.beforeAll(async ({ browser }, info) => {
  base = info.project.use.baseURL!;
  manage("shell", "-v", "0", "-c", SIEMBRA);
  const en = ["--proyecto", "FX-TPL", "--usuario", USUARIO];
  manage("visor", "carpeta", ...en, "--ruta", "01 Templo");
  manage("visor", "publicar", resolve(PAQUETES!, "nube"), ...en, "--carpeta", "01 Templo", "--nombre", "Nube del templo");
  sesion = await entrar(browser, USUARIO);
});

/** Ingresa, activa el segundo factor y devuelve la sesión. */
async function entrar(browser: Browser, usuario: string): Promise<BrowserContextOptions["storageState"]> {
  const contexto = await browser.newContext({ baseURL: base });
  const page = await contexto.newPage();
  await page.goto("/ingresar/");
  await page.locator("#us").fill(usuario);
  await page.locator("#cl").fill(CLAVE);
  await page.getByRole("button", { name: "Ingresar" }).click();
  await expect(page).toHaveURL(/segundo-factor/);
  const secreto = (await page.locator("[data-copia-nombre=clave]").getAttribute("data-copia"))!;
  await page.locator("#codigo").fill(codigoDe(secreto));
  await page.getByRole("button", { name: "Activar" }).click();
  await expect(page).not.toHaveURL(/segundo-factor/);
  const estado = await contexto.storageState();
  await contexto.close();
  return estado;
}

/** Página con la sesión, que anota violaciones de CSP, cuadros de la nube, saltos de diseño, errores y pedidos. */
async function abrir(browser: Browser, ancho: number, alto: number, opciones: BrowserContextOptions = {}) {
  const contexto = await browser.newContext({ baseURL: base, viewport: { width: ancho, height: alto }, storageState: sesion, ...opciones });
  await contexto.addInitScript(() => {
    const w = window as any;
    w.__csp = [];
    w.__cuadros = 0;
    w.__cls = 0;
    addEventListener("securitypolicyviolation", (e) => w.__csp.push(`${e.violatedDirective} ${e.blockedURI}`));
    new PerformanceObserver((lista) => {
      for (const e of lista.getEntries() as any[]) if (!e.hadRecentInput) w.__cls += e.value;
    }).observe({ type: "layout-shift", buffered: true });
    const gl = WebGL2RenderingContext.prototype as any;
    const original = gl.drawArrays;
    gl.drawArrays = function (this: WebGL2RenderingContext, modo: number, desde: number, n: number) {
      if (modo === 0) w.__cuadros++;
      return original.call(this, modo, desde, n);
    };
  });
  const page = await contexto.newPage();
  const errores: string[] = [];
  const pedidos: string[] = [];
  page.on("pageerror", (e) => errores.push(e.message));
  page.on("request", (r) => void pedidos.push(r.url()));
  return { contexto, page, errores, pedidos };
}

const cuadros = (page: Page) => page.evaluate(() => (window as any).__cuadros as number);
const imagenVisible = (page: Page) =>
  page.locator("#templo img").evaluate((i: HTMLImageElement) => i.complete && i.naturalWidth > 0 && getComputedStyle(i).visibility === "visible");

/** Mayor gris (Rec. 709) del fondo bajo cualquier texto visible, con el texto oculto. Deja la página alterada. */
async function grisBajoTexto(page: Page): Promise<{ gris: number; cajas: number }> {
  const cajas = await page.evaluate(() => {
    const salida: number[][] = [];
    const nodos = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
    for (let n = nodos.nextNode(); n; n = nodos.nextNode()) {
      const padre = n.parentElement!;
      if (!n.textContent!.trim() || padre.closest(".oculto, .saltar, script")) continue;
      const rango = document.createRange();
      rango.selectNodeContents(n);
      for (const r of rango.getClientRects()) {
        const [x0, y0] = [Math.max(0, r.left), Math.max(0, r.top)];
        const [x1, y1] = [Math.min(innerWidth, r.right), Math.min(innerHeight, r.bottom)];
        // solo lo que de verdad se ve: lo que queda detrás de la barra inferior o de la cabecera no cuenta
        const encima = document.elementFromPoint((x0 + x1) / 2, (y0 + y1) / 2);
        if (x1 - x0 >= 2 && y1 - y0 >= 2 && encima && (encima.contains(padre) || padre.contains(encima))) salida.push([x0, y0, x1, y1]);
      }
    }
    for (const e of document.querySelectorAll<HTMLElement | SVGElement>("body *")) {
      e.style.transition = "none";
      e.style.color = "transparent";
      e.style.setProperty("-webkit-text-fill-color", "transparent");
      if (e.tagName === "text") e.style.fill = "transparent";
    }
    return salida;
  });
  const png = (await page.screenshot({ animations: "disabled" })).toString("base64");
  const gris = await page.evaluate(async ([b64, lista]) => {
    const bytes = Uint8Array.from(atob(b64 as string), (c) => c.charCodeAt(0));
    const imagen = await createImageBitmap(new Blob([bytes], { type: "image/png" }));
    const lienzo = new OffscreenCanvas(imagen.width, imagen.height);
    const g = lienzo.getContext("2d")!;
    g.drawImage(imagen, 0, 0);
    let peor = 0;
    for (const [x0, y0, x1, y1] of lista as number[][]) {
      const d = g.getImageData(Math.ceil(x0), Math.ceil(y0), Math.max(1, Math.floor(x1 - x0) - 1), Math.max(1, Math.floor(y1 - y0) - 1)).data;
      for (let i = 0; i < d.length; i += 4) peor = Math.max(peor, 0.2126 * d[i] + 0.7152 * d[i + 1] + 0.0722 * d[i + 2]);
    }
    return peor;
  }, [png, cajas] as const);
  return { gris, cajas: cajas.length };
}

for (const [ancho, alto] of ANCHOS) {
  test(`Inicio a ${ancho}: peso, estabilidad, tamaño, contraste, CSP y reposo`, async ({ browser }) => {
    const tel = ancho < 760;
    const { contexto, page, errores, pedidos } = await abrir(browser, ancho, alto);
    const respuesta = await page.goto("/inicio/", { waitUntil: "load" });
    expect(respuesta!.headers()["content-security-policy"]).toContain("default-src 'self'");

    // peso del fondo antes de `load`
    const previos = await page.evaluate(() => {
      const fin = (performance.getEntriesByType("navigation")[0] as PerformanceNavigationTiming).loadEventStart;
      return (performance.getEntriesByType("resource") as PerformanceResourceTiming[])
        .filter((r) => r.name.includes("templo") && r.responseEnd <= fin)
        .map((r) => ({ nombre: r.name.split("/").pop()!, bytes: r.encodedBodySize }));
    });
    const peso = previos.reduce((s, r) => s + r.bytes, 0);
    console.log(`fondo antes de load a ${ancho}: ${peso} bytes (${previos.map((r) => r.nombre).join(", ")})`);
    expect(previos.some((r) => r.nombre.endsWith(".webp"))).toBe(true);
    expect(previos.some((r) => r.nombre.endsWith(".bin"))).toBe(false);
    expect(peso).toBeLessThanOrEqual(tel ? 75_000 : 175_000);

    if (tel) {
      await page.waitForTimeout(3000);
      expect(pedidos.filter((u) => DATOS.test(u))).toEqual([]);
      await expect(page.locator("#templo")).not.toHaveClass(/vivo/);
      expect(await imagenVisible(page)).toBe(true);
    } else {
      await expect(page.locator("#templo")).toHaveClass(/vivo/, { timeout: 90_000 });
      await page.waitForTimeout(6000);
      const antes = await cuadros(page);
      expect(antes).toBeGreaterThan(0);
      await page.waitForTimeout(2000);
      expect(await cuadros(page), "sin cuadros nuevos con el cursor quieto").toBe(antes);
      await page.mouse.move(200, 300);
      await expect.poll(() => cuadros(page), { message: "mover sí dibuja" }).toBeGreaterThan(antes);
    }

    expect(await page.evaluate(() => (window as any).__cls as number)).toBeLessThanOrEqual(0.01);
    expect(await page.evaluate(() => {
      const m = document.getElementById("mundo")!;
      return Math.max(m.scrollWidth - m.clientWidth, document.documentElement.scrollWidth - innerWidth);
    })).toBeLessThanOrEqual(0);
    const botones = await page.locator("#mundo .boton, #mundo button").all();
    expect(botones.length).toBeGreaterThanOrEqual(2);
    for (const b of botones) {
      const caja = (await b.boundingBox())!;
      expect(Math.min(caja.width, caja.height)).toBeGreaterThanOrEqual(44);
    }

    expect(errores).toEqual([]);
    expect(await page.evaluate(() => (window as any).__csp as string[])).toEqual([]);
    expect(pedidos.filter((u) => !u.startsWith(base) && !u.startsWith("blob:"))).toEqual([]);

    for (const abajo of [false, true]) {
      await page.goto("/inicio/", { waitUntil: "load" });
      if (!tel) await expect(page.locator("#templo")).toHaveClass(/vivo/, { timeout: 90_000 });
      if (abajo) await page.locator("#mundo").evaluate((m) => (m.scrollTop = m.scrollHeight));
      await page.waitForTimeout(800);
      const m = await grisBajoTexto(page);
      console.log(`gris bajo texto a ${ancho}${abajo ? " al final" : ""}: ${m.gris.toFixed(1)} en ${m.cajas} cajas`);
      expect(m.cajas).toBeGreaterThan(5);
      expect(m.gris).toBeLessThanOrEqual(80);
    }
    // control negativo: sin paneles y sobre fondo blanco, el mismo medidor falla
    await page.goto("/inicio/", { waitUntil: "load" });
    await page.evaluate(() => {
      document.getElementById("templo")!.style.background = "#fff";
      for (const e of document.querySelectorAll<HTMLElement>("#mundo .cuadro, #mundo section")) e.style.background = "transparent";
    });
    expect((await grisBajoTexto(page)).gris).toBeGreaterThan(80);

    // control negativo: un script en línea queda bloqueado y se registra
    await page.goto("/inicio/");
    await page.evaluate(() => {
      const s = document.createElement("script");
      s.textContent = "window.__inyectado = 1";
      document.body.append(s);
    });
    await expect.poll(() => page.evaluate(() => (window as any).__csp.length as number)).toBeGreaterThan(0);
    expect(await page.evaluate(() => (window as any).__inyectado)).toBeUndefined();
    await contexto.close();
  });
}

test("al desplazar, el templo queda fijo y se atenúa sin violar la CSP", async ({ browser }) => {
  const { contexto, page } = await abrir(browser, 390, 460); // baja: la página tiene que poder desplazarse 300 px
  await page.goto("/inicio/", { waitUntil: "load" });
  const antes = await page.locator("#templo").boundingBox();
  await page.locator("#mundo").evaluate((m) => (m.scrollTop = 300));
  await expect.poll(() => page.locator("#templo").evaluate((t) => Number(getComputedStyle(t).opacity))).toBeCloseTo(0.35, 2);
  expect(await page.locator("#templo").boundingBox()).toEqual(antes);
  expect(await page.evaluate(() => (window as any).__csp as string[])).toEqual([]);
  await contexto.close();
});

test("sin movimiento, sin WebGL2 o sin datos queda la imagen, sin errores; Archivos no pide el templo", async ({ browser }) => {
  const quieto = await abrir(browser, 1440, 900, { reducedMotion: "reduce" });
  await quieto.page.goto("/inicio/", { waitUntil: "load" });
  await quieto.page.waitForTimeout(3000);
  expect(quieto.pedidos.filter((u) => DATOS.test(u))).toEqual([]);
  expect(await imagenVisible(quieto.page)).toBe(true);
  expect(quieto.errores).toEqual([]);
  quieto.pedidos.length = 0;
  await quieto.page.goto("/proyectos/FX-TPL/visor/", { waitUntil: "load" });
  expect(quieto.pedidos.filter((u) => u.includes("templo."))).toEqual([]);
  expect(quieto.pedidos.filter((u) => u.includes("templo_"))).toEqual([]);
  await quieto.contexto.close();

  const sinGl = await abrir(browser, 1440, 900);
  await sinGl.contexto.addInitScript(() => {
    const original = HTMLCanvasElement.prototype.getContext;
    HTMLCanvasElement.prototype.getContext = function (this: HTMLCanvasElement, tipo: string, ...resto: unknown[]) {
      return tipo === "webgl2" ? null : (original as any).call(this, tipo, ...resto);
    } as typeof original;
  });
  await sinGl.page.goto("/inicio/", { waitUntil: "load" });
  await sinGl.page.waitForTimeout(3000);
  expect(sinGl.pedidos.filter((u) => DATOS.test(u))).toEqual([]);
  expect(await imagenVisible(sinGl.page)).toBe(true);
  expect(sinGl.errores).toEqual([]);
  await sinGl.contexto.close();

  const sinDatos = await abrir(browser, 1440, 900);
  await sinDatos.page.route(DATOS, (r) => r.fulfill({ status: 404, body: "" }));
  await sinDatos.page.goto("/inicio/", { waitUntil: "load" });
  await expect.poll(() => sinDatos.pedidos.filter((u) => DATOS.test(u)).length).toBe(1);
  await sinDatos.page.waitForTimeout(2000);
  await expect(sinDatos.page.locator("#templo")).not.toHaveClass(/vivo/);
  expect(await imagenVisible(sinDatos.page)).toBe(true);
  expect(sinDatos.errores).toEqual([]);
  await sinDatos.contexto.close();
});

test("sin proyecto y cuentas por asignar se leen sobre el templo", async ({ browser }) => {
  const nueva = await entrar(browser, SIN_PROYECTO);
  const admin = await entrar(browser, ADMINISTRA);
  if (CAPTURAS) mkdirSync(CAPTURAS, { recursive: true });
  const vistas = [["destacado", sesion], ["sin_proyecto", nueva], ["admin_por_asignar", admin]] as const;
  let asignarUrl = "";
  for (const [ancho, alto] of [[1440, 900], [390, 844]] as const) {
    for (const [nombre, estado] of vistas) {
      const { contexto, page, errores } = await abrir(browser, ancho, alto, { storageState: estado });
      for (const abajo of [false, true]) {
        await page.goto("/inicio/", { waitUntil: "load" });
        if (ancho >= 760) await expect(page.locator("#templo")).toHaveClass(/vivo/, { timeout: 90_000 });
        await page.waitForTimeout(6000);
        if (nombre === "sin_proyecto") {
          const [aviso, usuario] = [page.locator(".dest .grande"), page.locator(".dest .grande + p")];
          await expect(usuario).toContainText(SIN_PROYECTO);
          const [a, u] = [(await aviso.boundingBox())!, (await usuario.boundingBox())!];
          expect(u.y - (a.y + a.height), "separación entre las dos líneas").toBeGreaterThanOrEqual(8);
        }
        if (nombre === "admin_por_asignar") {
          await expect(page.locator("#cuentas")).toContainText(SIN_PROYECTO);
          asignarUrl = (await page.locator("#cuentas a").first().getAttribute("href"))!;
        }
        if (abajo) await page.locator("#mundo").evaluate((m) => (m.scrollTop = m.scrollHeight));
        await page.waitForTimeout(800);
        if (CAPTURAS && (!abajo || ancho < 760)) await page.screenshot({ path: resolve(CAPTURAS, `inicio_${nombre}_${ancho}${abajo ? "_fin" : ""}.png`) });
        const m = await grisBajoTexto(page);
        console.log(`gris bajo texto, ${nombre} a ${ancho}${abajo ? " al final" : ""}: ${m.gris.toFixed(1)} en ${m.cajas} cajas`);
        expect(m.cajas).toBeGreaterThan(5);
        expect(m.gris).toBeLessThanOrEqual(80);
      }
      expect(errores).toEqual([]);
      expect(await page.evaluate(() => (window as any).__csp as string[])).toEqual([]);
      await contexto.close();
    }
  }
  // el aviso de Inicio también va en panel; de paso la cuenta queda atendida y no llega a `recorrido.spec.ts`
  manage("shell", "-v", "0", "-c", `from accounts.models import User; User.objects.filter(username="${SIN_PROYECTO}").update(is_active=False)`);
  const { contexto, page } = await abrir(browser, 1440, 900, { storageState: admin });
  await page.goto(asignarUrl, { waitUntil: "load" });
  await expect(page.locator(".dest .aviso-ok")).toHaveText("Esa cuenta ya fue atendida.");
  await page.waitForTimeout(800);
  expect((await grisBajoTexto(page)).gris).toBeLessThanOrEqual(80);
  await contexto.close();
});
