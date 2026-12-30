// E42-T8: página del visor de datos con paquetes FIXTURE.
import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import { A, B, GUIDS, NOMBRE_HTML, servirPaquete, type Opciones } from "./util-paquete";

async function abrir(page: Page, tipo: "NUBE" | "IFC", opciones: Opciones = {}): Promise<void> {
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
const enReposo = async (page: Page, ms = 500) => {
  const antes = await page.evaluate(() => (window as any).__visorDatos.esc.renders);
  await page.waitForTimeout(ms);
  return (await page.evaluate(() => (window as any).__visorDatos.esc.renders)) - antes;
};
/** Abre una sección del panel desde el riel (si ya está abierta no la cierra). */
async function seccion(page: Page, nombre: string): Promise<void> {
  const b = page.locator("#riel").getByRole("button", { name: nombre, exact: true });
  if (!(await page.locator("#panel").isVisible()) && !(await b.isVisible())) await page.locator("#btn-panel").click(); // teléfono
  if ((await b.getAttribute("aria-pressed")) !== "true") await b.click();
}
const color = (page: Page, local: readonly number[]) =>
  pixel(page, local).then(([x, y]) =>
    page.evaluate(([px, py]) => {
      const v = (window as any).__visorDatos;
      const gl = v.esc.renderer.getContext();
      v.esc.renderAhora();
      const r = v.esc.canvas.getBoundingClientRect();
      const k = gl.drawingBufferWidth / r.width;
      const b = new Uint8Array(4);
      gl.readPixels(Math.round((px - r.left) * k), Math.round(gl.drawingBufferHeight - (py - r.top) * k), 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, b);
      return [...b.slice(0, 3)];
    }, [x, y]),
  );

async function medir(page: Page): Promise<number[][]> {
  await page.getByRole("button", { name: "Planta" }).click();
  await listo(page);
  await page.getByRole("button", { name: "Medir" }).first().click();
  for (const p of [A, B]) await page.mouse.click(...(await pixel(page, p)));
  return page.evaluate(() => {
    const m = (window as any).__visorDatos.mediciones.lista[0];
    return [m.a, m.b];
  });
}

test("nube: carga, detalle en ambas proyecciones y reposo sin dibujos", async ({ page }) => {
  const errores: string[] = [];
  page.on("pageerror", (e) => errores.push(e.message));
  await abrir(page, "NUBE");
  await listo(page);
  const puntos = () => page.evaluate(() => (window as any).__visorDatos.mod.puntosCargados);
  const total = await page.evaluate(() => (window as any).__visorDatos.m.nube.puntos_publicados_adim);
  await expect.poll(puntos).toBe(total);
  await page.getByRole("button", { name: "Paralela" }).click();
  await page.getByRole("button", { name: "Encuadrar" }).click();
  await listo(page);
  await expect.poll(puntos).toBe(total); // en paralela también baja el nivel hijo
  // `data-cargando` puede leerse antes del cuadro que aplica el cambio de vista: primero se espera el reposo
  await expect.poll(() => enReposo(page)).toBe(0);
  expect(await enReposo(page, 2000)).toBe(0); // y se mantiene: no hay un bucle de dibujo
  expect(errores).toEqual([]);
});

test("nube: el plano de arriba tapa al de abajo (profundidad) en las dos proyecciones", async ({ page }) => {
  await abrir(page, "NUBE");
  await listo(page);
  await page.getByRole("button", { name: "Planta" }).click();
  for (let i = 0; i < 2; i++) {
    await listo(page);
    const [r, g] = await color(page, [24, 24, 2]);
    expect(g).toBeGreaterThan(200);
    expect(r).toBeLessThan(60);
    await page.getByRole("button", { name: "Paralela" }).click();
  }
});

test("nube: medir elige puntos reales a 0,01 mm o menos", async ({ page }) => {
  await abrir(page, "NUBE");
  await listo(page);
  const [a, b] = await medir(page);
  for (const [real, leido] of [[A, a], [B, b]] as const)
    for (let i = 0; i < 3; i++) expect(Math.abs(leido[i] - real[i]) * 1000).toBeLessThanOrEqual(0.01);
  await expect(page.locator(".rotulo")).toContainText("M1 · 11,877 m");
});

test("control negativo: con el origen corrido 2 mm la medición ya no coincide", async ({ page }) => {
  await abrir(page, "NUBE", { manifiesto: (m) => (m.origen_local_m[0] += 0.002) });
  await listo(page);
  const [a] = await medir(page);
  expect(Math.abs(a[0] - A[0]) * 1000).toBeGreaterThan(0.01);
});

test("nube: la caja de corte no deja elegir lo cortado", async ({ page }) => {
  await abrir(page, "NUBE");
  await listo(page);
  await page.getByRole("button", { name: "Planta" }).click();
  await page.getByRole("button", { name: "Cortar" }).click();
  await page.getByLabel("Z máximo").fill("5,000");
  await page.getByRole("button", { name: "Aplicar" }).click();
  await listo(page);
  // el diálogo se cierra para alcanzar el punto
  await page.locator("#sec-2").getByRole("button", { name: "Cerrar" }).click();
  const [x, y] = await pixel(page, A);
  await page.mouse.click(x, y);
  await expect(page.locator("#coordenadas")).toContainText("Z 2,00");
  await page.getByRole("button", { name: "Valores" }).click();
  await page.getByLabel("Z mínimo").fill("9,000");
  await page.getByRole("button", { name: "Aplicar" }).click();
  await expect(page.getByRole("alert")).toContainText("mínimo");
});

for (const [nombre, responder, texto] of [
  ["200 en vez de 206", async (ruta: string, route: any) => ruta === "octree.bin" && (await route.fulfill({ status: 200, body: Buffer.alloc(10) }), true), "No se pudo leer el archivo correctamente"],
  ["otro tamaño total", async (ruta: string, route: any) => ruta === "octree.bin" && (await route.fulfill({ status: 206, headers: { "Content-Range": "bytes 0-9/999" }, body: Buffer.alloc(10) }), true), "No se pudo leer el archivo correctamente"],
  ["sesión vencida", async (ruta: string, route: any) => ruta === "octree.bin" && (await route.fulfill({ status: 401 }), true), "Su sesión venció."],
  ["sin acceso", async (ruta: string, route: any) => ruta === "paquete.json" && (await route.fulfill({ status: 404 }), true), "Este archivo no está disponible."],
  ["falla de verificación", async (ruta: string, route: any) => ruta === "paquete.json" && (await route.fulfill({ status: 409 }), true), "no pasó la verificación"],
] as const) {
  test(`estado: ${nombre}`, async ({ page }) => {
    await abrir(page, "NUBE", { responder });
    await expect(page.getByRole("alert")).toContainText(texto);
  });
}

test("estado: escala de metadata.json distinta de 2^-17", async ({ page }) => {
  await abrir(page, "NUBE", { manifiesto: (m) => (m.nube.resolucion.paso_guardado_m = 0.001) });
  await expect(page.getByRole("alert")).toContainText("No se pudo leer");
});

test("data-base de otro origen o carpeta con «..»: no se descarga nada", async ({ page }) => {
  const pedidos: string[] = [];
  page.on("request", (r) => r.url().includes("paquete.json") && pedidos.push(r.url()));
  await page.goto("/visor.html?paquete=../x");
  await expect(page.getByRole("alert")).toContainText("no está disponible");
  expect(pedidos).toEqual([]);
});

test("IFC: clic y buscador llevan al mismo elemento, con propiedades por bloque", async ({ page }) => {
  const bloques: string[] = [];
  page.on("request", (r) => r.url().includes("/propiedades/") && bloques.push(r.url().split("/").pop()!));
  await abrir(page, "IFC");
  await listo(page);
  await page.getByRole("button", { name: "Planta" }).click();
  await listo(page);
  await page.mouse.click(...(await pixel(page, [1, 1, 4])));
  await expect(page.locator("#ficha")).toContainText(GUIDS[0]);
  await expect(page.locator("#ficha")).toContainText("valor 0");
  await expect(page.locator("#ficha")).toContainText("4 (unidad no declarada)");
  await expect(page.locator("#ficha")).toContainText("sin dato");
  // el resalte cubre toda la cara, sin manchas del color original (profundidad)
  const tonos = new Set<string>();
  for (const dx of [0.3, 0.7, 1.1, 1.5, 1.7]) for (const dy of [0.3, 0.9, 1.5]) tonos.add((await color(page, [dx, dy, 4])).join(","));
  expect([...tonos]).toHaveLength(1);
  expect(Number([...tonos][0].split(",")[0])).toBeGreaterThan(200);
  await seccion(page, "Elementos");
  await page.getByLabel("Buscar elemento").fill("ifcbeam");
  await page.getByLabel("Buscar elemento").press("Enter");
  await expect(page.locator("#ficha")).toContainText(GUIDS[1]);
  await expect(page.locator("#ficha h2")).toHaveText(NOMBRE_HTML);
  expect(await page.evaluate(() => (window as any).__inyectado)).toBeUndefined();
  await page.getByLabel("Buscar elemento").fill(GUIDS[0]);
  await page.getByRole("button", { name: /Columna C-01/ }).click();
  await expect(page.locator("#ficha")).toContainText("valor 0");
  expect(bloques).toEqual(["0.json", "1.json"]);
  await page.getByRole("button", { name: "1 elemento no se pudo mostrar" }).click();
  await expect(page.locator("#sec-3")).toContainText("IfcSlab");
  await expect(page.locator("#sec-3")).toContainText("Sin caras (ejes, anotaciones)");
  await expect(page.locator("#no-mostrados + ul li")).toHaveCount(1);
  await expect(page.locator("#sin-caras + ul li")).toContainText("IfcGrid");
  await expect(page.locator("#sec-3")).toContainText("Desviación pedida: hasta 1 mm.");
});

for (const tipo of ["NUBE", "IFC"] as const) {
  test(`accesibilidad y disposición a 1280 px (${tipo})`, async ({ page }) => {
    await abrir(page, tipo);
    await listo(page);
    for (const nombre of [tipo === "IFC" ? "Elementos" : "Nube", "Resultados", "Cortar", "Datos", "Ayuda"]) {
      if (nombre === "Cortar") await page.getByRole("button", { name: nombre }).click();
      else await seccion(page, nombre);
      expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
    }
    const escena = await page.locator("main").boundingBox();
    expect((escena!.width * escena!.height) / (1280 * 800)).toBeGreaterThanOrEqual(0.62);
  });
}

test("360 px: escena amplia, barra inferior, hoja hasta la mitad y axe limpio", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 720 });
  await abrir(page, "NUBE");
  await listo(page);
  expect((await page.locator("main").boundingBox())!.height / 720).toBeGreaterThanOrEqual(0.62);
  await expect(page.getByRole("button", { name: "Planta" })).toBeHidden();
  await page.getByRole("button", { name: "Georreferencia: pendiente" }).click();
  expect((await page.locator("#panel").boundingBox())!.height).toBeLessThanOrEqual(360);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(360);
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
});

test("zoom 200 % (640 × 400 px de CSS): sin desplazamiento lateral, escena visible y axe limpio", async ({ page }) => {
  await page.setViewportSize({ width: 640, height: 400 });
  await abrir(page, "NUBE");
  await listo(page);
  expect(await page.evaluate(() => [document.documentElement.scrollWidth, document.documentElement.scrollHeight])).toEqual([640, 400]);
  expect((await page.locator("main").boundingBox())!.height).toBeGreaterThanOrEqual(200);
  await page.getByRole("button", { name: "Panel" }).click();
  await expect(page.getByRole("button", { name: "Datos", exact: true })).toBeVisible();
  expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
});

test("teclado: medir, cancelar, pestañas y proyección con el foco en la escena", async ({ page }) => {
  await abrir(page, "NUBE");
  await listo(page);
  await page.locator("#lienzo").focus();
  await page.keyboard.press("m");
  await expect(page.locator("#btn-medir")).toHaveAttribute("aria-pressed", "true");
  await page.keyboard.press("p");
  expect(await page.evaluate(() => (window as any).__visorDatos.nav.esOrtografica)).toBe(true);
  await page.locator("#riel").getByRole("button", { name: "Resultados" }).focus();
  await page.keyboard.press("ArrowDown");
  await expect(page.getByRole("button", { name: "Datos", exact: true })).toHaveAttribute("aria-pressed", "true");
});

const cruza = (a: { x: number; y: number; width: number; height: number }, b: typeof a) =>
  a.x < b.x + b.width && b.x < a.x + a.width && a.y < b.y + b.height && b.y < a.y + a.height;

for (const [nombre, ruta, estado, botones] of [
  ["lectura", "octree.bin", 200, ["Reintentar", "Volver"]],
  ["conexión antes de ver datos", "octree.bin", 500, ["Reintentar", "Volver"]],
  ["sin acceso", "paquete.json", 404, ["Volver a Archivos 3D"]],
] as const) {
  test(`T8f-1: el error de ${nombre} bloquea la página a 360 px`, async ({ page }) => {
    await page.setViewportSize({ width: 360, height: 720 });
    await abrir(page, "NUBE", { responder: async (r, route) => r === ruta && (await route.fulfill({ status: estado, body: "x" }), true) });
    await expect(page.getByRole("alert")).toBeVisible();
    await expect(page.locator("#herramientas")).toBeHidden();
    await expect(page.locator("#riel")).toBeHidden();
    await expect(page.locator("#avisos")).toBeHidden();
    for (const b of botones) await expect(page.getByRole("button", { name: b, exact: true })).toBeVisible();
    await expect(page.locator("#estado button").first()).toBeFocused();
    await expect(page.locator(".detalle")).toHaveText("");
    expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
  });
}

test("T8f-1: cargando a 360 px, los avisos no cruzan la línea de marco", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 720 });
  let pedidos = 0;
  await abrir(page, "NUBE", {
    responder: async (r) => {
      if (r === "octree.bin" && ++pedidos > 1) await new Promise(() => {}); // el segundo nodo nunca llega
      return false;
    },
  });
  await expect(page.locator(".detalle")).toHaveText("Cargando detalle…");
  expect(cruza((await page.locator(".detalle").boundingBox())!, (await page.locator("footer").boundingBox())!)).toBe(false);
});

for (const [ancho, alto] of [[360, 720], [640, 400]] as const) {
  test(`T8f-2: las cinco vistas se alcanzan con toque y teclado a ${ancho} × ${alto}`, async ({ browser }) => {
    const contexto = await browser.newContext({ viewport: { width: ancho, height: alto }, hasTouch: true });
    const page = await contexto.newPage();
    await abrir(page, "NUBE");
    await listo(page);
    const vistas = page.getByRole("button", { name: "Vistas", exact: true });
    await expect(page.locator("#herramientas button:visible")).toHaveText(["Encuadrar", "Vistas", "Medir", "Cortar", "Panel"]);
    for (const nombre of ["Planta", "Frontal", "Lateral", "Isométrica", "Paralela"]) {
      await vistas.tap();
      const boton = page.getByRole("button", { name: nombre, exact: true });
      const caja = (await boton.boundingBox())!;
      expect(Math.min(caja.width, caja.height)).toBeGreaterThanOrEqual(44);
      expect(caja.y).toBeGreaterThanOrEqual(0);
      await boton.tap();
      await expect(boton).toBeHidden();
    }
    await expect(page.locator("#btn-proyeccion")).toHaveAttribute("aria-pressed", "true");
    await vistas.focus();
    await page.keyboard.press("Enter");
    await expect(vistas).toHaveAttribute("aria-expanded", "true");
    expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
    await page.keyboard.press("Tab");
    await expect(page.getByRole("button", { name: "Planta" })).toBeFocused();
    await page.keyboard.press("Escape");
    await expect(vistas).toBeFocused();
    await expect(vistas).toHaveAttribute("aria-expanded", "false");
    await vistas.tap();
    await page.locator("header h1").tap();
    await expect(vistas).toHaveAttribute("aria-expanded", "false");
    await contexto.close();
  });
}

test("T8f-2: «Cortar» queda marcado mientras el corte esté activo y «Paralela» sigue a la tecla P", async ({ page }) => {
  await abrir(page, "NUBE");
  await listo(page);
  const cortar = page.locator("#btn-cortar");
  for (const apagar of ["Apagar", "Restablecer"]) {
    await cortar.click();
    await page.getByRole("button", { name: "Aplicar" }).click();
    await page.keyboard.press("Escape"); // suelta la herramienta; el corte queda
    await seccion(page, "Datos");
    await expect(cortar).toHaveAccessibleName("Cortar, corte activo");
    await expect(cortar).toHaveAttribute("data-activo", "");
    await cortar.click();
    await page.getByRole("button", { name: apagar }).click();
    await expect(cortar).toHaveAccessibleName("Cortar");
    await expect(cortar).not.toHaveAttribute("data-activo");
  }
  await page.locator("#lienzo").focus();
  await page.keyboard.press("p");
  await expect(page.locator("#btn-proyeccion")).toHaveAttribute("aria-pressed", "true");
});

test("T8f-3: al abrir y cerrar el panel se reencuadra, salvo que la persona haya movido la cámara", async ({ page }) => {
  await page.setViewportSize({ width: 360, height: 720 });
  await abrir(page, "NUBE");
  await listo(page);
  const camara = () =>
    page.evaluate(() => {
      const n = (window as any).__visorDatos.nav;
      return [...n.pos.toArray(), ...n.target.toArray()].map((v: number) => Math.round(v));
    });
  const esquinasDentro = () =>
    page.evaluate(() => {
      const v = (window as any).__visorDatos;
      const { min, max } = v.m.caja_local_m;
      const medio = (i: number) => (max[i] - min[i]) * 500;
      return [0, 1, 2, 3, 4, 5, 6, 7].every((k) => {
        const p = v.nav.pos.clone().set(...[0, 1, 2].map((i) => (k & (1 << i) ? 1 : -1) * medio(i))).project(v.esc.camara);
        return Math.abs(p.x) <= 1 && Math.abs(p.y) <= 1;
      });
    });
  const alto = () => page.locator("#lienzo").evaluate((e) => e.clientHeight);
  const inicial = await camara();
  const altoInicial = await alto();
  const panel = page.locator("#btn-panel");
  await panel.click();
  await expect.poll(alto).toBeLessThan(altoInicial);
  await expect.poll(camara).not.toEqual(inicial);
  expect(await esquinasDentro()).toBe(true);
  await panel.click();
  await expect.poll(camara).toEqual(inicial);
  expect(await esquinasDentro()).toBe(true);
  await expect.poll(() => enReposo(page)).toBe(0);
  // control negativo: después de girar, abrir el panel no toca la cámara
  await page.locator("#lienzo").focus();
  await page.keyboard.press("ArrowLeft");
  const girada = await camara();
  await panel.click();
  await expect.poll(alto).toBeLessThan(altoInicial);
  await expect.poll(() => enReposo(page)).toBe(0);
  expect(await camara()).toEqual(girada);
});

for (const [ancho, alto] of [[1280, 800], [360, 720]] as const) {
  test(`T8f-4: mediciones de miles de metros sin desplazamiento lateral y copiar conserva el foco (${ancho} px)`, async ({ page, context }) => {
    await context.grantPermissions(["clipboard-read", "clipboard-write"]);
    await page.setViewportSize({ width: ancho, height: alto });
    await abrir(page, "NUBE");
    await listo(page);
    await page.locator("#btn-medir").click();
    await seccion(page, "Resultados");
    const copiar = page.locator("#sec-1").getByRole("button", { name: "Copiar", exact: true });
    await expect(copiar).toBeDisabled();
    await expect(page.getByRole("button", { name: "Borrar", exact: true })).toBeDisabled();
    await page.evaluate(() => {
      const v = (window as any).__visorDatos;
      for (const local of [[0, 0, 0], [-8191.999, -8191.999, -8191.999]]) v.mediciones.agregar({ mundo: v.nav.pos.clone().set(0, 0, 0), local });
    });
    await expect(page.locator(".mediciones li")).toContainText("ΔZ −8.191,999");
    expect(await page.locator("#secciones").evaluate((e) => e.scrollWidth - e.clientWidth)).toBeLessThanOrEqual(0);
    await copiar.focus();
    await page.keyboard.press("Enter");
    await expect(page.locator("#sec-1")).toContainText("Copiado.");
    await expect(copiar).toBeFocused();
    expect(await page.evaluate(() => navigator.clipboard.readText())).toContain("-8191.999");
  });
}

test("T8f-4: el resalte distingue dos caras y mantiene un tono en cada una; Información muestra el último punto", async ({ page }) => {
  await abrir(page, "IFC");
  await listo(page);
  await seccion(page, "Elementos");
  await page.getByLabel("Buscar elemento").fill("C-01");
  await page.getByLabel("Buscar elemento").press("Enter");
  await expect(page.getByRole("button", { name: "Enfocar" })).toHaveCount(1);
  await page.locator("#lienzo").focus();
  await page.keyboard.press("z");
  await listo(page);
  const tonos = async (puntos: number[][]) => {
    const r = new Set<string>();
    for (const p of puntos) r.add((await color(page, p)).join(","));
    return [...r];
  };
  const tapa = await tonos([[0.5, 0.5, 4], [1, 1.5, 4], [1.5, 1, 4]]);
  const frente = await tonos([[0.5, 0, 1], [1, 0, 2], [1.5, 0, 3]]);
  expect(tapa).toHaveLength(1);
  expect(frente).toHaveLength(1);
  expect(tapa[0]).not.toBe(frente[0]);
  await page.mouse.click(...(await pixel(page, [1, 1, 4])));
  await seccion(page, "Datos");
  await expect(page.locator("#sec-3")).toContainText("Último punto elegido (m locales): X 1,0");
});

/** Dirección en pantalla (derecha, abajo) de cada eje del indicador, en unidades de su largo. */
const ejes = (page: Page) =>
  page.locator("#ejes line").evaluateAll((l) => Object.fromEntries(l.map((e) => [e.getAttribute("data-eje"), [Number(e.getAttribute("x2")) / 18, Number(e.getAttribute("y2")) / 18]])));

test("ejes: siguen la cámara, se leen por letra y no agregan dibujos", async ({ page }) => {
  await abrir(page, "NUBE");
  await listo(page);
  await expect(page.locator("#ejes text")).toHaveText(["X", "Y", "Z"]);
  const cerca = (v: number[], x: number, y: number) => {
    expect(v[0]).toBeCloseTo(x, 1);
    expect(v[1]).toBeCloseTo(y, 1);
  };
  await page.getByRole("button", { name: "Planta" }).click();
  await expect.poll(async () => (await ejes(page)).X[0]).toBeCloseTo(1, 1);
  let e = await ejes(page);
  cerca(e.X, 1, 0); // X a la derecha
  cerca(e.Y, 0, -1); // Y arriba
  cerca(e.Z, 0, 0); // Z hacia la persona
  await page.getByRole("button", { name: "Frontal" }).click();
  await expect.poll(async () => (await ejes(page)).Z[1]).toBeCloseTo(-1, 1);
  e = await ejes(page);
  cerca(e.X, 1, 0);
  cerca(e.Y, 0, 0);
  await page.locator("#lienzo").focus();
  await page.keyboard.press("ArrowLeft");
  await expect.poll(async () => Math.abs((await ejes(page)).Y[0])).toBeGreaterThan(0.1);
  await expect.poll(() => enReposo(page)).toBe(0);
  expect(await page.locator("#ejes button, #ejes a").count()).toBe(0);
});

for (const [ancho, alto] of [[1280, 800], [360, 720], [640, 400]] as const) {
  test(`ejes: visibles sin cruzar avisos ni línea de marco a ${ancho} × ${alto}`, async ({ page }) => {
    await page.setViewportSize({ width: ancho, height: alto });
    await abrir(page, "IFC"); // trae el aviso de elementos no mostrados
    await listo(page);
    for (let vuelta = 0; vuelta < 2; vuelta++) {
      const indicador = (await page.locator("#ejes").boundingBox())!;
      const escena = (await page.locator("main").boundingBox())!;
      expect(indicador.y).toBeGreaterThanOrEqual(escena.y);
      expect(cruza(indicador, (await page.locator("footer").boundingBox())!)).toBe(false);
      expect(cruza(indicador, (await page.locator("#avisos button").boundingBox())!)).toBe(false);
      // la otra posición del panel
      if (ancho > 640) await seccion(page, "Datos");
      else await page.locator("#btn-panel").click();
      await expect.poll(() => enReposo(page)).toBe(0);
    }
  });
}

test("C2: con un nodo retenido la nube se ve, se navega y al cortarse la conexión sigue visible", async ({ page }) => {
  let pedidos = 0;
  let cortar!: () => void;
  const corte = new Promise<void>((ok) => (cortar = ok));
  await abrir(page, "NUBE", {
    responder: async (r, route) => {
      if (r !== "octree.bin" || ++pedidos === 1) return false;
      await corte;
      await route.fulfill({ status: 500, body: "x" });
      return true;
    },
  });
  await expect(page.locator(".detalle")).toHaveText("Cargando detalle…");
  await expect(page.locator("#estado")).toBeHidden();
  const camara = () => page.evaluate(() => (window as any).__visorDatos.nav.pos.toArray() as number[]);
  const antes = await camara();
  await page.locator("#lienzo").focus();
  await page.keyboard.press("ArrowLeft");
  expect(await camara()).not.toEqual(antes);
  cortar();
  await expect(page.getByRole("alert")).toContainText("Se perdió la conexión.");
  await expect(page.locator("#lienzo")).toBeVisible();
  await expect(page.locator(".detalle")).toHaveText("");
});

test("C2: antes del primer nodo solo se lee «Abriendo»", async ({ page }) => {
  await abrir(page, "NUBE", { responder: async (r) => (r === "octree.bin" && (await new Promise(() => {})), false) });
  await expect(page.locator("#estado")).toContainText("Abriendo");
  await expect(page.locator(".detalle")).toHaveText("");
});

test("C3: el título es el mismo antes y después de cargar y no dice «Visor J.E.J.»", async ({ page }) => {
  await abrir(page, "NUBE");
  await listo(page);
  await expect(page).toHaveTitle(/· SOFOS Viewer$/);
  expect(await page.content()).not.toContain("Visor J.E.J.");
  await seccion(page, "Datos");
  await expect(page.locator("#secciones")).toContainText("Versión");
});

test("C5: campo y resultados del buscador comparten borde izquierdo", async ({ page }) => {
  await abrir(page, "IFC");
  await listo(page);
  await seccion(page, "Elementos");
  const campo = page.getByRole("searchbox", { name: "Buscar elemento" });
  await campo.fill("C-01");
  const izquierda = async (l: ReturnType<typeof page.locator>) => Math.round((await l.boundingBox())!.x);
  expect(await izquierda(page.locator(".resultados button").first())).toBe(await izquierda(campo));
  await expect(page.locator("label[for=buscar-elemento]")).toBeVisible();
});

for (const [ancho, alto, filas] of [[360, 720, 3], [640, 400, 2]] as const) {
  test(`C5: «Vistas» a ${ancho} px`, async ({ page }) => {
    await page.setViewportSize({ width: ancho, height: alto });
    await abrir(page, "NUBE");
    await listo(page);
    await page.getByRole("button", { name: "Vistas", exact: true }).click();
    const cajas = await page.locator("#vistas button").evaluateAll((b) => b.map((x) => x.getBoundingClientRect()).map((r) => [Math.round(r.x), Math.round(r.y)]));
    expect(new Set(cajas.map((c) => c[1])).size).toBeLessThanOrEqual(filas);
    if (ancho === 360) expect(new Set(cajas.map((c) => c[0])).size).toBe(2);
  });
}

test("reintento: al volver la conexión el aviso se quita solo, sin recargar y con las medidas", async ({ page }) => {
  let cortada = false;
  await abrir(page, "NUBE", { responder: async (r, route) => cortada && r === "paquete.json" && (await route.fulfill({ status: 500, body: "x" }), true) });
  await listo(page);
  await medir(page);
  // se pide un archivo que falla dos veces y después responde
  let intentos = 0;
  await page.route("**/paquetes/fx/elementos.json", async (route) => (++intentos < 3 ? route.fulfill({ status: 503, body: "x" }) : route.fulfill({ status: 200, body: "{}" })));
  await page.evaluate(() => ((window as any).__marca = 1));
  await page.evaluate(() => void (window as any).__visorDatos.fuente.pedir("elementos.json"));
  await expect(page.getByRole("alert")).toContainText("Se perdió la conexión.");
  await expect(page.getByRole("button", { name: "Copiar medidas" })).toBeVisible();
  await page.screenshot({ path: "capturas/e42b/conexion-perdida.png" });
  await expect(page.getByRole("alert")).toHaveCount(0, { timeout: 15_000 });
  expect(await page.evaluate(() => (window as any).__marca)).toBe(1);
  expect(await page.evaluate(() => (window as any).__visorDatos.mediciones.lista.length)).toBe(1);
});

test("reintento: un 500 al abrir se recupera solo", async ({ page }) => {
  let n = 0;
  await abrir(page, "NUBE", { responder: async (r, route) => r === "paquete.json" && ++n === 1 && (await route.fulfill({ status: 500, body: "x" }), true) });
  await expect(page.getByRole("alert")).toContainText("Se perdió la conexión.");
  await listo(page);
  await expect(page.getByRole("alert")).toHaveCount(0);
});

for (const conMedidas of [true, false]) {
  test(`sesión vencida ${conMedidas ? "con medidas ofrece copiarlas" : "sin medidas no ofrece copiar (control negativo)"}`, async ({ page, context }) => {
    await context.grantPermissions(["clipboard-read", "clipboard-write"]);
    await abrir(page, "NUBE");
    await listo(page);
    if (conMedidas) await medir(page);
    await page.route("**/paquetes/fx/elementos.json", (route) => route.fulfill({ status: 401 }));
    await page.evaluate(() => void (window as any).__visorDatos.fuente.pedir("elementos.json").catch(() => {}));
    await expect(page.getByRole("alert")).toContainText("Su sesión venció.");
    const copiar = page.getByRole("button", { name: "Copiar medidas" });
    if (!conMedidas) return void (await expect(copiar).toBeHidden());
    await copiar.click();
    await expect(page.getByRole("alert")).toContainText("Copiado.");
    expect(await page.evaluate(() => navigator.clipboard.readText())).toContain("M1\t");
    await page.screenshot({ path: "capturas/e42b/sesion-copiar-medidas.png" });
  });
}

// sesión limitada (encargo 35): el servidor responde 401 sin redirigir, aun a mitad de un reintento
const BORRAN = "Al continuar se borran las medidas. Cópielas antes.";
/** Carga la nube, mide si se pide (con la barra ancha; la medida se conserva al angostar) y deja fallando `elementos.json`: 503, 503 y 401. */
async function cortarYVencer(page: Page, ancho: number, conMedidas: boolean): Promise<() => number> {
  await abrir(page, "NUBE");
  await listo(page);
  if (conMedidas) await medir(page);
  await page.setViewportSize({ width: ancho, height: 800 });
  let intentos = 0;
  await page.route("**/paquetes/fx/elementos.json", (route) => route.fulfill({ status: ++intentos < 3 ? 503 : 401, body: "x" }));
  await page.evaluate(() => void (window as any).__visorDatos.fuente.pedir("elementos.json").catch(() => {}));
  return () => intentos;
}

for (const ancho of [1280, 360] as const) {
  for (const conMedidas of [true, false]) {
    test(`E42b avisos a ${ancho} ${conMedidas ? "con medidas" : "sin medidas (control negativo)"}: conexión perdida y luego 401, que queda a la vista`, async ({ page }) => {
      const intentos = await cortarYVencer(page, ancho, conMedidas);
      const aviso = page.getByRole("alert");
      const borran = aviso.getByText(BORRAN);
      await expect(aviso).toContainText("Se perdió la conexión.");
      await expect(borran).toBeVisible({ visible: conMedidas });
      if (conMedidas) await page.screenshot({ path: `capturas/e42b/aviso-conexion-${ancho}.png` });
      await expect(aviso).toContainText("Su sesión venció.", { timeout: 15_000 });
      await expect(borran).toBeVisible({ visible: conMedidas });
      if (conMedidas) await page.screenshot({ path: `capturas/e42b/aviso-sesion-${ancho}.png` });
      await page.waitForTimeout(5_000); // más que la espera siguiente: no se vuelve a pedir ni cambia el aviso
      expect(intentos()).toBe(3);
      await expect(aviso).toContainText("Su sesión venció.");
      await expect(page.getByRole("button", { name: "Ingresar" })).toBeVisible();
    });
  }
}

test.describe("E42b avisos con tacto", () => {
  test.use({ hasTouch: true, isMobile: true });
  test("a 360 los botones miden 44 px o más y no hay desborde (tema oscuro en la captura)", async ({ page }) => {
    await page.emulateMedia({ colorScheme: "dark" });
    await cortarYVencer(page, 360, true);
    expect(await page.evaluate(() => matchMedia("(pointer: coarse)").matches)).toBe(true);
    const revisar = async (nombres: string[]) => {
      for (const name of nombres) expect((await page.getByRole("alert").getByRole("button", { name }).boundingBox())!.height, name).toBeGreaterThanOrEqual(44);
      expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBeLessThanOrEqual(0);
    };
    await expect(page.getByRole("alert")).toContainText("Se perdió la conexión.");
    await revisar(["Reintentar", "Copiar medidas"]);
    await expect(page.getByRole("alert")).toContainText("Su sesión venció.", { timeout: 15_000 });
    await revisar(["Ingresar", "Copiar medidas"]);
    await page.screenshot({ path: "capturas/e42b/aviso-sesion-360-oscuro.png" });
  });
});

// A0: en paralela se dibuja también lo que queda detrás del plano de la cámara; se debe elegir lo que se ve arriba.
// [tipo, x, y local (m), cota de la cámara, distancia al objetivo (m), cota de la cara de arriba]
for (const [tipo, x, y, cota, distancia, arriba] of [
  ["NUBE", 8.25, 4.25, 1.5, 30, 2],
  ["IFC", 1, 1, 2, 2, 4],
] as const) {
  test(`A0 ${tipo}: en paralela y acercada se elige el plano de arriba`, async ({ page }) => {
    await abrir(page, tipo);
    await listo(page);
    // cámara cenital entre los dos planos superpuestos: el de arriba queda detrás y aun así se dibuja
    await page.evaluate(([x, y, z, d]) => {
      const v = (window as any).__visorDatos;
      const c = v.m.caja_local_m;
      const w = (p: number, i: number) => p * 1000 - ((c.min[i] + c.max[i]) / 2) * 1000;
      v.nav.aplicarVista([w(x, 0), w(y, 1), w(z, 2)], [w(x, 0), w(y, 1), w(z - d, 2)], true);
    }, [x, y, cota, distancia]);
    await listo(page);
    await expect.poll(() => enReposo(page)).toBe(0);
    const caja = (await page.locator("#lienzo").boundingBox())!;
    await page.mouse.click(caja.x + caja.width / 2, caja.y + caja.height / 2);
    const texto = (await page.locator("#coordenadas").textContent())!;
    const z = Number(/Z (-?[\d.,]+) m/.exec(texto)?.[1].replace(",", ".") ?? NaN);
    expect(z, texto).toBeGreaterThan(arriba - 0.01);
    expect(z, texto).toBeLessThan(arriba + 0.01);
    await page.screenshot({ path: `capturas/e42b/a0-${tipo}.png` });
  });
}

// Encargo 46 (L1): cabecera técnica. La página de desarrollo recibe los mismos `data-*` que entrega Django.
const DATOS_CABECERA = { version: "3", carpeta: "02 Nubes FX", ruta: "FX-01 / 02 Nubes FX", publicado: "28-12-2026", nombre: "Patio FX sintético", usuario: "fx-topografo" };
/** El menú que Django entrega en un <template> (core/_menu_usuario.html). */
const MENU = '<template id="plantilla-usuario"><details class="menu-usuario"><summary>Usuario: fx-topografo</summary><div class="menu-usuario__panel"><button type="button" id="boton-tema" hidden>Tema: automático</button><button type="button" id="boton-densidad" hidden>Densidad: compacta</button></div></details></template>';
async function conCabecera(page: Page, datos: Record<string, string> = DATOS_CABECERA): Promise<void> {
  await page.route(/\/visor\.html/, async (route) => {
    const r = await route.fetch();
    const atributos = Object.entries(datos).map(([k, v]) => `data-${k}="${v}"`).join(" ");
    let html = await r.text();
    if (datos.logo !== undefined) html = html.replace(/ data-logo="\/marca[^"]*"/, "");
    await route.fulfill({ response: r, body: html.replace('<div id="visor"', `${MENU}<div id="visor" ${atributos}`) });
  });
}
/** Marca, archivo y FIXTURE dentro de la ventana y la marca sin recortes. */
async function cabeceraEntera(page: Page, ancho: number, fixture = true): Promise<void> {
  await expect.poll(() => page.locator("#logo").evaluate((i: HTMLImageElement) => i.naturalWidth)).toBeGreaterThan(0);
  for (const s of ["#logo", "#marca", "#nombre", ...(fixture ? ["#fixture"] : [])]) {
    await expect(page.locator(s)).toBeVisible();
    const c = (await page.locator(s).boundingBox())!;
    expect(c.x, s).toBeGreaterThanOrEqual(0);
    expect(c.x + c.width, s).toBeLessThanOrEqual(ancho);
  }
  expect(await page.locator("#marca, #marca span").evaluateAll((m) => Math.max(...m.map((x) => x.scrollWidth - x.clientWidth)))).toBeLessThanOrEqual(0);
  const fuera = await page.locator("header .seg:visible").evaluateAll((e, w) => e.filter((x) => x.getBoundingClientRect().right > w + 0.5).map((x) => x.className), ancho);
  expect(fuera).toEqual([]);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(ancho);
}

for (const tipo of ["NUBE", "IFC"] as const) {
  for (const [ancho, alto] of [[1440, 900], [1280, 800], [768, 1024], [390, 844], [360, 720]] as const) {
    test(`E46 cabecera ${tipo} a ${ancho} px`, async ({ page }) => {
      await page.setViewportSize({ width: ancho, height: alto });
      await conCabecera(page);
      await abrir(page, tipo);
      await listo(page);
      await cabeceraEntera(page, ancho);
      const telefono = ancho <= 640;
      expect((await page.locator("header").boundingBox())!.height).toBe(telefono ? 72 : 48);
      // los datos salen del manifiesto
      const m = await page.evaluate(() => (window as any).__visorDatos.m);
      const n = String(tipo === "NUBE" ? m.nube.puntos_publicados_adim : m.ifc.elementos_publicados_adim).replace(/\B(?=(\d{3})+$)/g, ".");
      const nombreTipo = `${tipo === "NUBE" ? "Nube" : "Modelo"} ${m.origen.formato}`;
      if (telefono) {
        await expect(page.locator("#tira")).toHaveText(`${nombreTipo} · Versión 3 · ${n} ${tipo === "NUBE" ? "puntos" : "elementos"}`);
        await expect(page.locator("#copiar-enlace")).toBeHidden();
      } else {
        await expect(page.locator("#tira")).toBeHidden();
        await expect(page.locator("#tipo")).toHaveText(nombreTipo);
        await expect(page.locator("#cantidad")).toHaveText(n);
        await expect(page.locator("#cantidad-rotulo")).toHaveText(tipo === "NUBE" ? "PUNTOS" : "ELEMENTOS MOSTRADOS");
        await expect(page.locator("#version .fecha")).toBeVisible({ visible: ancho >= 1280 });
        await expect(page.locator("#volver .ruta")).toBeVisible({ visible: ancho >= 1024 });
        await expect(page.locator("#copiar-enlace span")).toBeVisible({ visible: ancho >= 1440 });
        await expect(page.getByRole("button", { name: "Copiar enlace" })).toBeVisible();
        await expect(page.getByRole("link", { name: "Volver a Levantamiento Digital / FX-01 / 02 Nubes FX" })).toBeVisible();
      }
      expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
      const escena = (await page.locator("main").boundingBox())!;
      const antesDeL1 = telefono ? alto - 48 - 44 - 56 : alto - 44 - 40 - 28;
      expect(antesDeL1 - escena.height).toBeLessThanOrEqual(telefono ? 24 : 4);
      const libre = telefono ? escena.height / alto : (escena.width * escena.height) / (ancho * alto);
      console.log(`E46 escena ${tipo} ${ancho}×${alto}: ${libre.toFixed(3)}`);
      // los mínimos vigentes son a 1280 y 360; en los demás anchos solo se informa (a 768 manda el panel de 320 px)
      if (ancho === 1280 || ancho === 360) expect(libre).toBeGreaterThanOrEqual(0.62);
      await page.screenshot({ path: `capturas/e46/cabecera-${tipo === "NUBE" ? "nube" : "modelo"}-${ancho}.png` });
    });
  }
}

for (const ancho of [1280, 360] as const) {
  test(`E46 a ${ancho} px: marca, archivo y FIXTURE también cargando y con error`, async ({ page }) => {
    await page.setViewportSize({ width: ancho, height: 720 });
    await conCabecera(page);
    let fallar!: () => void;
    const espera = new Promise<void>((ok) => (fallar = ok));
    await abrir(page, "NUBE", {
      responder: async (r, route) => {
        if (r !== "octree.bin") return false;
        await espera;
        await route.fulfill({ status: 500, body: "x" });
        return true;
      },
    });
    await expect(page.locator("#estado")).toContainText("Abriendo");
    await expect(page.locator("#fixture")).toBeVisible();
    await cabeceraEntera(page, ancho);
    fallar();
    await expect(page.getByRole("alert")).toBeVisible();
    await cabeceraEntera(page, ancho);
    expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
    await page.screenshot({ path: `capturas/e46/cabecera-error-${ancho}.png` });
  });

  test(`E46 a ${ancho} px: un nombre de 100 caracteres se recorta sin empujar nada`, async ({ page }) => {
    const largo = "Patio FX sintético con un nombre muy largo ".padEnd(100, "x");
    await page.setViewportSize({ width: ancho, height: 720 });
    await conCabecera(page, { ...DATOS_CABECERA, nombre: largo });
    await abrir(page, "NUBE");
    await listo(page);
    await cabeceraEntera(page, ancho);
    const titulo = page.getByRole("heading", { level: 1, name: largo });
    await expect(titulo).toHaveAttribute("title", largo);
    expect(await titulo.evaluate((h) => h.scrollWidth > h.clientWidth)).toBe(true);
  });
}

test("E46: sin conteo, versión ni fecha dice «sin dato», nunca 0, y no hay enlace que copiar", async ({ page }) => {
  await abrir(page, "NUBE", { manifiesto: (m) => delete m.nube.puntos_publicados_adim });
  await listo(page);
  await expect(page.locator("#cantidad")).toHaveText("sin dato");
  await expect(page.locator("#version")).toHaveText("sin dato");
  await expect(page.locator("#copiar-enlace")).toBeHidden();
  await page.setViewportSize({ width: 390, height: 844 });
  await expect(page.locator("#tira")).toContainText("Versión sin dato · Puntos: sin dato");
});

test("E46: «Copiar enlace» lleva la versión que se está viendo", async ({ page, context }) => {
  await context.grantPermissions(["clipboard-read", "clipboard-write"]);
  await conCabecera(page);
  await abrir(page, "NUBE");
  await listo(page);
  await page.getByRole("button", { name: "Copiar enlace" }).click();
  await expect(page.getByText("Enlace copiado.")).toBeVisible();
  const enlace = new URL(await page.evaluate(() => navigator.clipboard.readText()));
  expect([enlace.pathname, enlace.searchParams.get("version"), enlace.searchParams.get("paquete")]).toEqual(["/visor.html", "3", "fx"]);
});

test("E46 control negativo: un logo de otro origen no se solicita y queda el nombre", async ({ page }) => {
  const ajenos: string[] = [];
  page.on("request", (r) => r.url().includes("otro.invalid") && ajenos.push(r.url()));
  await conCabecera(page, { ...DATOS_CABECERA, logo: "https://otro.invalid/logo.svg" });
  await abrir(page, "NUBE");
  await listo(page);
  await expect(page.locator("#marca")).toHaveText("SOFOS Viewer");
  await expect(page.locator("#logo")).toHaveCount(0);
  expect(ajenos).toEqual([]);
});

for (const [ancho, alto] of [[640, 400], [360, 720], [390, 844]] as const) {
  test(`E46 C1: la tira ${alto <= 480 ? "se oculta" : "se ve"} a ${ancho} × ${alto} e Información dice tipo y versión`, async ({ page }) => {
    await page.setViewportSize({ width: ancho, height: alto });
    await conCabecera(page);
    await abrir(page, "NUBE");
    await listo(page);
    await expect(page.locator("#tira")).toBeVisible({ visible: alto > 480 });
    expect((await page.locator("header").boundingBox())!.height).toBe(alto > 480 ? 72 : 48);
    await cabeceraEntera(page, ancho);
    await page.locator("#btn-panel").click();
    await seccion(page, "Datos");
    const formato = await page.evaluate(() => (window as any).__visorDatos.m.origen.formato);
    await expect(page.locator("#sec-3 tr").filter({ hasText: "Tipo" })).toContainText(`Nube ${formato}`);
    await expect(page.locator("#sec-3 tr").filter({ hasText: "Versión" })).toContainText("3");
    expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
    if (alto <= 480) await page.screenshot({ path: `capturas/e46/panel-abierto-${ancho}x${alto}.png` });
  });
}

for (const [ancho, alto] of [[1440, 900], [1280, 800], [360, 720], [640, 400]] as const) {
  test(`E46 C2: versión antigua avisa sin tapar los ejes ni la barra a ${ancho} × ${alto}`, async ({ page }) => {
    await page.setViewportSize({ width: ancho, height: alto });
    await page.addInitScript(() => Object.defineProperty(navigator, "clipboard", { value: { writeText: () => Promise.reject(new Error("FIXTURE")) } }));
    await conCabecera(page, { ...DATOS_CABECERA, version: "1", ultima: "false" });
    await abrir(page, "IFC"); // suma el aviso de elementos no mostrados
    await listo(page);
    const enlace = page.getByRole("link", { name: "Hay una versión más nueva" });
    // en teléfono no hay «Copiar enlace»
    if (ancho > 640) {
      await page.getByRole("button", { name: "Copiar enlace" }).click();
      await expect(page.locator(".aviso-enlace")).toHaveText("No se pudo copiar el enlace.");
    }
    for (let vuelta = 0; vuelta < 2; vuelta++) {
      await expect(enlace).toBeVisible();
      const avisos = await page.locator("#avisos > *:visible").all();
      expect(avisos.length).toBeGreaterThanOrEqual(ancho > 640 ? 3 : 2);
      const otros = await page.locator("#herramientas button:visible, #ejes").all();
      for (const aviso of avisos)
        for (const otro of otros) expect(cruza((await aviso.boundingBox())!, (await otro.boundingBox())!), await otro.evaluate((e) => e.id)).toBe(false);
      expect((await new AxeBuilder({ page }).analyze()).violations).toEqual([]);
      await page.screenshot({ path: `capturas/e46/version-antigua-${ancho}x${alto}${vuelta ? "-otro-panel" : ""}.png` });
      // la otra posición del panel: en escritorio lo abre el riel; en teléfono, «Panel»
      await page.locator(ancho > 640 ? "#riel-3" : "#btn-panel").click();
      await expect.poll(() => enReposo(page)).toBe(0);
    }
    const destino = new URL((await enlace.getAttribute("href"))!, page.url());
    expect([destino.pathname, destino.search]).toEqual(["/visor.html", ""]);
  });
}

for (const [caso, datos] of [["con la última", { ...DATOS_CABECERA, ultima: "true" }], ["sin el dato", DATOS_CABECERA]] as const) {
  test(`E46 C2 control negativo: ${caso} no hay aviso de versión`, async ({ page }) => {
    await conCabecera(page, datos);
    await abrir(page, "NUBE");
    await listo(page);
    await expect(page.getByRole("link", { name: "Hay una versión más nueva" })).toHaveCount(0);
  });
}

test("E46 C3: con tacto a 768 px el menú de usuario mide 44 × 44 y conserva su nombre", async ({ browser }) => {
  const contexto = await browser.newContext({ viewport: { width: 768, height: 1024 }, hasTouch: true, isMobile: true });
  const page = await contexto.newPage();
  await conCabecera(page);
  await abrir(page, "NUBE");
  await listo(page);
  const menu = page.locator("header .menu-usuario > summary");
  const caja = (await menu.boundingBox())!;
  expect(Math.min(caja.width, caja.height)).toBeGreaterThanOrEqual(44);
  await expect(menu).toHaveAccessibleName(/Usuario:/);
  await contexto.close();
});

test("E46 C4: el rechazo al copiar no se borra, y un intento nuevo cancela el temporizador anterior", async ({ page }) => {
  await page.addInitScript(() => {
    (window as any).__negar = false;
    Object.defineProperty(navigator, "clipboard", { value: { writeText: () => ((window as any).__negar ? Promise.reject(new Error("FIXTURE")) : Promise.resolve()) } });
  });
  await conCabecera(page);
  await abrir(page, "NUBE");
  await listo(page);
  const copiar = page.getByRole("button", { name: "Copiar enlace" });
  const aviso = page.locator(".aviso-enlace");
  // control: el éxito se borra solo
  await copiar.click();
  await expect(aviso).toHaveText("Enlace copiado.");
  await expect(aviso).toHaveText("", { timeout: 6000 });
  // éxito y enseguida rechazo: el temporizador del primero no borra el segundo
  await copiar.click();
  await expect(aviso).toHaveText("Enlace copiado.");
  await page.evaluate(() => ((window as any).__negar = true));
  await copiar.click();
  await expect(aviso).toHaveText("No se pudo copiar el enlace.");
  await page.waitForTimeout(5000);
  await expect(aviso).toHaveText("No se pudo copiar el enlace.");
});

for (const ancho of [1280, 360] as const) {
  for (const fixture of ["true", "false"] as const) {
    test(`E46 C5: sin manifiesto a ${ancho} px se ven los datos de la página (fixture ${fixture})`, async ({ page }) => {
      await page.setViewportSize({ width: ancho, height: 720 });
      await conCabecera(page, { ...DATOS_CABECERA, tipo: "Nube LAZ", fixture });
      await abrir(page, "NUBE", { responder: async (r, route) => r === "paquete.json" && (await route.fulfill({ status: 500, body: "x" }), true) });
      await expect(page.getByRole("alert")).toBeVisible();
      if (ancho === 360) await expect(page.locator("#tira")).toHaveText("Nube LAZ · Versión 3");
      else await expect(page.locator("#tipo")).toHaveText("Nube LAZ");
      await expect(page.locator("#fixture")).toBeVisible({ visible: fixture === "true" });
      await cabeceraEntera(page, ancho, fixture === "true");
      if (fixture === "true") await page.screenshot({ path: `capturas/e46/sin-manifiesto-${ancho}.png` });
    });
  }
}

test("E46 C5: con el manifiesto cargado manda el manifiesto", async ({ page }) => {
  await conCabecera(page, { ...DATOS_CABECERA, tipo: "Modelo IFC", fixture: "false" });
  await abrir(page, "NUBE");
  await listo(page);
  await expect(page.locator("#tipo")).toContainText("Nube");
  await expect(page.locator("#seg-tipo")).toHaveClass("seg nube");
  await expect(page.locator("#fixture")).toBeVisible();
});

// E48 (R1, pérdida de GPU): el visor dibuja a pedido; al volver el contexto WebGL debe pedir el cuadro
for (const tipo of ["NUBE", "IFC"] as const)
  test(`${tipo}: al restaurarse el contexto WebGL vuelve a dibujar sin que la persona toque nada`, async ({ page }) => {
    const errores: string[] = [];
    page.on("pageerror", (e) => errores.push(e.message));
    await abrir(page, tipo);
    await listo(page);
    await expect.poll(() => enReposo(page)).toBe(0);
    const lienzo = page.locator("#lienzo");
    const antes = await lienzo.screenshot();
    const renders = () => page.evaluate(() => (window as any).__visorDatos.esc.renders as number);
    const dibujados = await renders();
    await page.evaluate(async () => {
      const canvas: HTMLCanvasElement = (window as any).__visorDatos.esc.canvas;
      const ext = (window as any).__visorDatos.esc.renderer.getContext().getExtension("WEBGL_lose_context");
      const evento = (n: string) => new Promise((ok) => canvas.addEventListener(n, ok, { once: true }));
      const perdido = evento("webglcontextlost");
      ext.loseContext();
      await perdido;
      // restoreContext no se puede llamar dentro del mismo evento
      await new Promise((ok) => setTimeout(ok, 100));
      const vuelto = evento("webglcontextrestored");
      ext.restoreContext();
      await vuelto;
    });
    await expect.poll(renders).toBeGreaterThan(dibujados);
    await expect.poll(async () => (await lienzo.screenshot()).equals(antes)).toBe(true);
    expect(errores).toEqual([]);
  });
