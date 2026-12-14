// Visor v3 T6: shell de regiones, divisores accesibles, persistencia, F6, hojas y áreas del lienzo. Solo datos sintéticos FIXTURE.
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { test, type Page } from "@playwright/test";
import { abrir, clicEn, estado, expect, tecla } from "./util";

const caja = async (page: Page, sel: string) => (await page.locator(sel).boundingBox())!;
const shell = (page: Page) => page.evaluate(() => (window as any).__jej.shell());
const ejecutar = (page: Page, id: string) => page.evaluate((i) => (window as any).__jej.ejecutar(i), id);
const valores = async (page: Page, sel: string) => ({
  now: Number(await page.locator(sel).getAttribute("aria-valuenow")),
  min: Number(await page.locator(sel).getAttribute("aria-valuemin")),
  max: Number(await page.locator(sel).getAttribute("aria-valuemax")),
});

test("T6: regiones por defecto a 1280×800 (compacta): 32 · 28+40 · 260/320 · inferior 28 · estado 28 · lienzo 692×644", async ({ page }) => {
  await abrir(page);
  expect((await caja(page, "#cabecera")).height).toBe(32);
  expect((await caja(page, "#cinta-tabs")).height).toBe(28);
  expect((await caja(page, "#cinta-banda")).height).toBe(40);
  expect((await caja(page, "#panel-izq")).width).toBe(260);
  expect((await caja(page, "#panel-der")).width).toBe(320);
  expect((await caja(page, "#dock-inf")).height).toBe(28);
  expect((await caja(page, "#barra-estado")).height).toBe(28);
  const l = await caja(page, "#lienzo");
  expect({ w: l.width, h: l.height }).toEqual({ w: 692, h: 644 });
  expect(l.width).toBeGreaterThanOrEqual(320);
  expect(l.height).toBeGreaterThanOrEqual(240);
  // el lienzo es el único «1fr»: no hay solapes entre regiones (suma de alturas = alto de ventana)
  const hs = (await Promise.all(["#cabecera", "#cinta", "#panel-izq", "#dock-inf", "#barra-estado"].map((s) => caja(page, s)))).map((b) => b.height);
  expect(hs[0] + hs[1] + hs[2] + hs[3] + hs[4] - (await caja(page, "#panel-izq")).height + l.height).toBe(800);
});

test("T6: cada divisor es role=separator enfocable con aria-valuenow/min/max y aria-controls", async ({ page }) => {
  await abrir(page);
  const esperado: Array<[string, string, string, number, number, number, string]> = [
    ["#div-izq", "panel-izq", "vertical", 260, 200, 480, "Redimensionar el panel izquierdo"],
    ["#div-der", "panel-der", "vertical", 320, 260, 520, "Redimensionar el panel derecho"],
    ["#div-inf", "dock-inf", "horizontal", 28, 28, 400, "Redimensionar el panel inferior"],
  ];
  for (const [sel, ctrl, ori, now, min, max, nombre] of esperado) {
    const d = page.locator(sel);
    await expect(d).toHaveAttribute("role", "separator");
    await expect(d).toHaveAttribute("tabindex", "0");
    await expect(d).toHaveAttribute("aria-controls", ctrl);
    await expect(d).toHaveAttribute("aria-orientation", ori);
    await expect(d).toHaveAttribute("aria-label", nombre);
    expect(await valores(page, sel), sel).toEqual({ now, min, max });
  }
});

test("T6: flechas, Mayús, Inicio, Fin y Enter mueven cada divisor dentro de sus límites", async ({ page }) => {
  await abrir(page);
  const izq = page.locator("#div-izq");
  await izq.focus();
  await page.keyboard.press("ArrowRight");
  expect((await valores(page, "#div-izq")).now).toBe(276);
  expect((await caja(page, "#panel-izq")).width).toBe(276);
  await page.keyboard.press("Shift+ArrowLeft");
  expect((await valores(page, "#div-izq")).now).toBe(212);
  await page.keyboard.press("Home");
  expect((await caja(page, "#panel-izq")).width).toBe(200);
  await page.keyboard.press("ArrowLeft"); // control negativo: no baja del mínimo
  expect((await valores(page, "#div-izq")).now).toBe(200);
  await page.keyboard.press("End");
  expect((await caja(page, "#panel-izq")).width).toBe(480);
  await page.keyboard.press("ArrowRight"); // ni sube del máximo
  expect((await valores(page, "#div-izq")).now).toBe(480);
  expect((await caja(page, "#lienzo")).width).toBeGreaterThanOrEqual(320);

  const der = page.locator("#div-der");
  await der.focus();
  await page.keyboard.press("ArrowLeft"); // el derecho crece hacia la izquierda
  expect((await caja(page, "#panel-der")).width).toBe(336);
  await page.keyboard.press("Home");
  expect((await caja(page, "#panel-der")).width).toBe(260);

  // inferior: Enter lo abre (220), ↑ agranda, Inicio 120, Fin hasta el 50 % del alto (400)
  const inf = page.locator("#div-inf");
  await inf.focus();
  await page.keyboard.press("Enter");
  expect((await caja(page, "#dock-inf")).height).toBe(220);
  await page.keyboard.press("ArrowUp");
  expect((await caja(page, "#dock-inf")).height).toBe(236);
  await page.keyboard.press("Home");
  expect((await caja(page, "#dock-inf")).height).toBe(120);
  await page.keyboard.press("End");
  expect((await caja(page, "#dock-inf")).height).toBe(400);
  expect((await caja(page, "#lienzo")).height).toBeGreaterThanOrEqual(240);
  await page.keyboard.press("Enter"); // pliega
  expect((await caja(page, "#dock-inf")).height).toBe(28);
});

test("T6: el arrastre con el puntero mueve el divisor y respeta los límites", async ({ page }) => {
  await abrir(page);
  const b = await caja(page, "#div-izq");
  const x = b.x + b.width / 2;
  const y = b.y + b.height / 2;
  await page.mouse.move(x, y);
  await page.mouse.down();
  await page.mouse.move(x + 40, y, { steps: 4 });
  await page.mouse.up();
  expect((await caja(page, "#panel-izq")).width).toBe(300);
  const b2 = await caja(page, "#div-izq");
  await page.mouse.move(b2.x + 2, y);
  await page.mouse.down();
  await page.mouse.move(b2.x + 900, y, { steps: 4 }); // mucho más allá del máximo
  await page.mouse.up();
  expect((await caja(page, "#panel-izq")).width).toBe(480);
  expect((await caja(page, "#lienzo")).width).toBeGreaterThanOrEqual(320);
});

test("T6: la disposición persiste en localStorage jej.layout/2 y un valor inválido vuelve al defecto", async ({ page }) => {
  await abrir(page);
  await page.locator("#div-izq").focus();
  await page.keyboard.press("End");
  await page.locator("#div-inf").focus();
  await page.keyboard.press("Enter");
  const guardado = JSON.parse((await page.evaluate(() => localStorage.getItem("jej.layout/2")))!);
  expect(guardado).toEqual({ v: 2, paneles: {}, izq: { ancho: 480, abierto: true }, der: { ancho: 320, abierto: true }, inf: { alto: 220, abierto: true } });
  await page.reload();
  await page.waitForFunction(() => (window as any).__jej?.listo === true);
  expect((await caja(page, "#panel-izq")).width).toBe(480);
  expect((await caja(page, "#dock-inf")).height).toBe(220);
  // negativo: ancho fuera de rango → defecto + aviso
  await page.evaluate(() => localStorage.setItem("jej.layout/2", JSON.stringify({ v: 2, paneles: {}, izq: { ancho: 50, abierto: true }, der: { ancho: 320, abierto: true }, inf: { alto: 220, abierto: false } })));
  await page.reload();
  await page.waitForFunction(() => (window as any).__jej?.listo === true);
  expect((await caja(page, "#panel-izq")).width).toBe(260);
  expect((await shell(page)).invalido).toBe(true);
  // «Restablecer diseño»
  await page.locator("#div-izq").focus();
  await page.keyboard.press("End");
  await ejecutar(page, "restablecer-diseno");
  expect((await caja(page, "#panel-izq")).width).toBe(260);
  expect(await page.evaluate(() => localStorage.getItem("jej.layout/2"))).toBeNull();
});

test("T6: F6 recorre las 7 regiones y Mayús+F6 las recorre al revés", async ({ page }) => {
  await abrir(page);
  const region = () => page.evaluate(() => (document.activeElement as HTMLElement | null)?.closest<HTMLElement>("[data-region]")?.dataset.region ?? "ninguna");
  await page.evaluate(() => (document.activeElement as HTMLElement | null)?.blur());
  const orden: string[] = [];
  for (let i = 0; i < 7; i++) {
    await page.keyboard.press("F6");
    orden.push(await region());
  }
  expect(orden).toEqual(["titulo", "cinta", "izq", "lienzo", "der", "inf", "estado"]);
  await page.keyboard.press("F6");
  expect(await region()).toBe("titulo"); // cíclico
  await page.keyboard.press("Shift+F6");
  expect(await region()).toBe("estado");
  await page.keyboard.press("Shift+F6");
  expect(await region()).toBe("inf");
});

test("T6: picking ±1 mm y cámara intactas tras mover los divisores", async ({ page }) => {
  await abrir(page);
  const antes = (await estado(page)).camara;
  const piezas = ["FX-L1-S02", "FX-L1-S05"];
  for (const mover of [async () => { await page.locator("#div-izq").focus(); await page.keyboard.press("End"); }, async () => { await page.locator("#div-der").focus(); await page.keyboard.press("End"); }, async () => { await page.locator("#div-inf").focus(); await page.keyboard.press("Enter"); await page.keyboard.press("End"); }]) {
    await mover();
    await page.waitForTimeout(300);
    for (const id of piezas) {
      const c = await page.evaluate((i) => (window as any).__jej.centroElemento(i), id);
      await page.evaluate((i) => (window as any).__jej.enfocar(i), id);
      await page.waitForTimeout(100);
      await clicEn(page, c);
      expect((await estado(page)).seleccion, `${id} tras mover divisores`).toContain(id);
      await tecla(page, "Escape");
    }
  }
  // la cámara de partida sigue siendo la misma al volver a encuadrar: el movimiento de divisores no la modifica por sí solo
  await ejecutar(page, "restablecer-diseno");
  await page.reload();
  await page.waitForFunction(() => (window as any).__jej?.listo === true);
  const despues = (await estado(page)).camara;
  for (let i = 0; i < 3; i++) expect(Math.abs(despues.pos[i] - antes.pos[i])).toBeLessThan(0.001);
});

test("T6: áreas del lienzo medidas (fracción de la ventana): modo lienzo ≥80 %, un dock lateral cerrado ≥60 %", async ({ page }) => {
  await abrir(page);
  const area = async () => {
    const b = await caja(page, "#lienzo");
    const v = page.viewportSize()!;
    return (b.width * b.height) / (v.width * v.height);
  };
  const defecto = await area();
  expect(defecto).toBeGreaterThan(0.4);
  await ejecutar(page, "dock-der");
  const unDock = await area();
  expect(unDock).toBeGreaterThanOrEqual(0.6);
  await ejecutar(page, "dock-der");
  await tecla(page, "h");
  const lienzo = await area();
  expect(lienzo).toBeGreaterThanOrEqual(0.8);
  test.info().annotations.push({ type: "areas", description: `defecto ${(defecto * 100).toFixed(1)} % · un dock cerrado ${(unDock * 100).toFixed(1)} % · modo lienzo ${(lienzo * 100).toFixed(1)} %` });
  // control negativo del medidor: el defecto con los dos docks abiertos NO llega a 60 %
  expect(defecto).toBeLessThan(0.6);
});

test("T6: entre 1024 y 1279 px solo hay un dock lateral abierto; abrir uno cierra el otro", async ({ page }) => {
  await page.setViewportSize({ width: 1100, height: 760 });
  await abrir(page);
  let s = await shell(page);
  expect([s.visibles.izq, s.visibles.der, s.visibles.modo]).toEqual([false, true, "uno"]); // D-3: el dock por defecto es el derecho
  await expect(page.locator("#panel-izq")).toBeHidden();
  await ejecutar(page, "dock-izq");
  s = await shell(page);
  expect([s.visibles.izq, s.visibles.der]).toEqual([true, false]);
  await expect(page.locator("#panel-der")).toBeHidden();
  await ejecutar(page, "dock-der");
  s = await shell(page);
  expect([s.visibles.izq, s.visibles.der]).toEqual([false, true]);
  expect((await caja(page, "#lienzo")).width).toBeGreaterThanOrEqual(320);
});

test("T6: bajo 1024 px los docks son hojas superpuestas que no cambian el tamaño del lienzo", async ({ page }) => {
  await page.setViewportSize({ width: 900, height: 700 });
  await abrir(page);
  await expect(page.locator("#panel-izq")).toBeHidden();
  await expect(page.locator("#panel-der")).toBeHidden();
  const antes = await caja(page, "#lienzo");
  await ejecutar(page, "dock-izq");
  await expect(page.locator("#panel-izq")).toBeVisible();
  const hoja = await caja(page, "#panel-izq");
  expect(hoja.width).toBeLessThanOrEqual(900 * 0.9);
  const despues = await caja(page, "#lienzo");
  expect({ w: despues.width, h: despues.height }).toEqual({ w: antes.width, h: antes.height });
  await ejecutar(page, "dock-izq");
  await expect(page.locator("#panel-izq")).toBeHidden();
});

// Medición del lienzo (fichas 7c/7d): modo lienzo con la banda de la cinta plegada, 2 densidades × 3 resoluciones; área de #lienzo / ventana >= 80,0 %.
// Los 6 valores (1 decimal) se acumulan en mediciones/lienzo.json (no versionada; test-results se vacía en cada corrida): cada prueba lee y fusiona el archivo
// porque Playwright reinicia el worker tras un fallo y no se puede acumular en memoria.
const RESOLUCIONES = [
  { w: 1280, h: 800 },
  { w: 1920, h: 1080 },
  { w: 1024, h: 768 },
] as const;

function registrarLienzo(clave: string, valor: number): void {
  mkdirSync("mediciones", { recursive: true });
  const f = "mediciones/lienzo.json";
  const previo = existsSync(f) ? JSON.parse(readFileSync(f, "utf8")) : { unidad: "% del área de la ventana (modo lienzo, banda de la cinta plegada)", valores: {} };
  previo.valores[clave] = valor;
  writeFileSync(f, JSON.stringify(previo, null, 2));
}

async function medirLienzo(page: Page) {
  return page.evaluate(() => {
    const c = document.getElementById("lienzo") as HTMLCanvasElement;
    const r = c.getBoundingClientRect();
    return { area: (r.width * r.height) / (innerWidth * innerHeight), ancho: r.width, anchoCanvasCss: c.width / devicePixelRatio, dpr: devicePixelRatio };
  });
}

test.describe("R-1 (7d): área del lienzo en modo lienzo >= 80,0 %", () => {
  for (const dens of ["compacta", "comoda"] as const) {
    for (const r of RESOLUCIONES) {
      const clave = `${dens} ${r.w}x${r.h}`;
      test(`${dens} ${r.w}×${r.h}`, async ({ page }) => {
        await page.setViewportSize({ width: r.w, height: r.h });
        if (dens === "comoda") await page.addInitScript(() => localStorage.setItem("jej.densidad", "comoda"));
        await abrir(page);
        await expect(page.locator("#densidad")).toHaveText(`Densidad: ${dens === "comoda" ? "cómoda" : "compacta"}`);
        await tecla(page, "h");
        await page.waitForTimeout(400);
        const m = await medirLienzo(page);
        // el canvas dibuja a su tamaño CSS real: ancho del canvas / dpr == ancho del rectángulo (±1 px)
        expect(Math.abs(m.anchoCanvasCss - m.ancho), "canvas.width/dpr == rect.width ±1 px").toBeLessThanOrEqual(1);
        registrarLienzo(clave, Math.round(m.area * 1000) / 10);
        expect(m.area, `${clave}: ${(m.area * 100).toFixed(1)} %`).toBeGreaterThanOrEqual(0.8);
      });
    }
  }

  test("la banda desplegada se superpone sin cambiar el rect de #lienzo; Esc cierra y devuelve el foco a la pestaña", async ({ page }) => {
    await abrir(page);
    await tecla(page, "h");
    await page.waitForTimeout(300);
    await expect(page.locator("#cinta-banda")).toBeHidden();
    await expect(page.locator("#cinta-salir-lienzo")).toBeVisible();
    await expect(page.locator("#cinta-salir-lienzo")).toHaveText("Salir del modo lienzo (H)");
    const plegado = await caja(page, "#lienzo");
    await page.locator("#cinta-tab-modelo").click();
    await expect(page.locator("#cinta-banda")).toBeVisible();
    expect(await page.locator("#cinta-banda").evaluate((e) => getComputedStyle(e).position)).toBe("absolute");
    const desplegado = await caja(page, "#lienzo");
    for (const k of ["x", "y", "width", "height"] as const) expect(Math.abs(desplegado[k] - plegado[k]), `rect.${k}`).toBeLessThanOrEqual(0.5);
    await page.keyboard.press("Escape");
    await expect(page.locator("#cinta-banda")).toBeHidden();
    await expect(page.locator("#cinta-tab-modelo")).toBeFocused();
    // F10 la abre con el foco en la pestaña activa; clic fuera la cierra; ejecutar un comando la cierra
    await page.keyboard.press("F10");
    await expect(page.locator("#cinta-banda")).toBeVisible();
    await expect(page.locator("#cinta-tab-modelo")).toBeFocused();
    await page.locator("#cabecera").click({ position: { x: 4, y: 4 } });
    await expect(page.locator("#cinta-banda")).toBeHidden();
    await page.locator("#cinta-tab-vista").click();
    await page.locator('#barra-cad [data-cmd="zoom-ext"]').click();
    await expect(page.locator("#cinta-banda")).toBeHidden();
    const final = await caja(page, "#lienzo");
    for (const k of ["x", "y", "width", "height"] as const) expect(Math.abs(final[k] - plegado[k]), `rect.${k}`).toBeLessThanOrEqual(0.5);
    // «Salir del modo lienzo (H)» devuelve la cinta completa
    await page.locator("#cinta-salir-lienzo").click();
    await expect(page.locator("#cinta-banda")).toBeVisible();
    await expect(page.locator("#cinta-salir-lienzo")).toBeHidden();
    expect((await shell(page)).lienzo).toBe(false);
  });

  test("negativo: con la banda forzada visible (en flujo) el área baja de 80,0 % (cómoda 1280×800)", async ({ page }) => {
    await page.addInitScript(() => localStorage.setItem("jej.densidad", "comoda"));
    await abrir(page);
    await tecla(page, "h");
    await page.addStyleTag({ content: '#app[data-paneles="ocultos"] { grid-template-rows: minmax(var(--h-titulo), auto) var(--h-cinta) minmax(0, 1fr) var(--h-dock-inf, var(--h-dock-inf-plegado)) minmax(var(--h-estado), auto) !important; } #cinta-banda { display: flex !important; position: relative !important; }' });
    await page.waitForTimeout(300);
    const m = await medirLienzo(page);
    expect(m.area).toBeLessThan(0.8);
  });

  test("negativo: con el dock inferior abierto el área baja de 80,0 % (1280×800 compacta)", async ({ page }) => {
    await abrir(page);
    await tecla(page, "h");
    await page.locator("#dock-inf-alternar").click();
    await page.waitForTimeout(400);
    const m = await medirLienzo(page);
    expect(m.area).toBeLessThan(0.8);
  });
});
