// E66 T-D3: varios archivos juntos. Paquetes FIXTURE; el bloque `visor-conjunto` que entregará el servidor se inyecta.
import { expect, test, type Page } from "@playwright/test";
import { armarPaquete, servirPaquete } from "./util-paquete";
import { CONOCIDOS, dibujados, enReposo, estadoValido, ORIGEN_NUBE, servirNube, type OpcionesNube } from "./util-nubes";

interface Pedido {
  clase: string; // «escalon», «gNNN» o «ifc»
  d: [number, number, number]; // metros enteros respecto de ORIGEN_NUBE
  opciones?: OpcionesNube;
}
const nube = (d: Pedido["d"], clase = "escalon", opciones?: OpcionesNube): Pedido => ({ clase, d, opciones });
const ifc = (d: Pedido["d"]): Pedido => ({ clase: "ifc", d });

async function servirIfc(page: Page, prefijo: string, d: Pedido["d"]): Promise<void> {
  const { m, archivos } = armarPaquete("IFC");
  m.origen_local_m = ORIGEN_NUBE.map((v, i) => v + d[i]);
  archivos["paquete.json"] = Buffer.from(JSON.stringify(m));
  await page.route(`**${prefijo}**`, async (route) => {
    const b = archivos[new URL(route.request().url()).pathname.replace(prefijo, "")];
    return b ? route.fulfill({ status: 200, body: b }) : route.fulfill({ status: 404, body: "no existe" });
  });
}

interface Extra {
  /** No espera a que termine la carga (capas que reintentan o página bloqueada). */
  sinEsperar?: boolean;
  agregables?: unknown[];
  noCombinables?: unknown[];
  sistema?: string;
}

async function abrir(page: Page, pedidos: Pedido[], extra: Extra = {}): Promise<void> {
  for (const [k, p] of pedidos.entries()) {
    if (p.clase === "ifc") await servirIfc(page, `/conj/${k}/`, p.d);
    else await servirNube(page, `/conj/${k}/`, p.clase, p.d, p.opciones);
  }
  const datos = {
    juntos: "/visor.html",
    archivos: pedidos.map((p, k) => ({ id: k + 1, version: 1, nombre: `FIXTURE ${k + 1}`, tipo: p.clase === "ifc" ? "IFC" : "NUBE", base: `/conj/${k}/`, abrir: `/visor.html?solo=${k + 1}` })),
    agregables: extra.agregables ?? [],
    noCombinables: extra.noCombinables ?? [],
    sistema: extra.sistema,
  };
  await page.route(/\/visor\.html(\?.*)?$/, async (route) => {
    const r = await route.fetch();
    const html = (await r.text()).replace('<div id="visor"', `<script type="application/json" id="visor-conjunto">${JSON.stringify(datos)}</script><div id="visor"`);
    await route.fulfill({ response: r, body: html });
  });
  await page.goto("/visor.html");
  if (extra.sinEsperar) return;
  await expect(page.locator("#visor")).toHaveAttribute("data-cargando", "false", { timeout: 90_000 });
  // la calidad adaptable no debe cambiar el tope a mitad de la prueba (SwiftShader es lento)
  await page.evaluate(() => ((window as any).__visorDatos.calidad.fija = true));
}

/** El panel parte cerrado bajo 90rem. */
const abrirArchivos = (page: Page) => page.locator("#riel").getByRole("button", { name: "Archivos" }).click();
const visor = <T>(page: Page, expresion: string) => page.evaluate(expresion) as Promise<T>;
const fijarTope = (page: Page, n: number) => page.evaluate((x) => (window as any).__visorDatos.mod.fijarTope(x), n);
const puntosDe = (page: Page) => visor<number[]>(page, "__visorDatos.mod.capas.map(c => c.visible && c.tipo === 'NUBE' ? c.modelo.puntosCargados : 0)");
const zoom = (page: Page, f: number) =>
  page.evaluate((x) => {
    const d = (window as any).__visorDatos;
    d.nav.zoom(x, d.nav.pos.clone().set(0, 0, 0));
  }, f);
const suma = (a: number[]) => a.reduce((x, y) => x + y, 0);

/** mm de escena de un punto local del archivo corrido `d` (la escena se centra en el primero, en 16, 16, 4 m). */
const verdad = (p: readonly number[], d: readonly number[], centro = [16, 16, 4]) => p.map((v, i) => (v + d[i] - centro[i]) * 1000);

test("posición: cada archivo queda en su sitio con error de dibujo de a lo más 0,01 mm", async ({ page }) => {
  test.setTimeout(240_000);
  const d: Pedido["d"][] = [[0, 0, 0], [200, 150, 3], [10, 40, 0]];
  await abrir(page, [nube(d[0]), nube(d[1]), ifc(d[2])]);
  await enReposo(page);
  const informe = await page.evaluate(
    ([desplazamientos, conocidos]) => {
      const v = (window as any).__visorDatos;
      const vec = () => v.nav.pos.clone();
      // vértices dibujados (float32 en la GPU) frente a los enteros del archivo en float64
      const dibujo = v.mod.capas.map((c: any, k: number) => {
        let max = 0;
        let n = 0;
        c.modelo.tiles.group.parent.updateMatrixWorld(true);
        c.modelo.tiles.group.traverse((o: any) => {
          const g = o.geometry;
          if (!g?.getAttribute("position") || o.userData.resalte) return;
          const pos = g.getAttribute("position");
          const local = g.userData.local as Float64Array | undefined;
          if (!local) return;
          for (let i = 0; i < pos.count; i++, n++) {
            const dibujado = vec().fromBufferAttribute(pos, i).applyMatrix4(o.matrixWorld);
            const real = vec().set(
              (local[i * 3] + desplazamientos[k][0] - 16) * 1000,
              (local[i * 3 + 1] + desplazamientos[k][1] - 16) * 1000,
              (local[i * 3 + 2] + desplazamientos[k][2] - 4) * 1000,
            );
            max = Math.max(max, dibujado.distanceTo(real));
          }
        });
        return { n, max };
      });
      // puntos conocidos elegidos con el visor, con un rayo desde arriba
      const toques = [0, 1].flatMap((k) =>
        conocidos.map((p: number[]) => {
          const real = vec().set(...p.map((x, i) => (x + desplazamientos[k][i] - [16, 16, 4][i]) * 1000));
          const t = v.mod.capas[k].modelo.elegir({ origin: real.clone().setZ(real.z + 50_000), direction: vec().set(0, 0, -1), distanceSqToPoint: (q: any) => (q.x - real.x) ** 2 + (q.y - real.y) ** 2, intersectsSphere: () => true }, () => 5);
          return { mm: t ? t.mundo.distanceTo(real) : null, local: t ? Math.hypot(...p.map((x, i) => x - t.local[i])) * 1000 : null };
        }),
      );
      // el prisma del IFC: esquinas de su caja en la escena
      const caja = v.mod.capas[2].modelo.cajaDe(0);
      return { dibujo, toques, caja };
    },
    [d, CONOCIDOS] as const,
  );
  expect(informe.dibujo[0].n).toBeGreaterThan(1000);
  expect(informe.dibujo[1].n).toBeGreaterThan(1000);
  for (const c of informe.dibujo.slice(0, 2)) expect(c.max).toBeLessThanOrEqual(0.01);
  for (const t of informe.toques) {
    expect(t.mm).toBeLessThanOrEqual(0.01);
    expect(t.local).toBeLessThanOrEqual(0.01);
  }
  // primer prisma del IFC FIXTURE: 2 × 2 × 4 m desde el origen de su paquete
  const min = verdad([0, 0, 0], d[2]);
  const max = verdad([2, 2, 4], d[2]);
  for (let i = 0; i < 3; i++) {
    expect(Math.abs(informe.caja.min[i] - min[i])).toBeLessThanOrEqual(0.01);
    expect(Math.abs(informe.caja.max[i] - max[i])).toBeLessThanOrEqual(0.01);
  }
});

test("medida entre archivos: distancia del sistema común, con su aviso", async ({ page }) => {
  test.setTimeout(240_000);
  const d: Pedido["d"][] = [[0, 0, 0], [40, 0, 0]];
  await abrir(page, [nube(d[0]), nube(d[1])]);
  await page.getByRole("button", { name: "Planta" }).click();
  await enReposo(page);
  await page.getByRole("button", { name: "Medir" }).first().click();
  const pixel = (p: number[]) =>
    page.evaluate((mm) => {
      const v = (window as any).__visorDatos;
      const w = v.nav.pos.clone().set(...mm).project(v.esc.camara);
      const r = v.esc.canvas.getBoundingClientRect();
      return [r.left + ((w.x + 1) / 2) * r.width, r.top + ((1 - w.y) / 2) * r.height] as [number, number];
    }, p);
  for (const k of [0, 1]) await page.mouse.click(...(await pixel(verdad(CONOCIDOS[0], d[k]))));
  const medida = await visor<{ L3d_m: number; dE_m: number; entre: boolean }>(page, "__visorDatos.mediciones.lista[0]");
  expect(Math.abs(medida.L3d_m - 40) * 1000).toBeLessThanOrEqual(0.01);
  expect(Math.abs(medida.dE_m - 40) * 1000).toBeLessThanOrEqual(0.01);
  expect(medida.entre).toBe(true);
  await expect(page.locator("#guia")).toContainText("Entre archivos: depende del sistema declarado");
  // una medida dentro de un archivo no lleva el aviso
  for (const p of CONOCIDOS) await page.mouse.click(...(await pixel(verdad(p, d[0]))));
  expect(await visor<boolean>(page, "__visorDatos.mediciones.lista[1].entre")).toBe(false);
  await expect(page.locator("#guia")).not.toContainText("Entre archivos");
});

for (const [n, tope] of [[2, 400_000], [4, 1_000_000]] as const)
  test(`tope compartido: ${n} nubes recuperan el detalle tras acercarse y alejarse`, async ({ page }) => {
    test.setTimeout(420_000);
    const d: Pedido["d"][] = [[0, 0, 0], [40, 0, 0], [0, 40, 0], [40, 40, 0]];
    await abrir(page, d.slice(0, n).map((x) => nube(x, "g1000000")));
    await fijarTope(page, tope);
    await estadoValido(page, tope);
    await zoom(page, 0.2);
    await estadoValido(page, tope);
    await zoom(page, 30);
    await estadoValido(page, tope);
    await page.getByRole("button", { name: "Encuadrar", exact: true }).click();
    await estadoValido(page, tope);
  });

test("una nube fuera del encuadre no reserva puntos; ocultar libera y volver a mostrar respeta el tope", async ({ page }) => {
  test.setTimeout(420_000);
  // los niveles del FIXTURE suman 20.000, 100.000 y 420.000: con 500.000, la nube encuadrada pasa de la mitad del tope
  const tope = 500_000;
  await abrir(page, [nube([0, 0, 0], "g1000000"), nube([200, 0, 0], "g1000000")]);
  await fijarTope(page, tope);
  await estadoValido(page, tope);
  await page.getByRole("button", { name: "Planta" }).click();
  await abrirArchivos(page);
  await page.getByRole("button", { name: "Encuadrar FIXTURE 1" }).click();
  await estadoValido(page, tope);
  const cerca = await puntosDe(page);
  expect(cerca[1]).toBe(0);
  expect(cerca[0]).toBeGreaterThan(tope / 2);
  await page.getByRole("button", { name: "Encuadrar", exact: true }).click();
  await estadoValido(page, tope);
  await page.getByRole("button", { name: "Ocultar FIXTURE 2" }).click();
  await estadoValido(page, tope);
  const oculta = await puntosDe(page);
  expect(oculta[1]).toBe(0);
  // sobre una nube oculta no se elige
  expect(await visor<boolean>(page, "(() => { const v = __visorDatos; const o = v.nav.pos.clone().set(200000, 0, 50000); const r = { origin: o, direction: o.clone().set(0, 0, -1), distanceSqToPoint: () => 0, intersectsSphere: () => true }; const t = v.mod.elegir(r, () => 1e9); return t === null || t.capa !== 1; })()")).toBe(true);
  await page.getByRole("button", { name: "Mostrar FIXTURE 2" }).click();
  await estadoValido(page, tope);
  expect(suma(await puntosDe(page))).toBeLessThanOrEqual(tope);
  expect((await puntosDe(page))[1]).toBeGreaterThan(0);
});

test("caché llena: avisa de la nube y se quita al volver la caché normal", async ({ page }) => {
  test.setTimeout(240_000);
  await abrir(page, [nube([0, 0, 0], "g1000000"), nube([40, 0, 0], "g1000000")]);
  await enReposo(page);
  const aviso = page.locator("#avisos").getByText("No cabe todo el detalle en memoria. Oculte un archivo o acérquese.");
  await expect(aviso).toHaveCount(0); // control: con la caché normal no hay aviso
  await visor(page, "(() => { const c = __visorDatos.mod.capas[0].modelo.tiles.lruCache; window.__cache = [c.maxBytesSize, c.minBytesSize, c.minSize]; Object.assign(c, { maxBytesSize: 4e6, minBytesSize: 3e6, minSize: 0 }); __visorDatos.mod.fijarTope(4000000); })()");
  await zoom(page, 0.5);
  await expect(aviso).toBeVisible({ timeout: 60_000 });
  // con el marco del aviso de elementos
  await expect(page.locator("#avisos .aviso-memoria")).toHaveCSS("border-top-style", "solid");
  // sin nada que ocultar, el texto es el de un solo archivo
  await abrirArchivos(page);
  await page.getByRole("button", { name: "Ocultar FIXTURE 2" }).click();
  await expect(page.locator("#avisos .aviso-memoria")).toHaveText("No cabe todo el detalle en memoria. Acérquese.");
  await page.getByRole("button", { name: "Mostrar FIXTURE 2" }).click();
  await expect(aviso).toBeVisible();
  await visor(page, "(() => { const c = __visorDatos.mod.capas[0].modelo.tiles.lruCache; [c.maxBytesSize, c.minBytesSize, c.minSize] = window.__cache; __visorDatos.mod.fijarTope(1000000); })()");
  await zoom(page, 2);
  await expect(aviso).toHaveCount(0, { timeout: 60_000 });
});

test("dos modelos con el mismo número de elemento: se destaca solo el elegido", async ({ page }) => {
  await abrir(page, [ifc([0, 0, 0]), ifc([0, 20, 0])]);
  await enReposo(page);
  await page.locator("#riel").getByRole("button", { name: "Elementos" }).click();
  await page.getByLabel("Buscar elemento").fill("Columna");
  await expect(page.getByRole("list", { name: "Resultados" }).getByRole("button")).toHaveCount(2);
  await page.getByRole("button", { name: /Columna C-01 .* FIXTURE 2/ }).click();
  const resaltes = () => visor<number[]>(page, "__visorDatos.mod.capas.map(c => c.modelo.resaltes.length)");
  await expect.poll(resaltes).toEqual([0, 1]);
  await page.getByRole("button", { name: /Columna C-01 .* FIXTURE 1/ }).click();
  await expect.poll(resaltes).toEqual([1, 0]);
});

test("una capa retirada se oculta con aviso y las demás siguen", async ({ page }) => {
  await abrir(page, [
    nube([0, 0, 0]),
    nube([40, 0, 0], "escalon", { responder: async (ruta, route) => (ruta === "octree.bin" ? (await route.fulfill({ status: 404, body: "" }), true) : false) }),
  ]);
  await expect(page.locator("#avisos")).toContainText("FIXTURE 2: ya no está disponible");
  await expect(page.locator("#visor")).not.toHaveClass(/bloqueado/);
  await abrirArchivos(page);
  await expect(page.getByRole("button", { name: "Ocultar FIXTURE 1" })).toBeVisible();
  await expect(page.getByRole("button", { name: "Ocultar FIXTURE 2" })).toHaveCount(0);
  await enReposo(page);
  const p = await puntosDe(page);
  expect(p[0]).toBeGreaterThan(0);
  expect(p[1]).toBe(0);
});

test("falla de red en una capa: la otra sigue y la caída se recupera", async ({ page }) => {
  test.setTimeout(240_000);
  let caida = true;
  await abrir(page, [
    nube([0, 0, 0]),
    nube([40, 0, 0], "escalon", { responder: async (ruta, route) => (caida && ruta === "octree.bin" ? (await route.abort(), true) : false) }),
  ], { sinEsperar: true }); // con la capa reintentando, la carga no termina
  await expect(page.locator("#avisos")).toContainText("FIXTURE 2: se perdió la conexión");
  await expect(page.locator("#visor")).not.toHaveClass(/bloqueado/);
  await expect.poll(async () => (await puntosDe(page))[0]).toBeGreaterThan(0);
  caida = false;
  await expect.poll(async () => (await puntosDe(page))[1], { timeout: 90_000 }).toBeGreaterThan(0);
  await expect(page.locator("#avisos")).not.toContainText("se perdió la conexión");
});

test("agregar y quitar recargan con la dirección nueva; con medidas, advierte antes", async ({ page }) => {
  await abrir(page, [nube([0, 0, 0]), nube([40, 0, 0])], {
    agregables: [{ id: 9, version: 2, nombre: "FIXTURE 9", tipo: "NUBE" }],
    noCombinables: [{ nombre: "FIXTURE 8", motivo: "Sin sistema declarado.", abrir: "/visor.html?solo=8" }],
  });
  await enReposo(page);
  await abrirArchivos(page);
  await expect(page.getByText("Sin sistema declarado.")).toBeVisible();
  await expect(page.getByRole("link", { name: "Abrir solo FIXTURE 8" })).toBeVisible();
  await visor(page, "(() => { const v = __visorDatos; const t = { mundo: v.nav.target.clone(), local: [0, 0, 0] }; v.mediciones.agregar(t); v.mediciones.agregar(t); })()");
  await page.getByRole("button", { name: "Agregar FIXTURE 9" }).click();
  await expect(page.getByRole("alert")).toContainText("Al continuar se borran las medidas. Cópielas antes.");
  await page.getByRole("button", { name: "Cancelar" }).click();
  await expect(page.getByRole("alert")).toHaveCount(0);
  await page.getByRole("button", { name: "Agregar FIXTURE 9" }).click();
  await page.getByRole("button", { name: "Continuar" }).click();
  await page.waitForURL(/\?v=1:1&v=2:1&v=9:2$/);
});

test("cajas que no se tocan: aviso con la distancia; más de 8.192 m: se rechaza", async ({ page }) => {
  await abrir(page, [nube([0, 0, 0]), nube([100, 0, 0])]);
  await expect(page.locator("#avisos")).toContainText("FIXTURE 1 y FIXTURE 2 no se tocan: están a 68 m. Si deberían coincidir, revise el sistema declarado.");
  const separacion = page.locator("#avisos .aviso-separado");
  await expect(separacion).toHaveCSS("border-top-style", "solid");
  // los avisos vacíos no corren al primero
  expect((await separacion.boundingBox())!.x).toBe((await page.locator("#avisos").boundingBox())!.x);
  // la «×» va después del texto, no dentro
  const fuera = await separacion.evaluate((p) => {
    const r = document.createRange();
    const texto = [...p.childNodes].find((n) => n.nodeType === Node.TEXT_NODE)!;
    r.selectNodeContents(texto);
    return p.querySelector("button")!.getBoundingClientRect().left - r.getBoundingClientRect().right;
  });
  expect(fuera).toBeGreaterThanOrEqual(0);
  await page.getByRole("button", { name: "Cerrar aviso" }).click();
  await expect(page.locator("#avisos")).not.toContainText("no se tocan");
  await page.unrouteAll({ behavior: "ignoreErrors" });
  await abrir(page, [nube([0, 0, 0]), nube([9000, 0, 0])], { sinEsperar: true });
  await expect(page.locator("#estado")).toContainText("Revise el sistema declarado");
});

test("si el primer archivo no abre, la referencia es el que sí abre: coordenadas y corte en el mismo marco", async ({ page }) => {
  test.setTimeout(240_000);
  // su manifiesto se lee, pero `metadata.json` no pasa la verificación: la capa no llega a abrirse
  const rota: OpcionesNube = { responder: async (ruta, route) => (ruta === "metadata.json" ? (await route.fulfill({ status: 200, body: "{}" }), true) : false) };
  await abrir(page, [nube([0, 0, 0], "escalon", rota), nube([40, 0, 0])]);
  await page.getByRole("button", { name: "Planta" }).click();
  await enReposo(page);
  // píxel del punto conocido del segundo archivo, a partir de donde quedó dibujado
  const [x, y] = await page.evaluate((p) => {
    const v = (window as any).__visorDatos;
    const contenedor = v.mod.capas[0].modelo.tiles.group.parent;
    contenedor.updateMatrixWorld(true);
    const w = v.nav.pos.clone().set(...p).applyMatrix4(contenedor.matrixWorld).project(v.esc.camara);
    const r = v.esc.canvas.getBoundingClientRect();
    return [r.left + ((w.x + 1) / 2) * r.width, r.top + ((1 - w.y) / 2) * r.height] as [number, number];
  }, CONOCIDOS[0]);
  await page.getByRole("button", { name: "Medir" }).first().click();
  await page.mouse.click(x, y);
  const pie = page.locator("#coordenadas");
  await expect(pie).toContainText("X 8,123 m · Y 8,250 m · Z 6,500 m");
  // el corte usa el marco de la referencia: local = escena + centro de su caja
  const error = await page.evaluate((p) => {
    const v = (window as any).__visorDatos;
    const contenedor = v.mod.capas[0].modelo.tiles.group.parent;
    const real = v.nav.pos.clone().set(...p).applyMatrix4(contenedor.matrixWorld);
    const c = v.m.caja_local_m;
    const centro = [0, 1, 2].map((i) => ((c.min[i] + c.max[i]) / 2) * 1000);
    const t = v.mod.elegir({ origin: real.clone().setZ(real.z + 50_000), direction: real.clone().set(0, 0, -1), distanceSqToPoint: (q: any) => (q.x - real.x) ** 2 + (q.y - real.y) ** 2, intersectsSphere: () => true }, () => 5);
    return Math.hypot(...[0, 1, 2].map((i) => (t.comun[i] - p[i]) * 1000), ...[0, 1, 2].map((i) => t.comun[i] * 1000 - (t.mundo.getComponent(i) + centro[i])));
  }, CONOCIDOS[0]);
  expect(error).toBeLessThanOrEqual(0.01);
  await expect(pie).toContainText("(locales de FIXTURE 2)");
  await expect(page).toHaveTitle("1 de 2 archivos · SOFOS Viewer");
  await expect(page.locator("#tira")).toHaveText("Conjunto · 1 de 2 archivos");
});

for (const tipo of ["IFC", "NUBE"] as const)
  test(`un solo archivo (${tipo}): el aviso de memoria sale con la caché forzada y no con la normal`, async ({ page }) => {
    test.setTimeout(240_000);
    await servirPaquete(page, tipo);
    await page.goto("/visor.html?paquete=fx");
    await expect(page.locator("#visor")).toHaveAttribute("data-cargando", "false", { timeout: 90_000 });
    await enReposo(page);
    const aviso = page.locator("#avisos").getByText(tipo === "IFC" ? "El modelo puede verse incompleto: falta memoria en este equipo." : "No cabe todo el detalle en memoria. Acérquese.");
    await expect(aviso).toHaveCount(0); // control: con la caché normal no hay aviso
    await visor(page, "(() => { const m = __visorDatos.mod; const c = m.tiles.lruCache; Object.assign(c, { maxSize: 0, minSize: 0, maxBytesSize: 0, minBytesSize: 0 }); [...c.itemSet.keys()].forEach((x) => c.remove(x)); m.actualizar(); })()");
    await expect(aviso).toBeVisible({ timeout: 60_000 });
  });

test.describe("teléfono", () => {
  test.use({ viewport: { width: 360, height: 780 } });
  test("carga hasta dos archivos y ofrece abrir solo los demás", async ({ page }) => {
    await abrir(page, [nube([0, 0, 0]), nube([40, 0, 0]), nube([0, 40, 0])], { agregables: [{ id: 9, version: 1, nombre: "FIXTURE 9", tipo: "NUBE" }] });
    expect(await visor<number>(page, "__visorDatos.mod.capas.length")).toBe(2);
    await page.locator("#btn-panel").click();
    await expect(page.getByRole("link", { name: "Abrir solo FIXTURE 3" })).toBeVisible();
    await dibujados(page, 1);
    await expect(page).toHaveTitle("2 de 3 archivos · SOFOS Viewer");
    await expect(page.locator("#tira")).toHaveText("Conjunto · 2 de 3 archivos");
    await expect(page.getByRole("heading", { name: "No se muestran en este dispositivo" })).toBeVisible();
    await expect(page.getByText("Máximo 2 archivos. Quite uno para agregar otro.")).toHaveCount(1);
  });
});

for (const sistema of ["Sistema FIXTURE", undefined])
  test(`barra inferior ${sistema ? "con" : "sin"} sistema declarado: la advertencia sigue`, async ({ page }) => {
    await abrir(page, [nube([0, 0, 0]), nube([40, 0, 0])], { sistema });
    const barra = page.locator("#georef");
    await expect(barra).toHaveText(sistema ? `Sistema declarado: ${sistema} · EPSG y datum: pendientes` : "Georreferencia: pendiente de declarar");
    await expect(barra).toHaveClass(/aviso/);
    await expect(barra.locator("svg")).toHaveCount(1);
    for (const id of ["#epsg", "#datum"]) await expect(page.locator(id)).toBeVisible({ visible: !sistema });
    await expect(page.locator("#georef-movil")).toHaveText(sistema ? "Sistema declarado · EPSG y datum: pendientes" : "Georreferencia: pendiente");
    const datos = page.locator("#sec-3 .datos-archivo").first().locator("table").first().locator("td");
    await expect(datos.first()).toHaveText(sistema ? "Sistema declarado" : "Georreferencia");
    await expect(datos.nth(1)).toHaveText(sistema ?? "pendiente de declarar");
    await expect(page.locator("#sec-3 .datos-archivo").first().locator("p.aviso")).toHaveText(
      `El archivo trae un sistema de coordenadas. ${sistema ? "No se comparó con el sistema declarado." : "No se usa hasta que una persona lo declare."}`,
    );
  });

const NOMBRE_LARGO = "Sistema FIXTURE ".padEnd(100, "x"); // 100 es el máximo del nombre

/** Pulsa el primer punto conocido, en planta: llena las coordenadas de la barra. */
async function elegirPunto(page: Page): Promise<void> {
  // de 40 a 64rem las vistas están tras «Vistas»
  const vistas = page.locator("#herramientas").getByRole("button", { name: "Vistas" });
  if (await vistas.isVisible()) await vistas.click();
  await page.getByRole("button", { name: "Planta" }).click();
  await enReposo(page);
  const xy = await page.evaluate((mm) => {
    const v = (window as any).__visorDatos;
    const w = v.nav.pos.clone().set(...mm).project(v.esc.camara);
    const r = v.esc.canvas.getBoundingClientRect();
    return [r.left + ((w.x + 1) / 2) * r.width, r.top + ((1 - w.y) / 2) * r.height] as [number, number];
  }, verdad(CONOCIDOS[0], [0, 0, 0]));
  await page.mouse.click(...xy);
  await expect(page.locator("#coordenadas")).toContainText("locales de FIXTURE 1");
}

for (const ancho of [641, 768, 1023, 1024, 1280])
  test(`nombre de sistema largo a ${ancho} px: ceden marco, unidad y el nombre; se ven las coordenadas y la advertencia`, async ({ page }) => {
    await page.setViewportSize({ width: ancho, height: 720 });
    await abrir(page, [nube([0, 0, 0]), nube([40, 0, 0])], { sistema: NOMBRE_LARGO });
    await elegirPunto(page);
    for (const dato of [page.locator("footer > .ancho", { hasText: "Marco:" }), page.locator("#unidad")]) await expect(dato).toBeVisible({ visible: ancho >= 1024 });
    const barra = await page.evaluate(() => {
      const pie = document.querySelector("footer")!;
      const limite = pie.getBoundingClientRect().right;
      const nombre = document.querySelector<HTMLElement>(".georef-nombre")!;
      const georef = nombre.parentElement!;
      const coordenadas = document.querySelector<HTMLElement>("#coordenadas")!;
      const rango = document.createRange();
      rango.selectNodeContents(georef.lastChild!);
      const fin = rango.getBoundingClientRect().right;
      let sigue = georef.nextElementSibling!;
      while (!sigue.getClientRects().length) sigue = sigue.nextElementSibling!;
      return {
        recortado: nombre.scrollWidth > nombre.clientWidth,
        nombreVisible: nombre.getBoundingClientRect().width > 0,
        titulo: nombre.title,
        advertencia: fin <= georef.getBoundingClientRect().right + 0.5 && fin <= sigue.getBoundingClientRect().left + 0.5,
        coordenadas: coordenadas.getBoundingClientRect().right <= limite && coordenadas.scrollWidth <= coordenadas.clientWidth + 1,
        sinDesborde: pie.scrollWidth <= pie.clientWidth,
      };
    });
    // a 641 px no se exige que quede ancho para el nombre
    expect(barra).toEqual({ recortado: true, nombreVisible: ancho === 641 ? barra.nombreVisible : true, titulo: NOMBRE_LARGO, advertencia: true, coordenadas: true, sinDesborde: true });
  });

for (const ancho of [768, 1023, 1024])
  test(`sin sistema declarado a ${ancho} px: EPSG y datum ceden bajo 64rem`, async ({ page }) => {
    await page.setViewportSize({ width: ancho, height: 720 });
    await abrir(page, [nube([0, 0, 0]), nube([40, 0, 0])]);
    await elegirPunto(page);
    for (const id of ["#epsg", "#datum"]) await expect(page.locator(id)).toBeVisible({ visible: ancho >= 1024 });
    // a 768 px las coordenadas todavía se recortan (pendiente de definición): solo se exige que quepan a 1023
    if (ancho === 1023) expect(await page.locator("footer").evaluate((f) => f.scrollWidth <= f.clientWidth)).toBe(true);
  });

test.describe("teléfono con sistema declarado", () => {
  test.use({ viewport: { width: 360, height: 780 } });
  test("el botón se ve completo y lleva al nombre en Datos", async ({ page }) => {
    await abrir(page, [nube([0, 0, 0]), nube([40, 0, 0])], { sistema: NOMBRE_LARGO });
    const boton = page.locator("#georef-movil");
    await expect(boton).toHaveText("Sistema declarado · EPSG y datum: pendientes");
    const caja = (await boton.boundingBox())!;
    expect(caja.x + caja.width).toBeLessThanOrEqual(360);
    expect(await page.locator("footer").evaluate((f) => f.scrollWidth <= f.clientWidth)).toBe(true);
    await expect(page.locator("#georef")).toBeHidden();
    await boton.click();
    await expect(page.locator("#sec-3").getByText(NOMBRE_LARGO).first()).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= 360)).toBe(true);
    if (process.env.CAPTURAS_DETALLES) await page.screenshot({ path: `${process.env.CAPTURAS_DETALLES}/360_10_datos_con_sistema.png` });
  });
});

test("panel Archivos: aire entre los botones y «Color y tamaño»", async ({ page }) => {
  await abrir(page, [nube([0, 0, 0]), nube([40, 0, 0])]);
  await abrirArchivos(page);
  const fila = (await page.locator("#secciones .archivos li").first().locator("> .fila").boundingBox())!;
  const detalle = (await page.locator("#secciones .archivos li").first().locator("> details").boundingBox())!;
  expect(detalle.y - (fila.y + fila.height)).toBeGreaterThanOrEqual(6);
});

test("un solo archivo declarado: la barra inferior lo dice", async ({ page }) => {
  await servirPaquete(page, "NUBE");
  await page.route(/\/visor\.html(\?.*)?$/, async (route) => {
    const r = await route.fetch();
    await route.fulfill({ response: r, body: (await r.text()).replace('<div id="visor"', '<div id="visor" data-sistema="Sistema FIXTURE"') });
  });
  await page.goto("/visor.html?paquete=fx");
  await expect(page.locator("#georef")).toHaveText("Sistema declarado: Sistema FIXTURE · EPSG y datum: pendientes");
  await expect(page.locator("#sec-3")).toContainText("Sistema declaradoSistema FIXTUREGeorreferenciaEPSG y datum pendientes");
});
