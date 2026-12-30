// Distribución v5 del SOFOS Viewer (ADR 0052). Paquetes sintéticos (FIXTURE).
import { expect, test, type Page } from "@playwright/test";
import { A, B, servirPaquete, type Opciones } from "./util-paquete";

async function abrir(page: Page, tipo: "NUBE" | "IFC" = "NUBE", opciones: Opciones = {}): Promise<void> {
  await servirPaquete(page, tipo, opciones);
  await page.goto("/visor.html?paquete=fx");
}
async function listo(page: Page): Promise<void> {
  await expect(page.locator("#visor")).toHaveAttribute("data-cargando", "false");
  await expect(page.locator("#estado")).toBeHidden();
}
/** Píxel de página donde se ve un punto dado en metros locales. */
async function pixel(page: Page, local: readonly number[]): Promise<[number, number]> {
  return page.evaluate((p) => {
    const v = (window as any).__visorDatos;
    const c = v.m.caja_local_m;
    const w = v.nav.pos.clone().set(...p.map((x: number, i: number) => x * 1000 - ((c.min[i] + c.max[i]) / 2) * 1000));
    w.project(v.esc.camara);
    const r = v.esc.canvas.getBoundingClientRect();
    return [r.left + ((w.x + 1) / 2) * r.width, r.top + ((1 - w.y) / 2) * r.height] as [number, number];
  }, [...local]);
}
const camara = (page: Page) =>
  page.evaluate(() => {
    const n = (window as any).__visorDatos.nav;
    return [...n.pos.toArray(), ...n.target.toArray()].map((x: number) => Math.round(x));
  });
const enReposo = async (page: Page, ms = 500) => {
  const antes = await page.evaluate(() => (window as any).__visorDatos.esc.renders);
  await page.waitForTimeout(ms);
  return (await page.evaluate(() => (window as any).__visorDatos.esc.renders)) - antes;
};

test("V2: fondo degradado y rejilla visual; ni el clic ni el encuadre la tocan", async ({ page }) => {
  await abrir(page);
  await listo(page);
  expect(await page.evaluate(() => (window as any).__visorDatos.esc.scene.background.isTexture)).toBe(true);
  await page.locator("#riel-0").click();
  const rejilla = page.getByRole("switch", { name: "Rejilla visual" });
  await expect(rejilla).toHaveAttribute("aria-checked", "true");
  await page.getByRole("button", { name: "Planta" }).click();
  await page.locator("#lienzo").focus();
  await page.keyboard.press("z");
  const lienzo = (await page.locator("#lienzo").boundingBox())!;
  const medirTodo = async () => {
    await expect.poll(() => enReposo(page)).toBe(0);
    const marco = page.locator("#coordenadas");
    // clic donde solo hay rejilla: nada elegido
    await page.mouse.click(lienzo.x + 40, lienzo.y + lienzo.height / 2);
    const fuera = (await marco.textContent())!;
    await page.mouse.click(...(await pixel(page, A)));
    await page.keyboard.press("z");
    return { fuera, punto: (await marco.textContent())!, camara: await camara(page), imagen: await page.locator("#lienzo").screenshot() };
  };
  const con = await medirTodo();
  expect(con.fuera).toContain("sin punto elegido");
  await rejilla.click();
  await expect(rejilla).toHaveAttribute("aria-checked", "false");
  await page.locator("#lienzo").focus();
  const sin = await medirTodo();
  expect(sin.punto).toBe(con.punto);
  expect(sin.camara).toEqual(con.camara);
  expect(sin.imagen.equals(con.imagen)).toBe(false); // la rejilla se veía
});

test("V2 control negativo: sin data-producto queda el fondo D2, sin rejilla", async ({ page }) => {
  await page.route(/\/visor\.html/, async (route) => {
    const r = await route.fetch();
    await route.fulfill({ response: r, body: (await r.text()).replace(' data-producto="sofos-viewer"', "") });
  });
  await abrir(page);
  await listo(page);
  expect(await page.evaluate(() => (window as any).__visorDatos.esc.scene.background.isColor)).toBe(true);
  expect(await page.evaluate(() => (window as any).__visorDatos.fondo)).toBeNull();
  await expect(page.getByRole("switch", { name: "Rejilla visual" })).toHaveCount(0);
});

const caja = async (page: Page, s: string) => (await page.locator(s).boundingBox())!;
async function enSitio(page: Page, s: string, esperado: Partial<Record<"x" | "y" | "width" | "height", number>>): Promise<void> {
  const c = await caja(page, s);
  for (const [k, v] of Object.entries(esperado)) expect(Math.abs(c[k as "x"] - v), `${s} ${k} = ${c[k as "x"]}, esperado ${v}`).toBeLessThanOrEqual(2);
}

// posiciones de la maqueta v5 aprobada (FIXTURE de interfaz)
for (const [ancho, alto, abierto, p] of [
  [1440, 900, true, { panel: 296, barraX: 745, barraY: 792, vistasX: 1195, vistasY: 172 }],
  [1280, 800, false, { panel: 280, barraX: 513, barraY: 692, vistasX: 1035, vistasY: 156 }],
] as const) {
  test(`V3: docks en su sitio a ${ancho} × ${alto}`, async ({ page }) => {
    await page.setViewportSize({ width: ancho, height: alto });
    await abrir(page, "NUBE");
    await listo(page);
    await enSitio(page, "main", { x: 0, y: 48, width: ancho, height: alto - 76 });
    await enSitio(page, "#riel", { x: 12, y: 60, width: 72 });
    await expect(page.locator("#panel")).toBeVisible({ visible: abierto });
    await enSitio(page, "#herramientas", { x: p.barraX, y: p.barraY, width: 338, height: 68 });
    await enSitio(page, "#vistas", { x: p.vistasX, y: p.vistasY, width: 233, height: 44 });
    const extra = await caja(page, "#vistas-extra");
    // «Paralela»: en la fila de las vistas, 8 px a su izquierda, sin cruzarlas
    const vistas = await caja(page, "#vistas");
    expect(Math.abs(ancho - extra.x - extra.width - 253)).toBeLessThanOrEqual(2);
    expect(Math.abs(vistas.x - extra.x - extra.width - 8)).toBeLessThanOrEqual(2);
    await enSitio(page, "#vistas-extra", { y: p.vistasY, height: 44 });
    await expect(page.locator("#herramientas > button:visible")).toHaveText(["Elegir", "Medir", "Cortar", "Encuadrar"]);
    await expect(page.locator("#vistas button")).toHaveText(["Planta", "Frontal", "Lateral", "Isométrica"]);
    expect((await caja(page, "#btn-iso .no-visible")).width).toBeLessThanOrEqual(1); // a la vista solo «Iso»
    await expect(page.locator("#riel button")).toHaveText(["Nube", "Resultados", "Datos", "Ayuda"]);
    if (!abierto) await page.getByRole("button", { name: "Nube", exact: true }).click();
    await enSitio(page, "#panel", { x: 92, y: 60, width: p.panel });
    // la barra se centra en lo que deja libre el panel
    await enSitio(page, "#herramientas", { x: (92 + p.panel + ancho) / 2 - 169 });
    await page.screenshot({ path: `capturas/v5/docks-${ancho}.png` });
  });
}

test("V3: riel IFC, ficha flotante y sección de Ayuda", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await abrir(page, "IFC");
  await listo(page);
  await expect(page.locator("#riel button")).toHaveText(["Elementos", "Resultados", "Datos", "Ayuda"]);
  await expect(page.locator("#ficha")).toBeHidden();
  await page.getByLabel("Buscar elemento").fill("C-01");
  await page.getByLabel("Buscar elemento").press("Enter");
  await enSitio(page, "#ficha", { x: 1124, y: 228, width: 304 });
  await page.getByRole("button", { name: "Cerrar ficha" }).click();
  await expect(page.locator("#ficha")).toBeHidden();
  await page.getByRole("button", { name: "Ayuda" }).click();
  await expect(page.locator("#sec-4 dt")).toHaveText(["M", "C", "Z", "Esc"]);
  await page.getByRole("button", { name: "Ayuda" }).click(); // el mismo botón cierra
  await expect(page.locator("#panel")).toBeHidden();
});

test("V3 control negativo: nada que no funcione todavía", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await abrir(page, "NUBE");
  await listo(page);
  for (const nombre of [/Perfil/, /Punto$/, /Polilínea/, /Aislar/, /Solo escena/]) await expect(page.getByRole("button", { name: nombre })).toHaveCount(0);
  await expect(page.locator("#cubo, #mini, #leyenda, #escala, .prop")).toHaveCount(0);
  expect(await page.content()).not.toMatch(/PROPUESTA|pr[oó]ximamente/i);
});

test("V3: entre 641 y 1023 px las vistas quedan bajo un botón", async ({ page }) => {
  await page.setViewportSize({ width: 768, height: 1024 });
  await abrir(page, "NUBE");
  await listo(page);
  await expect(page.locator("#panel")).toBeHidden();
  await expect(page.getByRole("button", { name: "Planta" })).toBeHidden();
  await page.getByRole("button", { name: "Vistas", exact: true }).click();
  for (const n of ["Planta", "Isométrica", "Paralela"]) await expect(page.getByRole("button", { name: n, exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Planta" }).click();
  await expect(page.getByRole("button", { name: "Planta" })).toBeHidden();
});

const guia = (page: Page) => page.locator("#guia");
const medidas = (page: Page) => page.evaluate(() => (window as any).__visorDatos.mediciones.lista.map((x: any) => [x.cod, x.L3d_m]));
async function planta(page: Page): Promise<void> {
  await abrir(page);
  await listo(page);
  await page.getByRole("button", { name: "Planta" }).click();
  await listo(page);
  await expect.poll(() => enReposo(page)).toBe(0);
}

test("V4: pasos de Distancia y lectura en vivo; la guía de navegación se va al primer movimiento", async ({ page }) => {
  await abrir(page);
  await listo(page);
  await expect(guia(page)).toContainText("Arrastre para girar");
  await page.locator("#lienzo").hover();
  await page.mouse.wheel(0, 100);
  await expect(guia(page)).toBeHidden();
  await page.getByRole("button", { name: "Planta" }).click();
  await page.getByRole("button", { name: "Medir", exact: true }).click();
  await expect(guia(page)).toContainText("1/2");
  await expect(page.locator("#panel")).toBeHidden(); // medir no abre el panel
  await page.mouse.click(...(await pixel(page, A)));
  await expect(guia(page)).toContainText("Haga clic en el segundo punto");
  await page.mouse.move(...(await pixel(page, B)));
  await expect(guia(page).locator(".vivo")).toHaveText("11,877 m");
  await page.mouse.click(...(await pixel(page, B)));
  await expect(guia(page)).toContainText("M1 · 11,877 m. Elija otro punto o termine con Esc");
  await expect(guia(page).getByRole("button", { name: "Copiar" })).toBeVisible();
  await expect(page.locator("#riel-1 .cuenta")).toHaveText("1");
});

test("V4 control negativo: Esc a media medida no deja restos; borrar M1 no altera M2", async ({ page }) => {
  await planta(page);
  await page.locator("#lienzo").focus();
  await page.keyboard.press("m");
  await page.mouse.click(...(await pixel(page, A)));
  await expect(page.locator(".trazos g")).toHaveCount(1);
  await page.keyboard.press("Escape");
  await expect(page.locator(".trazos g")).toHaveCount(0);
  await expect(page.locator(".rotulo")).toHaveCount(0);
  expect(await medidas(page)).toEqual([]);
  await expect(page.locator("#btn-medir")).toHaveAttribute("aria-pressed", "true");
  for (const p of [A, B, B, A]) await page.mouse.click(...(await pixel(page, p)));
  const antes = await medidas(page);
  await page.getByRole("button", { name: "Resultados" }).click();
  await page.getByRole("button", { name: "Borrar M1" }).click();
  expect(await medidas(page)).toEqual([antes[1]]);
  await expect(page.locator(".rotulo")).toHaveText(/^M2 · /);
  await expect(page.locator("#sec-1 li")).toHaveCount(1);
});

test("V4: Resultados muestra, oculta, enfoca y borra medidas y corte", async ({ page }) => {
  await planta(page);
  await page.getByRole("button", { name: "Medir", exact: true }).click();
  for (const p of [A, B]) await page.mouse.click(...(await pixel(page, p)));
  await page.getByRole("button", { name: "Cortar" }).click();
  await expect(guia(page)).toContainText("Ingrese los límites de la caja");
  await page.getByRole("button", { name: "Resultados" }).click();
  await expect(page.locator("#sec-1 li")).toContainText(["M1 · 11,877 m", "C1 · Caja de corte"]);
  await expect(page.locator("#sec-1")).toContainText("No se guardan al salir.");
  await page.getByRole("button", { name: "Ocultar M1" }).click();
  await expect(page.locator(".rotulo")).toHaveCount(0);
  await page.getByRole("button", { name: "Mostrar M1" }).click();
  await expect(page.locator(".rotulo")).toHaveCount(1);
  const antes = await camara(page);
  await page.getByRole("button", { name: "Enfocar M1" }).click();
  await expect.poll(() => camara(page)).not.toEqual(antes);
  await page.getByRole("button", { name: "Ocultar C1" }).click();
  await expect(page.locator("#btn-cortar")).not.toHaveAttribute("data-activo");
  await page.getByRole("button", { name: "Mostrar C1" }).click();
  await expect(page.locator("#btn-cortar")).toHaveAttribute("data-activo", "");
  await page.getByRole("button", { name: "Borrar C1" }).click();
  await expect(page.locator("#sec-1 li")).toHaveCount(1);
});

for (const [ancho, alto] of [[1440, 900], [1280, 800]] as const) {
  test(`V4: «Valores» no tapa la guía y la ficha usa iconos chicos a ${ancho} × ${alto}`, async ({ page }) => {
    await page.setViewportSize({ width: ancho, height: alto });
    await abrir(page, "NUBE");
    await listo(page);
    await page.getByRole("button", { name: "Cortar" }).click();
    await expect(page.locator("#sec-2")).toBeVisible();
    await expect.poll(async () => {
      const pop = await caja(page, "#sec-2");
      return (await caja(page, "#guia")).y - (pop.y + pop.height);
    }).toBeGreaterThanOrEqual(0);
    await abrir(page, "IFC");
    await listo(page);
    if ((await page.locator("#riel-0").getAttribute("aria-pressed")) !== "true") await page.locator("#riel-0").click(); // a 1440 ya está abierto
    await page.getByLabel("Buscar elemento").fill("C-01");
    await page.getByLabel("Buscar elemento").press("Enter");
    expect((await caja(page, "#ficha .guid button svg")).width).toBeLessThanOrEqual(24);
  });
}

// lienzo sin tamaño al abrir (pestaña o panel oculto): la cámara no puede quedar inservible
for (const [caso, css] of [["oculto", "#visor { display: none !important; }"], ["sin alto", "#visor canvas { height: 0 !important; min-height: 0 !important; }"]] as const) for (const tipo of ["NUBE", "IFC"] as const) {
  test(`apertura con el lienzo ${caso} (${tipo}): al tener tamaño se ve el modelo sin pulsar nada`, async ({ page }) => {
    await page.addInitScript((estilo) => document.addEventListener("DOMContentLoaded", () => {
      const s = document.createElement("style");
      s.id = "sin-tamano";
      s.textContent = estilo;
      document.head.append(s);
    }), css);
    await abrir(page, tipo);
    await expect(page.locator("#visor")).toHaveAttribute("data-cargando", "false");
    await page.evaluate(() => document.getElementById("sin-tamano")!.remove());
    // el centro del modelo, proyectado, dentro de la escena y con cámara finita
    await expect.poll(() => page.evaluate(() => {
      const v = (window as any).__visorDatos;
      const p = v.nav.pos.clone().set(0, 0, 0).project(v.esc.camara);
      return v.nav.pos.toArray().every(Number.isFinite) && Math.abs(p.x) < 0.9 && Math.abs(p.y) < 0.9;
    })).toBe(true);
  });
}

test("V4: en teléfono la guía habla de dedos y se cierra al primer gesto", async ({ browser }) => {
  const contexto = await browser.newContext({ viewport: { width: 390, height: 844 }, hasTouch: true, isMobile: true });
  const page = await contexto.newPage();
  await abrir(page);
  await listo(page);
  await expect(guia(page)).toContainText("Un dedo para girar · dos dedos para acercar y desplazar");
  await expect(guia(page)).not.toContainText("Mayús");
  const b = (await page.locator("#lienzo").boundingBox())!;
  const cdp = await contexto.newCDPSession(page);
  const tocar = (type: "touchStart" | "touchMove" | "touchEnd", x?: number) =>
    cdp.send("Input.dispatchTouchEvent", { type, touchPoints: x === undefined ? [] : [{ x, y: b.y + b.height / 2 }] });
  const antes = await camara(page);
  // control: un toque sin arrastre no gira ni cierra la guía
  await tocar("touchStart", b.x + 100);
  await tocar("touchEnd");
  await expect(guia(page)).toContainText("Un dedo para girar");
  await tocar("touchStart", b.x + 100);
  await tocar("touchMove", b.x + 160);
  await tocar("touchEnd");
  await expect(guia(page)).toBeHidden(); // el texto queda en el elemento oculto
  expect(await camara(page)).not.toEqual(antes);
  await contexto.close();
});
