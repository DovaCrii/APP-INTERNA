// E66: subida desde la web en el navegador, contra el servidor FIXTURE (`viewer_fx.py servir --vacio`).
// Cuenta y proyecto propios (FX-CAR). Cubre lo que las pruebas de Django no alcanzan: reintentos ante cortes,
// diálogo de cancelar y textos de `carga.js`. Sube el octree FIXTURE; sin paquetes la prueba se omite.
import { execFileSync } from "node:child_process";
import { createHash, createHmac } from "node:crypto";
import { existsSync, readFileSync } from "node:fs";
import { delimiter, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { expect, test, type Page, type Route } from "@playwright/test";

const RAIZ = fileURLToPath(new URL("../..", import.meta.url));
const PAQUETES = process.env.JEJ_VIEWER_PAQUETES;
const CLAVE = process.env.JEJ_FX_CLAVE!;
const OCTREE = ["paquete.json", "metadata.json", "hierarchy.bin", "octree.bin"];
const PARTES = "**/visor/cargas/*/parte/";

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
from projects import services
p = services.crear("FX-CAR", "Carga FX", usuario_so="viewer-fx")
u = servicios.crear_con_clave("fx-car", os.environ["JEJ_FX_CLAVE"], nombre="Carga FX", usuario_so="viewer-fx")
servicios.asignar(u, p, "COORDINADOR", usuario_so="viewer-fx")
`;

// segundo factor (RFC 6238, el mismo de accounts.totp)
function codigoDe(secreto: string, paso: number): string {
  const alfabeto = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";
  const bits = [...secreto].map((c) => alfabeto.indexOf(c).toString(2).padStart(5, "0")).join("");
  const clave = Buffer.from(bits.match(/.{8}/g)!.map((b) => parseInt(b, 2)));
  const contador = Buffer.alloc(8);
  contador.writeBigUInt64BE(BigInt(paso));
  const mac = createHmac("sha1", clave).update(contador).digest();
  return String((mac.readUInt32BE(mac[19] & 0x0f) & 0x7fffffff) % 1_000_000).padStart(6, "0");
}

async function ingresar(page: Page): Promise<void> {
  await page.goto("/ingresar/");
  await page.locator("#us").fill("fx-car");
  await page.locator("#cl").fill(CLAVE);
  await page.getByRole("button", { name: "Ingresar" }).click();
  await expect(page).toHaveURL(/segundo-factor/);
  const secreto = (await page.locator("[data-copia-nombre=clave]").getAttribute("data-copia"))!;
  await page.locator("#codigo").fill(codigoDe(secreto, Math.floor(Date.now() / 30_000)));
  await page.getByRole("button", { name: "Activar" }).click();
  await expect(page).not.toHaveURL(/segundo-factor/);
}

const fila = (page: Page, nombre: string) => page.locator(`li[data-nombre="${nombre}"]`);
const octree = () => OCTREE.map((n) => resolve(PAQUETES!, "nube", n));
const sha = (ruta: string) => createHash("sha256").update(readFileSync(ruta)).digest("hex");

async function subirOctree(page: Page, nombre: string): Promise<void> {
  await page.locator("#tipo").selectOption("OCTREE");
  await page.locator("#archivo").setInputFiles(octree());
  if (await page.locator("#carpeta").count()) await page.locator("#carpeta").selectOption("");
  await page.locator("#carpeta-nueva").fill("01 Nubes");
  await page.locator("#nombre-archivo").fill(nombre);
  await page.locator("#prueba").check();
  await page.getByRole("button", { name: "Subir" }).click();
}

/** Deja pasar las partes salvo la número `n`, que responde 422 (no se reintenta): queda a medias. */
async function detenerEn(page: Page, n: number): Promise<void> {
  let partes = 0;
  await page.route(PARTES, (route: Route) =>
    ++partes === n
      ? route.fulfill({ status: 422, contentType: "application/json", body: '{"error":"Detenida FIXTURE."}' })
      : route.continue(),
  );
}

test("carga: rechazo por contenido, cortes de red y confirmación al cancelar", async ({ page }) => {
  manage("shell", "-v", "0", "-c", SIEMBRA);
  await ingresar(page);
  await page.goto("/proyectos/FX-CAR/cargar/");
  const dialogo = page.locator("#dialogo-cancelar");
  const aviso = page.locator("[data-error]");

  await test.step("contenido falso: queda cancelada y no sugiere reanudar", async () => {
    await page.locator("#archivo").setInputFiles({ name: "falso.laz", mimeType: "application/octet-stream", buffer: Buffer.from("PK\u0003\u0004 FIXTURE") });
    await page.locator("#carpeta-nueva").fill("01 Nubes");
    await page.locator("#nombre-archivo").fill("Falsa");
    await page.locator("#unidad").selectOption("METRO");
    await page.locator("#fuente").fill("FIXTURE");
    await page.locator("#prueba").check();
    await page.getByRole("button", { name: "Subir" }).click();
    await expect(aviso).toContainText("no corresponde");
    await expect(aviso).not.toContainText("Reanudar");
    await expect(page.locator("details.anteriores li[data-nombre=Falsa]")).toContainText("Cancelada");
  });

  await test.step("dos cortes separados: reintenta sola y el archivo llega igual", async () => {
    let partes = 0;
    await page.route(PARTES, (route) => (++partes === 2 || partes === 5 ? route.abort("connectionreset") : route.continue()));
    await subirOctree(page, "Patio FX");
    await expect(fila(page, "Patio FX")).toContainText("Sin conexión, reintentando");
    await expect(fila(page, "Patio FX")).toContainText("En cola", { timeout: 90_000 });
    await expect(aviso).toBeHidden();
    expect(partes).toBeGreaterThan(5); // hubo una parte después del segundo corte
    await page.unroute(PARTES);
    const id = (await fila(page, "Patio FX").getAttribute("data-carga"))!;
    const recibido = resolve(RAIZ, "server/.local/sofosviewer_fx/cargas/recibiendo", id, "octree.bin");
    expect(sha(recibido)).toBe(sha(resolve(PAQUETES!, "nube/octree.bin")));
  });

  await test.step("sin nada recibido se cancela sin preguntar", async () => {
    await detenerEn(page, 1);
    await subirOctree(page, "Nula");
    await expect(fila(page, "Nula")).toContainText("Subida incompleta: 0 %");
    await page.unroute(PARTES);
    await fila(page, "Nula").getByRole("button", { name: /^Cancelar/ }).click();
    await expect(page.locator("details.anteriores li[data-nombre=Nula]")).toContainText("Cancelada");
    await expect(dialogo).toBeHidden();
  });

  await test.step("con datos recibidos pregunta: Esc no cancela y el refresco no cierra", async () => {
    await detenerEn(page, 5); // ya dentro de octree.bin: el avance es mayor que 0
    await subirOctree(page, "Parcial");
    await expect(fila(page, "Parcial")).toContainText(/Subida incompleta: [1-9]\d* %/);
    await page.unroute(PARTES);
    const boton = fila(page, "Parcial").getByRole("button", { name: /^Cancelar/ });
    await boton.click();
    await expect(dialogo).toContainText("¿Cancelar la carga de Parcial?");
    await expect(dialogo.getByRole("button", { name: "Seguir con la carga" })).toBeFocused();
    await page.keyboard.press("Escape");
    await expect(dialogo).toBeHidden();
    await expect(boton).toBeFocused();
    await expect(fila(page, "Parcial")).toContainText("Subida incompleta");

    await boton.click();
    manage("visor_cola", "--una-vez"); // publica «Patio FX»: la consulta periódica cambia la lista
    await expect(fila(page, "Patio FX")).toContainText("Por emitir", { timeout: 20_000 });
    await expect(dialogo).toBeVisible();
    await dialogo.getByRole("button", { name: "Cancelar la carga" }).click();
    await expect(page.locator("details.anteriores li[data-nombre=Parcial]")).toContainText("Cancelada");
  });

  await test.step("una fallida se descarta, con el mismo diálogo", async () => {
    await detenerEn(page, 2);
    await subirOctree(page, "Fallida");
    await expect(fila(page, "Fallida")).toContainText("Subida incompleta");
    await page.unroute(PARTES);
    manage("shell", "-v", "0", "-c", 'from visor.models import Carga; Carga.objects.filter(nombre="Fallida").update(estado="FALLO", motivo="Motivo FIXTURE")');
    await page.reload();
    await fila(page, "Fallida").getByRole("button", { name: /^Descartar/ }).click();
    await expect(dialogo).toContainText("¿Descartar la carga de Fallida?");
    await dialogo.getByRole("button", { name: "Cancelar la carga" }).click();
    await expect(page.locator("details.anteriores li[data-nombre=Fallida]")).toContainText("Cancelada");
  });
});
