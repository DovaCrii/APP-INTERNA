// E2E de cambio de clave y código (encargo 35, T9): ingreso REAL con clave temporal, cambio obligado, activación del segundo factor,
// salida y nuevo ingreso con código, a 1280 y 360 px y con teclado. El servidor de prueba no obliga el segundo factor: se activa a mano.
import { expect, test, type Page } from "@playwright/test";
import { revisar, totp } from "./cuentas";

const TEMPORAL = process.env.JEJ_FX_CLAVE ?? "";
const NUEVA = "frase nueva del recorrido de cuenta"; // FIXTURE

async function ingresar(page: Page, usuario: string, clave: string) {
  await page.goto("/ingresar/");
  await page.locator("#us").focus();
  await page.keyboard.type(usuario);
  await page.keyboard.press("Tab");
  await page.keyboard.type(clave);
  await page.keyboard.press("Enter");
}

for (const ancho of [1280, 360]) {
  test(`${ancho} px: clave temporal, cambio, segundo factor e ingreso con código`, async ({ page }) => {
    expect(TEMPORAL.length, "falta JEJ_FX_CLAVE").toBeGreaterThan(10);
    await page.setViewportSize({ width: ancho, height: 800 });
    const usuario = `fx-temporal-${ancho}`;

    await ingresar(page, usuario, TEMPORAL);
    await expect(page).toHaveURL(/\/cuenta\/contrasena\//);
    await page.goto("/inicio/"); // obligada: no hay otra pantalla
    await expect(page).toHaveURL(/\/cuenta\/contrasena\//);
    await revisar(page, `contrasena-${ancho}`);

    await page.getByLabel("Contraseña actual").focus();
    await page.keyboard.type("no es la clave");
    await page.keyboard.press("Tab");
    await page.keyboard.type(NUEVA);
    await page.keyboard.press("Tab");
    await page.keyboard.type(NUEVA);
    await page.keyboard.press("Enter");
    await expect(page.getByLabel("Contraseña actual")).toBeFocused();
    await revisar(page, `contrasena-error-${ancho}`);

    await page.keyboard.type(TEMPORAL);
    await page.keyboard.press("Tab");
    await page.keyboard.type(NUEVA);
    await page.keyboard.press("Tab");
    await page.keyboard.type(NUEVA);
    await page.keyboard.press("Enter");
    await expect(page).toHaveURL(/\/inicio\/$/);

    await page.goto("/cuenta/segundo-factor/");
    const secreto = ((await page.locator(".cuenta__clave").textContent()) ?? "").replaceAll(" ", "").trim();
    await page.getByLabel("Código de 6 dígitos").focus();
    await page.keyboard.type(totp(secreto));
    await page.keyboard.press("Enter");
    // voluntaria (el servidor de prueba no la obliga): vuelve a la misma pantalla
    await expect(page.getByRole("status").filter({ hasText: "Segundo factor activo" })).toBeVisible();

    await page.locator(".menu-usuario summary").click();
    await page.getByRole("button", { name: "Cerrar sesión" }).click();
    await ingresar(page, usuario, NUEVA);
    await expect(page).toHaveURL(/\/ingresar\/codigo\/$/);
    await revisar(page, `codigo-${ancho}`);
    await page.getByLabel("Código de 6 dígitos").focus();
    await page.keyboard.type("00000x");
    await page.keyboard.press("Enter");
    await expect(page.getByRole("alert")).toContainText("Código incorrecto");
    await revisar(page, `codigo-error-${ancho}`);
    await page.getByLabel("Código de 6 dígitos").focus();
    await page.keyboard.press("Control+A");
    await page.keyboard.type(totp(secreto, 1)); // el paso de la activación ya se usó
    await page.keyboard.press("Enter");
    await expect(page).toHaveURL(/\/inicio\/$/);
  });
}
