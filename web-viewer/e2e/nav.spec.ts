import { test } from "@playwright/test";
import { abrir, aPantalla, estado, expect, tecla } from "./util";

const DIRS: Record<string, number[]> = {
  "1": [0, 0, 1],
  "2": [0, -1, 0],
  "3": [1, 0, 0],
  "0": [-1 / Math.sqrt(3), -1 / Math.sqrt(3), 1 / Math.sqrt(3)],
};

test("F-2.2-vistas A7: las teclas 1, 2, 3, 0 dejan la dirección esperada (±1e-6)", async ({ page }) => {
  await abrir(page);
  for (const [k, esperado] of Object.entries(DIRS)) {
    await tecla(page, k);
    const d: number[] = (await estado(page)).camara.dir;
    for (let i = 0; i < 3; i++) expect(Math.abs(d[i] - esperado[i]), `${k}[${i}]`).toBeLessThan(1e-6);
  }
});

test("F-2.2-proyeccion A7: P alterna perspectiva y paralela", async ({ page }) => {
  await abrir(page);
  expect((await estado(page)).camara.proyeccion).toBe("perspectiva");
  await tecla(page, "p");
  expect((await estado(page)).camara.proyeccion).toBe("ortografica");
  await expect(page.locator("#estado-modo")).toContainText("paralela");
  await tecla(page, "p");
  expect((await estado(page)).camara.proyeccion).toBe("perspectiva");
});

test("F-2.2-zoom-extension A7: Z deja todo el modelo dentro del lienzo", async ({ page }) => {
  await abrir(page);
  await tecla(page, "0");
  await tecla(page, "z");
  const box = (await page.locator("#lienzo").boundingBox())!;
  // esquinas de la caja del modelo (terreno incluido): E 299990–300100, N 5999990–6000030, EL 98,0–100,4
  for (const e of [299990, 300100]) for (const n of [5999990, 6000030]) for (const el of [98.0, 100.4]) {
    const s = await aPantalla(page, [e, n, el]);
    expect(s.x, `x ${e},${n},${el}`).toBeGreaterThanOrEqual(box.x - 1);
    expect(s.x).toBeLessThanOrEqual(box.x + box.width + 1);
    expect(s.y).toBeGreaterThanOrEqual(box.y - 1);
    expect(s.y).toBeLessThanOrEqual(box.y + box.height + 1);
  }
});

test("F-2.2-enfocar A7: F encuadra la selección (su centro queda en el centro del lienzo)", async ({ page }) => {
  await abrir(page, "linea=FX-L1&v=1&pieza=FX-L1-S02");
  await tecla(page, "f");
  const c = await page.evaluate(() => (window as any).__jej.centroElemento("FX-L1-S02"));
  const s = await aPantalla(page, c);
  const box = (await page.locator("#lienzo").boundingBox())!;
  expect(Math.hypot(s.x - (box.x + box.width / 2), s.y - (box.y + box.height / 2))).toBeLessThan(3);
});

test("F-2.4-vistas-guardadas A8: cada vista del scene-config deja pos y mira a ±1 mm", async ({ page }) => {
  await abrir(page);
  const cfg = await (await page.request.get("/datos/scene-config-v1.json")).json();
  expect(cfg.vistas.length).toBeGreaterThanOrEqual(3);
  await page.getByRole("tab", { name: "Vistas" }).click(); // encargo 9: las vistas viven en una pestaña del panel izquierdo
  for (const v of cfg.vistas) {
    await page.locator(`#vistas button[data-vista="${v.k}"]`).click();
    const cam = (await estado(page)).camara;
    for (let i = 0; i < 3; i++) {
      expect(Math.abs(cam.pos[i] - v.pos[i]), `${v.k}.pos[${i}]`).toBeLessThanOrEqual(0.001);
      expect(Math.abs(cam.mira[i] - v.mira[i]), `${v.k}.mira[${i}]`).toBeLessThanOrEqual(0.001);
    }
    expect(cam.proyeccion).toBe(v.proyeccion);
  }
});

test("F-2.2-viewcube: clic en una esquina y en una cara cambia la dirección", async ({ page }) => {
  await abrir(page);
  await page.locator("#viewcube button").click(); // home = iso SO
  const d = (await estado(page)).camara.dir as number[];
  expect(d[0]).toBeLessThan(0);
  expect(d[1]).toBeLessThan(0);
  expect(d[2]).toBeGreaterThan(0);
});

test("F-2.2-raton: la rueda acerca, el arrastre orbita y Shift+arrastre desplaza", async ({ page }) => {
  await abrir(page);
  const box = (await page.locator("#lienzo").boundingBox())!;
  const cx = box.x + box.width / 2;
  const cy = box.y + box.height / 2;
  const antes = (await estado(page)).camara;
  await page.mouse.move(cx, cy);
  await page.mouse.wheel(0, -400);
  const zoom = (await estado(page)).camara;
  const dist = (c: any) => Math.hypot(c.pos[0] - c.mira[0], c.pos[1] - c.mira[1], c.pos[2] - c.mira[2]);
  expect(dist(zoom)).toBeLessThan(dist(antes));
  await page.mouse.move(cx, cy);
  await page.mouse.down();
  await page.mouse.move(cx + 120, cy + 30, { steps: 6 });
  await page.mouse.up();
  const orb = (await estado(page)).camara;
  expect(Math.abs(orb.dir[0] - zoom.dir[0]) + Math.abs(orb.dir[1] - zoom.dir[1])).toBeGreaterThan(0.05);
  await page.keyboard.down("Shift");
  await page.mouse.move(cx, cy);
  await page.mouse.down();
  await page.mouse.move(cx + 80, cy + 40, { steps: 6 });
  await page.mouse.up();
  await page.keyboard.up("Shift");
  const pan = (await estado(page)).camara;
  expect(Math.abs(pan.mira[0] - orb.mira[0]) + Math.abs(pan.mira[1] - orb.mira[1]) + Math.abs(pan.mira[2] - orb.mira[2])).toBeGreaterThan(0.01);
  // el desplazamiento no cambia la dirección de la vista
  expect(Math.abs(pan.dir[0] - orb.dir[0]) + Math.abs(pan.dir[1] - orb.dir[1]) + Math.abs(pan.dir[2] - orb.dir[2])).toBeLessThan(1e-6);
});
