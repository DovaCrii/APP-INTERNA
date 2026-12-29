// Revisión de diseño del encargo 35: filas de «Personas» a 360 px, controles de 44 px, menú según la sesión, portapapeles
// rechazado, y las capturas de las pantallas que faltaban (1280 y 360 px, claro y oscuro, con axe).
import { expect, test, type Browser, type Page } from "@playwright/test";
import { revisar, totp } from "./cuentas";

const PERSONAS = "/proyectos/FX-P1/personas/";
const CLAVE = "frase de prueba del recorrido e2e"; // FIXTURE
const TEMPORAL = process.env.JEJ_FX_CLAVE ?? "";

const entrar = (page: Page, usuario: string, ruta: string) => page.goto(`/_e2e/login/${usuario}/?next=${encodeURIComponent(ruta)}`);

/** Alto en px de los botones visibles del contenido que no llegan a 44. */
const bajos = (page: Page) =>
  page.locator("main").locator("button:visible, a.boton:visible").evaluateAll((els) =>
    els.map((e) => ({ texto: e.textContent?.trim(), alto: e.getBoundingClientRect().height })).filter((b) => b.alto < 43.5),
  );

/** Botones de una tabla que se salen de su fila. */
const fueraDeFila = (page: Page) =>
  page.locator(".personas tbody tr").evaluateAll((filas) =>
    filas.flatMap((tr) => {
      const f = tr.getBoundingClientRect();
      return [...tr.querySelectorAll("a.boton, button")]
        .filter((b) => {
          const r = b.getBoundingClientRect();
          return r.top < f.top - 0.5 || r.bottom > f.bottom + 0.5 || r.right > f.right + 0.5;
        })
        .map((b) => b.textContent?.trim());
    }),
  );

async function invitar(admin: Page, usuario: string): Promise<string> {
  await entrar(admin, "fx-administrador", `${PERSONAS}invitar/`);
  await admin.getByLabel("Nombre").fill("Persona de diseño FIXTURE");
  await admin.getByLabel("Usuario").fill(usuario);
  await admin.getByRole("button", { name: "Crear enlace" }).click();
  return admin.getByLabel("Enlace de invitación").inputValue();
}

const pagina = async (browser: Browser, baseURL: string | undefined, ancho: number) =>
  (await browser.newContext({ baseURL, viewport: { width: ancho, height: 800 } })).newPage();

for (const ancho of [1280, 360]) {
  test(`${ancho} px: pantallas de cuentas y personas`, async ({ browser, baseURL }) => {
    const admin = await pagina(browser, baseURL, ancho);
    const medir = async (nombre: string) => {
      if (ancho === 360) expect(await bajos(admin), `${nombre}: botones de menos de 44 px`).toEqual([]);
      await revisar(admin, `${nombre}-${ancho}`);
    };

    await invitar(admin, `fx-pendiente-${ancho}`);
    await medir("diseno-enlace");

    await admin.goto(PERSONAS);
    await expect(admin.getByText("Desactivada").first()).toBeVisible();
    await expect(admin.getByRole("button", { name: `Anular la invitación de fx-pendiente-${ancho}` })).toBeVisible();
    expect(await fueraDeFila(admin), "botones fuera de su fila").toEqual([]);
    await medir("diseno-personas");

    await admin.getByRole("link", { name: "Cambiar rol de fx-especialista" }).click();
    await medir("rol");

    await admin.goto(`${PERSONAS}invitar/`);
    await expect(admin.getByLabel("Rol en este proyecto")).toHaveValue("TOPOGRAFO");
    await medir("invitar");
    await admin.goto(`${PERSONAS}agregar/`);
    await expect(admin.getByLabel("Rol en este proyecto")).toHaveValue("TOPOGRAFO");
    await medir("agregar");
    await admin.getByLabel("Usuario").fill("fx-no-existe");
    await admin.getByRole("button", { name: "Agregar" }).click();
    await expect(admin.getByRole("alert")).toBeVisible();
    await medir("agregar-error");

    await admin.goto(PERSONAS);
    await admin.getByRole("link", { name: "Quitar acceso a fx-modelador" }).click();
    await expect(admin.getByText(/Tiene \d+ incidencias? abiertas? a su nombre\./)).toBeVisible();
    await medir("quitar-incidencias");

    await admin.goto("/cuenta/contrasena/");
    await medir("contrasena-voluntaria");

    const invitado = await pagina(browser, baseURL, ancho);
    await invitado.goto("/invitacion/?t=inventado");
    await expect(invitado.getByRole("heading", { level: 1 })).toHaveText("Este enlace no sirve");
    if (ancho === 360) expect(await bajos(invitado)).toEqual([]);
    await revisar(invitado, `enlace-invalido-${ancho}`);

    await invitado.goto(await invitar(admin, `fx-factor-${ancho}`));
    await invitado.getByLabel("Contraseña", { exact: true }).fill(CLAVE);
    await invitado.getByLabel("Repita la contraseña").fill(CLAVE);
    await invitado.getByRole("button", { name: "Crear cuenta" }).click();
    await invitado.goto("/cuenta/segundo-factor/");
    await expect(invitado.getByRole("link", { name: "Cancelar" })).toBeVisible();
    if (ancho === 360) expect(await bajos(invitado)).toEqual([]);
    await revisar(invitado, `factor-voluntario-${ancho}`);
    const secreto = ((await invitado.locator(".cuenta__clave").textContent()) ?? "").replaceAll(" ", "").trim();
    await invitado.getByLabel("Código de 6 dígitos").fill(totp(secreto));
    await invitado.keyboard.press("Enter");
    await expect(invitado.getByText("Segundo factor activo")).toBeVisible();
    await revisar(invitado, `factor-activo-${ancho}`);

    await invitado.context().close();
    await admin.context().close();
  });
}

test("el menú ofrece «Segundo factor» en sesión normal y no en sesión limitada", async ({ page }) => {
  const enlace = page.locator(".menu-usuario__panel").getByRole("link", { name: "Segundo factor" });
  await entrar(page, "fx-administrador", "/inicio/");
  await page.locator(".menu-usuario > summary").click();
  await expect(enlace).toBeVisible();

  await page.context().clearCookies();
  await page.goto("/ingresar/");
  await page.locator("#us").fill("fx-temporal-menu");
  await page.locator("#cl").fill(TEMPORAL);
  await page.keyboard.press("Enter");
  await expect(page).toHaveURL(/\/cuenta\/contrasena\//);
  await page.locator(".menu-usuario > summary").click();
  await expect(page.getByRole("button", { name: "Cerrar sesión" }).first()).toBeVisible();
  await expect(enlace).toHaveCount(0);
});

test("si el portapapeles rechaza, el aviso se ve y el enlace queda seleccionado", async ({ page }) => {
  await page.addInitScript(() => {
    Object.defineProperty(navigator, "clipboard", { configurable: true, value: { writeText: () => Promise.reject(new Error("FIXTURE")) } });
  });
  const enlace = await invitar(page, "fx-portapapeles");
  await page.getByRole("button", { name: "Copiar enlace" }).click();
  await expect(page.locator("[data-copia-aviso]")).toHaveText("No se pudo copiar. Selecciónelo y cópielo.");
  await expect(page.locator("[data-copia-aviso]")).toBeVisible();
  expect(await page.evaluate(() => window.getSelection()?.toString())).toBe(enlace);
});

test("al copiar bien, el aviso «Copiado» se ve", async ({ page }) => {
  await page.addInitScript(() => {
    Object.defineProperty(navigator, "clipboard", { configurable: true, value: { writeText: () => Promise.resolve() } });
  });
  await invitar(page, "fx-copiado");
  await expect(page.locator("[data-copia-aviso]")).toHaveText(""); // control: antes de copiar no hay aviso
  await page.getByRole("button", { name: "Copiar enlace" }).click();
  await expect(page.locator("[data-copia-aviso]")).toHaveText("Copiado");
  await expect(page.locator("[data-copia-aviso]")).toBeVisible();
});
