// Notas ancladas (ADR 0057) contra el servidor real: quien revisa crea en la versión 1, quien publica resuelve una y
// emite la 2, y quien revisa ve la otra como «De la versión 1». El paquete IFC es sintético (FIXTURE).
import { execFileSync } from "node:child_process";
import { createHmac } from "node:crypto";
import { mkdirSync, mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { delimiter, dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { expect, test, type Browser, type Page } from "@playwright/test";
import { armarPaquete } from "../e2e/util-paquete";

const RAIZ = fileURLToPath(new URL("../..", import.meta.url));
const CLAVE = process.env.JEJ_FX_CLAVE!;
// proyecto y cuentas propios: la suite comparte un servidor y el recorrido crea los suyos en FX-P1
const PROYECTO = "FX-NOTAS";
const BASE = `/proyectos/${PROYECTO}`;
const CARPETA = "01 Notas FX";
const NOMBRE = "Modelo de notas FX";
const EN = ["--proyecto", PROYECTO, "--usuario", "fx-notas-publica"];

function manage(...args: string[]): void {
  execFileSync(process.env.JEJ_PYTHON ?? "python", ["manage.py", ...args], {
    cwd: resolve(RAIZ, "server"),
    stdio: ["ignore", "ignore", "inherit"],
    env: {
      ...process.env,
      DJANGO_SETTINGS_MODULE: "config.settings.viewer_fx",
      PYTHONPATH: [resolve(RAIZ, "server"), resolve(RAIZ, "worker")].join(delimiter),
      PYTHONUTF8: "1",
      PYTHONNOUSERSITE: "1",
      PYTHONDONTWRITEBYTECODE: "1",
    },
  });
}

const CUENTAS = `
import os
from accounts import servicios
from projects import services
p = services.crear("${PROYECTO}", "Notas FX", unidad="METRO", fuente="FIXTURE sintética", usuario_so="viewer-fx")
for usuario, nombre, rol in (("fx-notas-publica", "Publica Notas FX", "COORDINADOR"), ("fx-notas-revisa", "Revisa Notas FX", "REVISOR")):
    u = servicios.crear_con_clave(usuario, os.environ["JEJ_FX_CLAVE"], nombre=nombre, usuario_so="viewer-fx")
    servicios.asignar(u, p, rol, usuario_so="viewer-fx")
`;

function paquete(): string {
  const { m, archivos } = armarPaquete("IFC");
  m.origen = { ...m.origen, tamano_bytes: 1024, unidad_lineal: { nombre: "metro", factor_a_m: 1, fuente: "FIXTURE" } };
  // lo que el contrato exige y el paquete de las pruebas del visor no trae
  m.herramientas = [{ nombre: "FIXTURE", version: "0" }];
  m.ifc = { ...m.ifc, formato: "3DTILES_1_1_GLB", esquema: "IFC4", distancia_max_al_origen_m: 7, elementos_con_geometria_adim: m.ifc.elementos_publicados_adim + m.ifc.omitidos.length };
  const carpeta = mkdtempSync(join(tmpdir(), "fx-notas-"));
  archivos["paquete.json"] = Buffer.from(JSON.stringify(m));
  for (const [ruta, datos] of Object.entries(archivos)) {
    mkdirSync(dirname(join(carpeta, ruta)), { recursive: true });
    writeFileSync(join(carpeta, ruta), datos);
  }
  return carpeta;
}

/** Código del segundo factor (RFC 6238), como en el recorrido. */
function codigoDe(secreto: string): string {
  const alfabeto = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";
  const bits = [...secreto].map((c) => alfabeto.indexOf(c).toString(2).padStart(5, "0")).join("");
  const clave = Buffer.from(bits.match(/.{8}/g)!.map((b) => parseInt(b, 2)));
  const contador = Buffer.alloc(8);
  contador.writeBigUInt64BE(BigInt(Math.floor(Date.now() / 30_000)));
  const mac = createHmac("sha1", clave).update(contador).digest();
  return String((mac.readUInt32BE(mac[19] & 0x0f) & 0x7fffffff) % 1_000_000).padStart(6, "0");
}

async function persona(browser: Browser, usuario: string): Promise<Page> {
  const page = await (await browser.newContext({ viewport: { width: 1440, height: 900 } })).newPage();
  await page.goto("/ingresar/");
  await page.locator("#us").fill(usuario);
  await page.locator("#cl").fill(CLAVE);
  await page.getByRole("button", { name: "Ingresar" }).click();
  await expect(page).toHaveURL(/segundo-factor/);
  const secreto = (await page.locator("[data-copia-nombre=clave]").getAttribute("data-copia"))!;
  await page.locator("#codigo").fill(codigoDe(secreto));
  await page.getByRole("button", { name: "Activar" }).click();
  await expect(page).not.toHaveURL(/segundo-factor/);
  return page;
}

async function abrirVisor(page: Page, url: string): Promise<void> {
  await page.goto(url);
  await expect(page.locator("#visor")).toHaveAttribute("data-cargando", "false", { timeout: 90_000 });
  await page.locator("#riel-7").click();
}

const panel = (page: Page) => page.locator("#sec-7");

test("una nota de la versión 1 sigue a la vista en la 2", async ({ browser }) => {
  manage("shell", "-v", "0", "-c", CUENTAS);
  manage("visor", "carpeta", ...EN, "--ruta", CARPETA);
  const origen = paquete();
  const publicar = (...extra: string[]) => manage("visor", "publicar", origen, ...EN, "--carpeta", CARPETA, "--nombre", NOMBRE, ...extra);
  publicar();

  const publicador = await persona(browser, "fx-notas-publica");
  const revisor = await persona(browser, "fx-notas-revisa");

  let detalle = "";
  const emitir = async (version: number) => {
    await publicador.goto(`${BASE}/visor/`);
    await publicador.locator("summary", { hasText: `de ${NOMBRE}` }).click();
    await publicador.getByRole("link", { name: `Detalle de ${NOMBRE}` }).click();
    await publicador.waitForURL(/\/detalle\//);
    detalle = publicador.url().split("?")[0];
    await publicador.goto(`${detalle}?version=${version}`);
    await publicador.getByRole("link", { name: "Emitir", exact: true }).click();
    if (version === 2) await expect(publicador.locator("#al-emitir")).toContainText("Hay 1 nota abierta de versiones anteriores. No se cierra sola.");
    await publicador.getByRole("checkbox", { name: /Revisa Notas FX/ }).check();
    await publicador.getByRole("button", { name: "Emitir a 1 persona" }).click();
    await publicador.waitForURL(/\/detalle\//);
  };
  await emitir(1);
  const archivo = /\/(\d+)\/detalle\//.exec(detalle)![1];
  const abrir = (version: number) => `${BASE}/visor/${archivo}/?version=${version}`;

  await test.step("quien revisa crea dos notas en la versión 1", async () => {
    await revisor.goto(`${BASE}/visor/`);
    await revisor.getByRole("link", { name: /^Abrir/ }).first().click();
    await revisor.waitForURL(/\/visor\/\d+/);
    await expect(revisor.locator("#visor")).toHaveAttribute("data-cargando", "false", { timeout: 90_000 });
    await revisor.locator("#riel-7").click();
    for (const texto of ["Primera nota FIXTURE", "Segunda nota FIXTURE"]) {
      // una nota de elemento: se elige en la lista de elementos
      await revisor.locator("#riel").getByRole("button", { name: /^Elementos/ }).click();
      await revisor.getByLabel("Buscar elemento").fill("Columna");
      await revisor.getByRole("button", { name: /Columna C-01/ }).first().click();
      await revisor.getByRole("button", { name: "Crear nota" }).click();
      await revisor.getByLabel("Nota *").fill(texto);
      await panel(revisor).getByRole("button", { name: "Enviar" }).click();
      await expect(panel(revisor)).toContainText(texto);
    }
  });

  await test.step("quien publica ve las dos, resuelve una y emite la versión 2", async () => {
    await abrirVisor(publicador, abrir(1));
    const filas = panel(publicador).getByRole("list", { name: "Notas" }).getByRole("listitem");
    await expect(filas).toHaveCount(2);
    await filas.filter({ hasText: "Primera nota FIXTURE" }).getByRole("button").click();
    await panel(publicador).getByRole("button", { name: "Resolver" }).click();
    await panel(publicador).getByRole("button", { name: "Resolver" }).click();
    await expect(panel(publicador).getByRole("heading", { name: /· Resuelta$/ })).toBeVisible();
    publicar("--nueva-version");
    await emitir(2);
  });

  await test.step("quien revisa ve la otra como «De la versión 1»", async () => {
    await abrirVisor(revisor, abrir(2));
    const filas = panel(revisor).getByRole("list", { name: "Notas" }).getByRole("listitem");
    await expect(filas).toHaveCount(1);
    await expect(filas.first()).toContainText("De la versión 1");
    await expect(filas.first()).toContainText("Encontrado en esta versión");
    await expect(filas.first()).toContainText("Segunda nota FIXTURE");
  });
});
