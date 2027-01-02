// Notas ancladas (ADR 0057). Paquetes sintéticos (FIXTURE); el servidor de notas se simula con `page.route`.
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import { GUIDS, servirPaquete } from "./util-paquete";

const URL_NOTAS = "/notas/fx/";
const TOKEN = "FIXTURE-token";
const CAPTURAS = process.env.CAPTURAS_NOTAS;

const captura = async (page: Page, nombre: string) => {
  if (CAPTURAS) await page.screenshot({ path: `${CAPTURAS}/${nombre}.png` });
};

interface Servidor {
  notas: any[];
  pedidos: Array<{ url: string; cuerpo: any; csrf: string | null }>;
  crear: boolean;
  publica: boolean;
  /** "red": el POST no responde; un número: ese estado al pedir la lista. */
  falla: "red" | null;
  fallaLista: number | null;
  /** Respuesta propia a un POST (puede cambiar `notas` antes); null sigue con la simulada. */
  responder?: (ruta: string, cuerpo: any) => { status: number; error?: string } | null;
  demora?: number;
}

const fila = (extra: Record<string, unknown>) => ({
  id: "00000000-0000-4000-8000-000000000001",
  codigo: "N-000001",
  estado: "ABIERTA",
  compartida: false,
  propia: true,
  rev: 1,
  version: 2,
  fecha: "2027-01-01 10:00",
  texto: "Nota FIXTURE",
  ancla: { tipo: "PUNTO", punto_local_m: [1, 1, 4] },
  vista: { posicion_local_m: [6, -8, 12], mira_local_m: [6, 1, 2], paralela: false },
  origen_local_m: [0, 0, 0],
  mismo_sistema: true,
  historial: [],
  acciones: [],
  autor: "revisor.fixture",
  ...extra,
});

async function abrir(page: Page, tipo: "NUBE" | "IFC", inicial: Partial<Servidor> = {}): Promise<Servidor> {
  const s: Servidor = { notas: [], pedidos: [], crear: true, publica: false, falla: null, fallaLista: null, ...inicial };
  await servirPaquete(page, tipo);
  await page.route(/\/visor\.html/, async (route) => {
    const r = await route.fetch();
    const html = (await r.text()).replace('<div id="visor"', `<div id="visor" data-notas="${URL_NOTAS}"`);
    await route.fulfill({ response: r, body: html.replace("<body>", `<body><input type="hidden" name="csrfmiddlewaretoken" value="${TOKEN}">`) });
  });
  await page.route(`**${URL_NOTAS}**`, async (route) => {
    const req = route.request();
    if (req.method() === "GET") {
      if (s.fallaLista) return route.fulfill({ status: s.fallaLista, body: "{}" });
      return route.fulfill({ json: { version: 2, crear: s.crear, publica: s.publica, notas: s.notas } });
    }
    const ruta = new URL(req.url()).pathname.slice(URL_NOTAS.length);
    const cuerpo = req.postDataJSON();
    s.pedidos.push({ url: ruta, cuerpo, csrf: await req.headerValue("x-csrftoken") });
    if (s.falla === "red") return route.abort();
    if (s.demora) await new Promise((listo) => setTimeout(listo, s.demora));
    const propia = s.responder?.(ruta, cuerpo);
    if (propia) return route.fulfill({ status: propia.status, json: { error: propia.error ?? "FIXTURE" } });
    if (!ruta) {
      const acciones = cuerpo.enviar ? [] : ["editar", "enviar", "borrar"];
      const ancla = cuerpo.ancla.elementos ? { ...cuerpo.ancla, elementos: [{ global_id: cuerpo.ancla.elementos[0].global_id, clase_ifc: "IfcColumn", nombre: "Columna C-01" }] } : cuerpo.ancla;
      s.notas.push(fila({ id: cuerpo.id, codigo: "N-00000A", texto: cuerpo.texto, ancla, vista: cuerpo.vista, estado: cuerpo.enviar ? "ABIERTA" : "BORRADOR", acciones }));
      return route.fulfill({ status: 201, json: { id: cuerpo.id } });
    }
    const [id, accion] = ruta.split("/");
    const n = s.notas.find((x) => x.id === id);
    if (accion === "resolver") Object.assign(n, { estado: "RESUELTA", rev: n.rev + 1, acciones: ["reabrir"] });
    return route.fulfill({ json: { id, borrada: false } });
  });
  await page.goto("/visor.html?paquete=fx");
  await expect(page.locator("#visor")).toHaveAttribute("data-cargando", "false");
  return s;
}

const panelNotas = (page: Page) => page.locator("#sec-7");
const abrirNotas = async (page: Page) => {
  const b = page.locator("#riel-7");
  if (!(await b.isVisible())) await page.locator("#btn-panel").click(); // teléfono
  if ((await b.getAttribute("aria-pressed")) !== "true") await b.click();
};

/** Píxel de página donde se ve un punto dado en metros locales. */
const pixel = (page: Page, local: readonly number[]) =>
  page.evaluate((p) => {
    const v = (window as any).__visorDatos;
    const c = v.m.caja_local_m;
    const w = v.nav.pos.clone().set(...p.map((x: number, i: number) => x * 1000 - ((c.min[i] + c.max[i]) / 2) * 1000));
    w.project(v.esc.camara);
    const r = v.esc.canvas.getBoundingClientRect();
    return [r.left + ((w.x + 1) / 2) * r.width, r.top + ((1 - w.y) / 2) * r.height] as [number, number];
  }, [...local]);

const planta = async (page: Page) => {
  await page.getByRole("button", { name: "Planta" }).click();
  await expect(page.locator("#estado")).toBeHidden();
};

test("sin notas, se marca un punto, se envía con el token y queda el pin", async ({ page }) => {
  const s = await abrir(page, "IFC");
  await abrirNotas(page);
  await expect(panelNotas(page)).toContainText("Todavía no hay notas. Marque un punto, un elemento o una medida.");
  await captura(page, "vacio_1280");
  await planta(page);
  await panelNotas(page).getByRole("button", { name: "Nueva nota en un punto" }).click();
  await expect(page.locator("#guia")).toContainText("Nota: toque un punto");
  await page.mouse.click(...(await pixel(page, [1, 1, 4])));
  await expect(panelNotas(page).getByRole("heading", { name: "Nueva nota" })).toBeVisible();
  await expect(panelNotas(page)).toContainText("Ancla: Punto X ");
  await page.getByLabel("Nota *").fill("<script>window.__inyectado=1</script> FIXTURE");
  await expect(panelNotas(page)).toContainText("/ 500");
  await captura(page, "formulario_punto_1280");
  await panelNotas(page).getByRole("button", { name: "Enviar" }).click();
  await expect(panelNotas(page).getByRole("heading", { name: "N-00000A · Abierta" })).toBeVisible();
  // el texto es un dato: se muestra tal cual y no se ejecuta
  await expect(panelNotas(page)).toContainText("<script>window.__inyectado=1</script> FIXTURE");
  expect(await page.evaluate(() => (window as any).__inyectado)).toBeUndefined();
  expect(s.pedidos).toHaveLength(1);
  expect(s.pedidos[0].csrf).toBe(TOKEN);
  expect(s.pedidos[0].cuerpo.enviar).toBe(true);
  const ancla = s.pedidos[0].cuerpo.ancla;
  expect(ancla.tipo).toBe("PUNTO");
  ancla.punto_local_m.forEach((v: number, i: number) => expect(v).toBeCloseTo([1, 1, 4][i], 0));
  await expect(page.locator("#pines .pin")).toBeVisible();
  await expect(page.locator("#pines .pin")).toHaveAccessibleName("N-00000A, Abierta, Punto");
  await expect(page.locator("#riel-7")).toContainText("1");
  await captura(page, "detalle_autor_1280");
});

test("si no se envía, el texto sigue y cancelar pide confirmar", async ({ page }) => {
  await abrir(page, "IFC", { falla: "red" });
  await abrirNotas(page);
  await planta(page);
  await panelNotas(page).getByRole("button", { name: "Nueva nota en un punto" }).click();
  await page.mouse.click(...(await pixel(page, [1, 1, 4])));
  await page.getByLabel("Nota *").fill("Texto FIXTURE que no se pierde");
  await panelNotas(page).getByRole("button", { name: "Enviar" }).click();
  await expect(panelNotas(page).getByRole("alert")).toHaveText("No se envió. Su texto sigue aquí.");
  await expect(panelNotas(page).getByRole("alert")).toBeFocused();
  await expect(page.getByLabel("Nota *")).toHaveValue("Texto FIXTURE que no se pierde");
  await captura(page, "error_de_envio_1280");
  await panelNotas(page).getByRole("button", { name: "Cancelar" }).click();
  await expect(panelNotas(page)).toContainText("¿Salir sin guardar el texto?");
  await panelNotas(page).getByRole("button", { name: "Seguir escribiendo" }).click();
  await expect(page.getByLabel("Nota *")).toHaveValue("Texto FIXTURE que no se pierde");
});

const nav = (page: Page) => page.evaluate(() => {
  const v = (window as any).__visorDatos.nav;
  return { distancia: v.distancia as number, pos: v.pos.toArray() as number[] };
});
const centro = async (page: Page, s = "#pines .pin") => {
  const leer = async () => {
    const c = (await page.locator(s).first().boundingBox())!;
    return [c.x + c.width / 2, c.y + c.height / 2] as const;
  };
  // el pin se recoloca al dibujar: tras mover la cámara se espera a que quede quieto
  for (let antes = await leer(); ; ) {
    await page.waitForTimeout(200);
    const ahora = await leer();
    if (ahora[0] === antes[0] && ahora[1] === antes[1]) return ahora;
    antes = ahora;
  }
};
const elegida = (page: Page) => panelNotas(page).getByRole("heading", { name: "N-000001 · Abierta" });

test("los pines no bloquean la navegación: rueda y arrastre llegan al visor; clic y Enter eligen", async ({ page }) => {
  await abrir(page, "IFC", { notas: [fila({})] });
  await planta(page);
  const pin = page.locator("#pines .pin");
  await expect(pin).toHaveCSS("pointer-events", "none");
  await expect(pin).toHaveCSS("width", "28px");
  let [x, y] = await centro(page);
  await page.mouse.move(x, y);
  await expect(page.locator("#lienzo")).toHaveCSS("cursor", "pointer");
  await expect(page.locator("#lienzo")).toHaveAttribute("title", "N-000001, Abierta, Punto");
  await page.mouse.move(x + 200, y + 150);
  await expect(page.locator("#lienzo")).not.toHaveAttribute("title");
  const antes = await nav(page);
  await page.mouse.move(x, y);
  await page.mouse.wheel(0, -200);
  await expect.poll(async () => (await nav(page)).distancia).not.toBeCloseTo(antes.distancia, 3);
  await expect(pin).toBeVisible();
  [x, y] = await centro(page);
  const quieto = await nav(page);
  await page.mouse.move(x, y);
  await page.mouse.down();
  await page.mouse.move(x + 90, y + 60, { steps: 5 });
  await page.mouse.up();
  await expect.poll(async () => (await nav(page)).pos).not.toEqual(quieto.pos);
  await expect(elegida(page)).toHaveCount(0);
  await planta(page);
  await page.mouse.click(...(await centro(page)));
  await expect(elegida(page)).toBeVisible();
  await panelNotas(page).getByRole("button", { name: "‹ Notas" }).click();
  await pin.focus();
  await page.keyboard.press("Enter");
  await expect(elegida(page)).toBeVisible();
});

test("al medir o marcar, el clic sobre un pin toma el punto", async ({ page }) => {
  await abrir(page, "IFC", { notas: [fila({})] });
  await planta(page);
  await page.getByRole("button", { name: "Medir" }).first().click();
  await page.mouse.click(...(await centro(page)));
  await page.mouse.click(...(await pixel(page, [11, 1, 4])));
  expect(await page.evaluate(() => (window as any).__visorDatos.mediciones.lista.length)).toBe(1);
  await expect(elegida(page)).toHaveCount(0);
  await page.keyboard.press("Escape");
  await abrirNotas(page);
  await panelNotas(page).getByRole("button", { name: "Nueva nota en un punto" }).click();
  await page.mouse.click(...(await centro(page)));
  await expect(panelNotas(page).getByRole("heading", { name: "Nueva nota" })).toBeVisible();
});

test.describe("toque", () => {
  test.use({ viewport: { width: 390, height: 844 }, hasTouch: true });
  test("un toque a 18 px del centro del pin elige la nota", async ({ page }) => {
    await abrir(page, "IFC", { notas: [fila({})] });
    await expect(page.locator("#pines .pin")).toBeVisible();
    const [x, y] = await centro(page);
    await page.touchscreen.tap(x + 18, y);
    await expect(elegida(page)).toBeVisible();
  });
});

const borrador = () => fila({ estado: "BORRADOR", acciones: ["editar", "enviar", "borrar"], texto: "Guardado FIXTURE" });
const ESCRITO = "Escrito FIXTURE que no se pierde";
const abrirDetalle = async (page: Page) => {
  await abrirNotas(page);
  const todas = panelNotas(page).getByRole("button", { name: /^Todas/ });
  await todas.click();
  await panelNotas(page).getByRole("list", { name: "Notas" }).getByRole("button").first().click();
};

const CONFLICTOS = [
  ["editable", { texto: "De otra pestaña FIXTURE", rev: 2 }, "La nota cambió en otra pestaña o equipo. Guardado ahora: «De otra pestaña FIXTURE». Su texto sigue aquí; si guarda o envía, reemplazará lo guardado."],
  ["ya enviada", { estado: "ABIERTA", acciones: ["descartar"], rev: 2 }, "La nota N-000001 ya se envió y no se puede cambiar. Su texto sigue aquí: cópielo si lo necesita."],
  ["borrador cerrado", { acciones: ["borrar"], rev: 2 }, "Este borrador ya no se puede editar. Su texto sigue aquí: cópielo si lo necesita."],
] as const;
for (const [caso, cambio, mensaje] of CONFLICTOS)
  test(`409 al guardar, ${caso}`, async ({ page }) => {
    const s = await abrir(page, "IFC", { notas: [borrador()] });
    s.responder = () => {
      Object.assign(s.notas[0], cambio);
      return { status: 409 };
    };
    await abrirDetalle(page);
    await panelNotas(page).getByRole("button", { name: "Editar" }).click();
    await page.getByLabel("Nota *").fill(ESCRITO);
    await panelNotas(page).getByRole("button", { name: "Guardar borrador" }).click();
    await expect(panelNotas(page).getByRole("alert")).toHaveText(mensaje);
    await expect(page.getByLabel("Nota *")).toHaveValue(ESCRITO);
    await captura(page, `409_${caso.replace(" ", "_")}_1280`);
  });

for (const [caso, fallaLista, mensaje, sigue] of [
  ["sigue en la lista", null, "La revisión se cerró o ya no tiene acceso. No se guardó: copie su texto si lo necesita.", true],
  ["ya no está en la lista", null, "Este borrador ya no está disponible: puede haberse borrado en otra pestaña o equipo. No se guardó: copie su texto si lo necesita."],
  ["y la lista también da 404", 404, "La revisión se cerró o ya no tiene acceso. No se guardó: copie su texto si lo necesita."],
] as const)
  test(`404 al guardar, el borrador ${caso}`, async ({ page }) => {
    const s = await abrir(page, "IFC", { notas: [borrador()] });
    s.responder = () => {
      if (!sigue) s.notas.length = 0;
      s.fallaLista = fallaLista;
      return { status: 404 };
    };
    await abrirDetalle(page);
    await panelNotas(page).getByRole("button", { name: "Editar" }).click();
    await page.getByLabel("Nota *").fill(ESCRITO);
    await panelNotas(page).getByRole("button", { name: "Guardar borrador" }).click();
    await expect(panelNotas(page).getByRole("alert")).toHaveText(mensaje);
    await expect(panelNotas(page).getByRole("alert")).toBeFocused();
    await expect(page.getByLabel("Nota *")).toHaveValue(ESCRITO);
  });

for (const [status, mensaje] of [
  [404, "La revisión se cerró o ya no tiene acceso. No se guardó: copie su texto si lo necesita."],
  [401, "Su sesión venció. No se guardó: copie su texto antes de ingresar de nuevo."],
] as const)
  test(`${status} al enviar: lo dice y no pierde el texto`, async ({ page }) => {
    await abrir(page, "IFC", { responder: () => ({ status }) });
    await abrirNotas(page);
    await planta(page);
    await panelNotas(page).getByRole("button", { name: "Nueva nota en un punto" }).click();
    await page.mouse.click(...(await pixel(page, [1, 1, 4])));
    await page.getByLabel("Nota *").fill(ESCRITO);
    await panelNotas(page).getByRole("button", { name: "Enviar" }).click();
    await expect(panelNotas(page).getByRole("alert")).toHaveText(mensaje);
    await expect(page.getByLabel("Nota *")).toHaveValue(ESCRITO);
    await captura(page, `${status}_al_enviar_1280`);
  });

test("un 409 al cerrar conserva el motivo; si ya no se puede, queda a la vista", async ({ page }) => {
  const s = await abrir(page, "IFC", { publica: true, notas: [fila({ acciones: ["resolver", "descartar"] })] });
  s.responder = () => {
    s.notas[0].rev = 2;
    return { status: 409, error: "La nota cambió. Revise su estado actual." };
  };
  await abrirDetalle(page);
  await panelNotas(page).getByRole("button", { name: "Descartar" }).click();
  await page.getByLabel("Motivo *").fill("Motivo FIXTURE");
  await panelNotas(page).getByRole("button", { name: "Descartar" }).click();
  await expect(panelNotas(page).getByRole("alert")).toHaveText("La nota cambió. Revise su estado actual.");
  await expect(page.getByLabel("Motivo *")).toHaveValue("Motivo FIXTURE");
  s.responder = () => {
    Object.assign(s.notas[0], { estado: "RESUELTA", rev: 3, acciones: ["reabrir"] });
    return { status: 409, error: "La nota cambió. Revise su estado actual." };
  };
  await panelNotas(page).getByRole("button", { name: "Descartar" }).click();
  await expect(page.getByLabel("Motivo *")).toHaveCount(0);
  await expect(panelNotas(page).getByRole("alert")).toHaveText("La nota cambió. Revise su estado actual.");
  await expect(panelNotas(page).locator(".nota-sobrante")).toHaveText("Motivo FIXTURE");
});

test("el clic en el pin de la nota abierta no borra el motivo a medio escribir", async ({ page }) => {
  await abrir(page, "IFC", { publica: true, notas: [fila({ acciones: ["descartar"] })] });
  await planta(page);
  await page.mouse.click(...(await centro(page)));
  await panelNotas(page).getByRole("button", { name: "Descartar" }).click();
  await page.getByLabel("Motivo *").fill("Motivo a medias FIXTURE");
  await page.mouse.click(...(await centro(page)));
  await expect(page.getByLabel("Motivo *")).toHaveValue("Motivo a medias FIXTURE");
});

test("la respuesta de una nota no toca lo que se escribe en otra", async ({ page }) => {
  const otra = fila({ id: "00000000-0000-4000-8000-000000000002", codigo: "N-000002", texto: "Otra FIXTURE", acciones: ["descartar"] });
  const s = await abrir(page, "IFC", { publica: true, demora: 1500, notas: [fila({ acciones: ["reabrir"] }), otra] });
  await abrirDetalle(page);
  await panelNotas(page).getByRole("button", { name: "Reabrir" }).click();
  await panelNotas(page).getByRole("button", { name: "‹ Notas" }).click();
  await panelNotas(page).getByRole("button", { name: /N-000002/ }).last().click();
  await panelNotas(page).getByRole("button", { name: "Descartar" }).click();
  await page.getByLabel("Motivo *").fill("Motivo de la otra FIXTURE");
  await expect.poll(() => s.pedidos.length).toBe(1);
  await page.waitForTimeout(1800);
  await expect(page.getByLabel("Motivo *")).toHaveValue("Motivo de la otra FIXTURE");
});

test("doble clic en «Reabrir» envía un solo pedido", async ({ page }) => {
  const s = await abrir(page, "IFC", { publica: true, demora: 300, notas: [fila({ estado: "RESUELTA", acciones: ["reabrir"] })] });
  await abrirDetalle(page);
  await panelNotas(page).getByRole("button", { name: "Reabrir" }).dblclick();
  await expect.poll(() => s.pedidos.length).toBe(1);
  await page.waitForTimeout(600);
  expect(s.pedidos).toHaveLength(1);
});

test("antes de compartir y de cerrar una compartida se dice quién lo verá", async ({ page }) => {
  await abrir(page, "IFC", { publica: true, notas: [fila({ version: 1, compartida: true, acciones: ["resolver", "compartir"] })] });
  await abrirDetalle(page);
  await panelNotas(page).getByRole("button", { name: "Compartir" }).click();
  await expect(panelNotas(page)).toContainText("Los revisores de la versión 1 verán esta nota y su historial, con los comentarios, sin el nombre del autor.");
  await captura(page, "confirmar_compartir_1280");
  await panelNotas(page).getByRole("button", { name: "Cancelar" }).click();
  await panelNotas(page).getByRole("button", { name: "Resolver" }).click();
  await expect(panelNotas(page)).toContainText("Los revisores de la versión 1 verán este texto.");
});

test("768px: «Ver en la escena» pliega el panel y deja el pin a la vista; Esc cancela el marcado", async ({ page }) => {
  await page.setViewportSize({ width: 768, height: 1024 });
  const vista = { posicion_local_m: [6, -30, 32], mira_local_m: [6, 1, 2], paralela: false };
  await abrir(page, "IFC", { notas: [fila({ vista })] });
  await abrirDetalle(page);
  await panelNotas(page).getByRole("button", { name: "Ver en la escena" }).click();
  await expect(page.locator("#panel")).toBeHidden();
  await expect(page.locator("#lienzo")).toBeFocused();
  await expect(page.locator("#pines .pin")).toBeVisible();
  const [x, y] = await centro(page);
  expect(await page.evaluate(([a, b]) => !!document.elementFromPoint(a, b)?.closest("#panel, #riel"), [x, y])).toBe(false);
  await captura(page, "ver_en_la_escena_768");
  await page.locator("#riel-7").click();
  await expect(elegida(page)).toBeVisible();
  await panelNotas(page).getByRole("button", { name: "‹ Notas" }).click();
  await panelNotas(page).getByRole("button", { name: "Nueva nota en un punto" }).click();
  await expect(page.locator("#panel")).toBeHidden();
  await page.keyboard.press("Escape");
  await expect(page.locator("#guia")).not.toContainText("Nota: toque un punto");
  await expect(page.locator("#panel")).toBeVisible();
});

for (const [ancho, alto] of [[1440, 900], [768, 1024], [390, 844]] as const)
  test(`${ancho}px: las filas de botones de Notas quedan separadas`, async ({ page }) => {
    await page.setViewportSize({ width: ancho, height: alto });
    await abrir(page, "IFC", { publica: true, notas: [fila({ acciones: ["resolver", "descartar", "compartir"] })] });
    await abrirNotas(page);
    const separacion = async (arriba: string, abajo: string) => {
      const a = (await panelNotas(page).getByRole("button", { name: arriba }).boundingBox())!;
      const b = (await panelNotas(page).getByRole("button", { name: abajo }).boundingBox())!;
      return b.y - (a.y + a.height);
    };
    const nueva = (await panelNotas(page).getByRole("button", { name: "Nueva nota en un punto" }).boundingBox())!;
    const filtro = (await panelNotas(page).getByRole("group", { name: "Filtro de notas" }).boundingBox())!;
    expect(filtro.y - (nueva.y + nueva.height)).toBeGreaterThanOrEqual(7.9);
    await panelNotas(page).getByRole("list", { name: "Notas" }).getByRole("button").click();
    expect(await separacion("Ver en la escena", "Resolver")).toBeGreaterThanOrEqual(7.9);
  });
test("otra ancla no pisa el texto escrito sin confirmar", async ({ page }) => {
  await abrir(page, "IFC");
  await planta(page);
  await page.mouse.click(...(await pixel(page, [1, 1, 4])));
  const crearNota = page.getByRole("button", { name: "Crear nota" });
  await crearNota.click();
  await page.getByLabel("Nota *").fill("Texto FIXTURE a medias");
  await page.locator("#riel").getByRole("button", { name: /^Elementos/ }).click();
  await crearNota.click();
  await expect(panelNotas(page)).toContainText("¿Salir sin guardar el texto?");
  await panelNotas(page).getByRole("button", { name: "Seguir escribiendo" }).click();
  await expect(page.getByLabel("Nota *")).toHaveValue("Texto FIXTURE a medias");
  await page.locator("#riel").getByRole("button", { name: /^Elementos/ }).click();
  await crearNota.click();
  await panelNotas(page).getByRole("button", { name: "Salir sin guardar" }).click();
  await expect(page.getByLabel("Nota *")).toHaveValue("");
});

test("Esc deja de marcar sin abrir el formulario", async ({ page }) => {
  await abrir(page, "IFC");
  await abrirNotas(page);
  await panelNotas(page).getByRole("button", { name: "Nueva nota en un punto" }).click();
  await page.keyboard.press("Escape");
  await expect(page.locator("#guia")).not.toContainText("Nota: toque un punto");
  await expect(panelNotas(page).getByRole("heading", { name: "Nueva nota" })).toHaveCount(0);
});

test("nota desde la ficha de un elemento: solo viaja su GlobalId", async ({ page }) => {
  const s = await abrir(page, "IFC");
  await planta(page);
  await page.mouse.click(...(await pixel(page, [1, 1, 4])));
  await page.getByRole("button", { name: "Crear nota" }).click(); // la ficha del elemento
  await expect(panelNotas(page)).toContainText("Ancla: Columna C-01 · IfcColumn");
  await captura(page, "formulario_elemento_1280");
  await page.getByLabel("Nota *").fill("Nota de elemento FIXTURE");
  await panelNotas(page).getByRole("button", { name: "Guardar borrador" }).click();
  await expect(panelNotas(page).getByRole("heading", { name: "N-00000A · Borrador" })).toBeVisible();
  expect(s.pedidos[0].cuerpo.enviar).toBe(false);
  expect(s.pedidos[0].cuerpo.ancla.elementos).toEqual([{ global_id: GUIDS[0] }]);
});

test("nota desde una medida: guarda los dos puntos y las condiciones", async ({ page }) => {
  const s = await abrir(page, "IFC");
  await planta(page);
  await page.getByRole("button", { name: "Medir" }).first().click();
  for (const p of [[1, 1, 4], [11, 1, 4]]) await page.mouse.click(...(await pixel(page, p)));
  await page.locator("#riel-1").click();
  await page.locator("#secciones").getByRole("button", { name: "Crear nota" }).click();
  await expect(panelNotas(page)).toContainText("Ancla: Medida M1");
  await expect(panelNotas(page)).toContainText("Aviso: superficie triangulada");
  await captura(page, "formulario_medida_1280");
  await page.getByLabel("Nota *").fill("Nota de medida FIXTURE");
  await panelNotas(page).getByRole("button", { name: "Enviar" }).click();
  await expect(panelNotas(page).locator(".nota-valor")).toContainText(" m");
  const ancla = s.pedidos[0].cuerpo.ancla;
  expect(ancla.avisos).toEqual(["SUPERFICIE_TRIANGULADA"]);
  expect(ancla.puntos_local_m).toHaveLength(2);
  await expect(page.locator(".pines-trazo line")).toHaveCount(1);
});

test("notas de la versión anterior: posición punteada, encontrado y sin ubicar; resolver según permiso", async ({ page }) => {
  const antes = { version: 1, mismo_sistema: true };
  await abrir(page, "IFC", {
    publica: true,
    notas: [
      fila({ ...antes, id: "a", codigo: "N-00000A", texto: "punto anterior FIXTURE", acciones: ["resolver"] }),
      fila({ ...antes, id: "b", codigo: "N-00000B", mismo_sistema: false, texto: "sin ubicar FIXTURE" }),
      fila({ ...antes, id: "c", codigo: "N-00000C", ancla: { tipo: "ELEMENTO", elementos: [{ global_id: GUIDS[0], clase_ifc: "IfcColumn", nombre: "Columna C-01" }] } }),
      fila({ ...antes, id: "d", codigo: "N-00000D", ancla: { tipo: "MEDIDA", puntos_local_m: [[1, 1, 4], [4, 5, 4]], avisos: [] } }),
    ],
  });
  await abrirNotas(page);
  const filas = panelNotas(page).getByRole("list", { name: "Notas" }).getByRole("listitem");
  await expect(filas).toHaveCount(4);
  await expect(filas.nth(0)).toContainText("◌ N-00000A · Abierta");
  await expect(filas.nth(0)).toContainText("De la versión 1 · Posición de la versión 1 · Punto");
  await expect(filas.nth(1)).toContainText("Sin ubicar");
  await expect(filas.nth(2)).toContainText("Encontrado en esta versión");
  // el punto sin sistema declarado y el elemento de otra versión no llevan pin
  await expect(page.locator("#pines [data-nota]")).toHaveCount(2);
  await expect(page.locator('#pines [data-nota="a"]')).toHaveClass(/anterior/);
  await captura(page, "lista_version_anterior_1280");
  await filas.nth(3).getByRole("button").click();
  await expect(panelNotas(page)).toContainText("5,000 m (medido en la versión 1)");
  await captura(page, "posicion_otra_version_1280");
  await panelNotas(page).getByRole("button", { name: "‹ Notas" }).click();
  await filas.nth(1).getByRole("button").click();
  await expect(panelNotas(page).getByRole("button", { name: "Ver en la escena" })).toHaveCount(0);
  await captura(page, "sin_ubicar_1280");
  await panelNotas(page).getByRole("button", { name: "‹ Notas" }).click();
  await filas.nth(0).getByRole("button").click();
  await panelNotas(page).getByRole("button", { name: "Resolver" }).click();
  await panelNotas(page).getByRole("button", { name: "Resolver" }).click();
  await expect(panelNotas(page).getByRole("heading", { name: "N-00000A · Resuelta" })).toBeVisible();
  await captura(page, "detalle_publicador_1280");
});

test("una nota compartida ajena no muestra autor ni acciones", async ({ page }) => {
  await abrir(page, "IFC", { crear: true, notas: [fila({ autor: undefined, propia: false, compartida: true })] });
  await abrirNotas(page);
  await panelNotas(page).getByRole("list", { name: "Notas" }).getByRole("button").click();
  await expect(panelNotas(page)).toContainText("Compartida por quien publica");
  await expect(panelNotas(page)).not.toContainText("revisor.fixture");
  await expect(panelNotas(page).getByRole("button", { name: "Resolver" })).toHaveCount(0);
  await captura(page, "compartida_otro_revisor_1280");
});

test("si la lista falla se puede reintentar", async ({ page }) => {
  const s = await abrir(page, "NUBE", { fallaLista: 500 });
  await abrirNotas(page);
  await expect(panelNotas(page).getByRole("alert")).toHaveText("No se pudieron cargar las notas.");
  await expect(panelNotas(page).getByRole("button", { name: "Nueva nota en un punto" })).toHaveCount(0);
  s.fallaLista = null;
  await panelNotas(page).getByRole("button", { name: "Reintentar" }).click();
  await expect(panelNotas(page)).toContainText("Todavía no hay notas.");
});

for (const [ancho, alto] of [[1440, 900], [768, 1024], [390, 844]] as const)
  test(`${ancho}px: el panel de notas no desborda y pasa axe`, async ({ page }) => {
    await page.setViewportSize({ width: ancho, height: alto });
    // la cámara guardada, lejos: el punto que se marca después sigue a la vista también en pantalla angosta
    const vista = { posicion_local_m: [6, -30, 32], mira_local_m: [6, 1, 2], paralela: false };
    await abrir(page, "IFC", { notas: [fila({ vista, acciones: ["resolver", "descartar", "compartir"], texto: "Texto FIXTURE largo ".repeat(20).trim() })] });
    if (ancho === 1440) await planta(page); // en pantallas chicas la vista inicial ya muestra el punto
    await abrirNotas(page);
    const sinDesborde = () => page.evaluate(() => document.documentElement.scrollWidth - innerWidth);
    expect(await sinDesborde()).toBe(0);
    await captura(page, `lista_${ancho}`);
    await panelNotas(page).getByRole("list", { name: "Notas" }).getByRole("button").click();
    expect(await sinDesborde()).toBe(0);
    const axe = await new AxeBuilder({ page }).include("#sec-7").analyze();
    expect(axe.violations.map((v) => v.id)).toEqual([]);
    await captura(page, `detalle_${ancho}`);
    if (ancho === 390) {
      const alturas = await panelNotas(page).locator("button:visible").evaluateAll((b) => b.map((x) => x.getBoundingClientRect().height));
      expect(Math.min(...alturas)).toBeGreaterThanOrEqual(44);
    }
    await panelNotas(page).getByRole("button", { name: "‹ Notas" }).click();
    await panelNotas(page).getByRole("button", { name: "Nueva nota en un punto" }).click();
    await page.mouse.click(...(await pixel(page, [1, 1, 4])));
    await page.getByLabel("Nota *").fill("FIXTURE");
    expect(await sinDesborde()).toBe(0);
    await captura(page, `formulario_${ancho}`);
  });
