// E2E de «Personas» e invitaciones (encargo 35-ext, X5): dos navegadores, a 1280 y 360 px. Invitar con teclado, aceptar, activar el
// segundo factor, ver el proyecto y quitar el acceso. Mide desborde y axe en ambos temas. El servidor de prueba no obliga el segundo
// factor (entra sin contraseña por `_e2e/login`): aquí se activa a mano para pasar por esa pantalla.
import { expect, test } from "@playwright/test";
import { revisar, totp } from "./cuentas";

const PERSONAS = "/proyectos/FX-P1/personas/";
const CLAVE = "frase de prueba del recorrido e2e"; // FIXTURE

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
    await expect(invitado.getByText("Segundo factor activo")).toBeVisible();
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
