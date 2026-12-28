// E2E de «Personas» e invitaciones (encargo 35-ext, X5): dos navegadores, a 1280 y 360 px. Invitar con teclado, aceptar, activar el
// segundo factor, ver el proyecto y quitar el acceso. Mide desborde y axe en ambos temas. El servidor de prueba no obliga el segundo
// factor (entra sin contraseña por `_e2e/login`): aquí se activa a mano para pasar por esa pantalla.
import { createHmac } from "node:crypto";
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import { desborde } from "./medidas";

const CARPETA = "capturas/gestion/e35";
const ETIQUETAS_AXE = ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa", "wcag22aa", "best-practice"];
const PERSONAS = "/proyectos/FX-P1/personas/";
const CLAVE = "frase de prueba del recorrido e2e"; // FIXTURE

// RFC 6238 (SHA-1, 30 s, 6 dígitos), como lo haría la aplicación del teléfono.
function totp(secreto: string): string {
  const bits = [...secreto].map((c) => "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567".indexOf(c).toString(2).padStart(5, "0")).join("");
  const clave = Buffer.from((bits.match(/.{8}/g) ?? []).map((b) => parseInt(b, 2)));
  const paso = Buffer.alloc(8);
  paso.writeBigUInt64BE(BigInt(Math.floor(Date.now() / 30000)));
  const mac = createHmac("sha1", clave).update(paso).digest();
  const i = mac[mac.length - 1]! & 0x0f;
  return String((mac.readUInt32BE(i) & 0x7fffffff) % 1_000_000).padStart(6, "0");
}

async function revisar(page: Page, nombre: string) {
  const { innerWidth, scrollWidth } = await desborde(page);
  expect(scrollWidth, `${nombre}: desborda`).toBeLessThanOrEqual(innerWidth);
  for (const esquema of ["light", "dark"] as const) {
    await page.emulateMedia({ colorScheme: esquema });
    // al cambiar de tema los botones transicionan el fondo: medir antes daría un contraste que nadie ve
    await page.waitForFunction(() => document.getAnimations().every((a) => a.playState === "finished"));
    const r = await new AxeBuilder({ page }).withTags(ETIQUETAS_AXE).analyze();
    expect(r.passes.length, "axe no evaluó nada").toBeGreaterThan(5);
    expect(
      r.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(" | ")}`),
      `${nombre} ${esquema}`,
    ).toEqual([]);
    await page.screenshot({ path: `${CARPETA}/${nombre}-${esquema}.png`, fullPage: true });
  }
  await page.emulateMedia({ colorScheme: "light" });
}

for (const ancho of [1280, 360]) {
  test(`${ancho} px: invitar, aceptar, ver el proyecto y quitar`, async ({ browser, baseURL }) => {
    const usuario = `fx-e2e-${ancho}`;
    const opciones = { baseURL, viewport: { width: ancho, height: 800 } };
    const admin = await (await browser.newContext(opciones)).newPage();
    const invitado = await (await browser.newContext(opciones)).newPage();

    await admin.goto(`/_e2e/login/fx-administrador/?next=${encodeURIComponent(PERSONAS)}`);
    await expect(admin.getByRole("heading", { level: 1 })).toHaveText("Personas");
    await revisar(admin, `personas-${ancho}`);

    await admin.getByRole("link", { name: "Invitar persona" }).focus();
    await admin.keyboard.press("Enter");
    await admin.getByLabel("Nombre").focus();
    await admin.keyboard.type("Persona E2E FIXTURE");
    await admin.keyboard.press("Tab");
    await admin.keyboard.type(usuario);
    await admin.keyboard.press("Tab");
    await admin.keyboard.press("t"); // Topógrafo
    await revisar(admin, `invitar-${ancho}`);
    await admin.getByRole("button", { name: "Crear enlace" }).focus();
    await admin.keyboard.press("Enter");
    await expect(admin.getByRole("heading", { level: 1 })).toHaveText("Enlace creado");
    const enlace = await admin.getByLabel("Enlace de invitación").inputValue();
    await revisar(admin, `enlace-${ancho}`);

    await invitado.goto(enlace);
    await expect(invitado).toHaveURL(/\/invitacion\/$/); // el código salió de la barra de direcciones
    await revisar(invitado, `aceptar-${ancho}`);
    await invitado.getByLabel("Contraseña", { exact: true }).focus();
    await invitado.keyboard.type(CLAVE);
    await invitado.keyboard.press("Tab");
    await invitado.keyboard.type(CLAVE);
    await invitado.keyboard.press("Enter");
    await expect(invitado).toHaveURL(/\/inicio\/$/);

    await invitado.goto("/cuenta/segundo-factor/");
    await revisar(invitado, `segundo-factor-${ancho}`);
    const secreto = ((await invitado.locator(".cuenta__clave").textContent()) ?? "").replaceAll(" ", "").trim();
    await invitado.getByLabel("Código de 6 dígitos").fill(totp(secreto));
    await invitado.keyboard.press("Enter");
    await expect(invitado).toHaveURL(/\/inicio\/$/);
    await invitado.goto("/proyectos/FX-P1/");
    await expect(invitado.getByText("Su rol: Topógrafo").first()).toBeAttached();

    await admin.goto(PERSONAS);
    await admin.getByRole("link", { name: `Quitar acceso a ${usuario}` }).click();
    await revisar(admin, `quitar-${ancho}`);
    await admin.getByRole("button", { name: "Quitar acceso" }).click();
    await expect(admin.getByRole("status").first()).toContainText("ya no tiene acceso");
    const respuesta = await invitado.reload();
    expect(respuesta?.status()).toBe(404);

    await invitado.context().close();
    await admin.context().close();
  });
}
