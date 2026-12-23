// Visor v3 T-t0: qué ofrece de verdad la tipografía autoalojada. Mide (no supone): faces cargadas, cifras tabulares, rasgos OpenType y peso 500.
// Los rasgos se leen del propio archivo .woff (tabla GSUB) y se contrastan con el efecto en el navegador (captura de pixeles con/sin el rasgo).
import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { inflateSync } from "node:zlib";
import { test, type Page } from "@playwright/test";
import { abrir, expect } from "./util";

const RAIZ = resolve(import.meta.dirname, "..");
const archivoWoff = (familia: string, peso: number) => resolve(RAIZ, `node_modules/@fontsource/${familia}/files/${familia}-latin-${peso}-normal.woff`);

/** Etiquetas de rasgos GSUB de un .woff (WOFF 1: cada tabla va comprimida con zlib si compLength < origLength). */
export function rasgosGsub(ruta: string): string[] {
  const b = readFileSync(ruta);
  if (b.toString("latin1", 0, 4) !== "wOFF") throw new Error("no es WOFF 1");
  const n = b.readUInt16BE(12);
  for (let i = 0; i < n; i++) {
    const o = 44 + i * 20;
    if (b.toString("latin1", o, o + 4) !== "GSUB") continue;
    const off = b.readUInt32BE(o + 4);
    const comp = b.readUInt32BE(o + 8);
    const orig = b.readUInt32BE(o + 12);
    const t = comp < orig ? inflateSync(b.subarray(off, off + comp)) : b.subarray(off, off + orig);
    const lista = t.readUInt16BE(6);
    const cuenta = t.readUInt16BE(lista);
    return Array.from({ length: cuenta }, (_, k) => t.toString("latin1", lista + 2 + k * 6, lista + 6 + k * 6));
  }
  return [];
}

async function cargarFaces(page: Page): Promise<void> {
  await page.evaluate(async () => {
    await Promise.all(["400 16px 'IBM Plex Sans'", "600 16px 'IBM Plex Sans'"].map((f) => document.fonts.load(f)));
    await document.fonts.ready;
  });
}

/** Ancho en px de un texto con una fuente y una font-feature-settings dadas (medido en el DOM). */
const ancho = (page: Page, texto: string, fuente: string, rasgos = "normal"): Promise<number> =>
  page.evaluate(
    ([t, f, r]) => {
      const s = document.createElement("span");
      s.setAttribute("style", `position:absolute;left:0;top:0;white-space:nowrap;font:${f};font-synthesis:none;font-feature-settings:${r};font-variant-numeric:normal`);
      s.textContent = t;
      document.body.append(s);
      const w = s.getBoundingClientRect().width;
      s.remove();
      return w;
    },
    [texto, fuente, rasgos],
  );

/** Captura de pixeles de un texto con/sin un rasgo: si difieren, el rasgo tiene efecto visible en esa cara. */
async function efectoVisible(page: Page, texto: string, fuente: string, rasgo: string): Promise<boolean> {
  const captura = async (rasgos: string) => {
    await page.evaluate(
      ([t, f, r]) => {
        document.getElementById("t-prueba")?.remove();
        const s = document.createElement("div");
        s.id = "t-prueba";
        s.setAttribute("style", `position:fixed;left:20px;top:20px;padding:4px;background:#fff;color:#000;white-space:nowrap;z-index:99;font:${f};font-synthesis:none;font-feature-settings:${r};font-variant-numeric:normal`);
        s.textContent = t;
        document.body.append(s);
      },
      [texto, fuente, rasgos],
    );
    return (await page.locator("#t-prueba").screenshot()).toString("base64");
  };
  const sin = await captura('"kern" 1');
  const con = await captura(`"${rasgo}" 1`);
  await page.evaluate(() => document.getElementById("t-prueba")?.remove());
  return sin !== con;
}

const SANS = "'IBM Plex Sans'";

test("T-t0: IBM Plex Sans 400 y 600 están disponibles y 500 cae a 400", async ({ page }) => {
  await abrir(page);
  await cargarFaces(page);
  const faces = await page.evaluate(() => [...document.fonts].filter((f) => f.status === "loaded").map((f) => `${f.family.replace(/"/g, "")} ${f.weight}`).sort());
  expect(faces).toEqual(expect.arrayContaining(["IBM Plex Sans 400", "IBM Plex Sans 600"]));
  const texto = "Distancia 3D Elevación";
  const [w400, w500, w600] = await Promise.all([400, 500, 600].map((p) => ancho(page, texto, `${p} 24px ${SANS}`)));
  expect(w500, "500 debe resolverse a la cara 400").toBe(w400);
  expect(w600).toBeGreaterThan(w400); // la cara 600 es distinta de la 400 (control: el detector sí distingue caras)
  test.info().annotations.push({ type: "caras", description: faces.join(", ") });
});

test("T-t0: las cifras de Plex Sans tienen ancho uniforme; «iiiiii» y «MMMMMM» difieren (control negativo)", async ({ page }) => {
  await abrir(page);
  await cargarFaces(page);
  for (const peso of [400, 600]) {
    const f = `${peso} 24px ${SANS}`;
    const [uno, cero] = await Promise.all([ancho(page, "111111", f), ancho(page, "000000", f)]);
    expect(Math.abs(uno - cero), `cifras de Plex Sans ${peso}`).toBeLessThan(0.01);
    const [i, m] = await Promise.all([ancho(page, "iiiiii", f), ancho(page, "MMMMMM", f)]);
    expect(Math.abs(i - m), `el detector distingue anchos en ${peso}`).toBeGreaterThan(0.5);
  }
});

test("T-t0: rasgos OpenType de IBM Plex Sans (solo se informan)", async ({ page }) => {
  await abrir(page);
  await cargarFaces(page);
  const rasgos = ["tnum", "zero", "ss02", "cv05", "c2sc"] as const;
  const muestra = { tnum: "1234567890", zero: "0O 0Q", ss02: "Il1 0O", cv05: "l1Ilil", c2sc: "ABCDEFG" } as const;
  const informe: string[] = [];
  for (const peso of [400, 600]) {
    const tags = rasgosGsub(archivoWoff("ibm-plex-sans", peso));
    expect(tags.length, `tabla GSUB leída (${peso})`).toBeGreaterThan(0);
    for (const r of rasgos) {
      const efecto = tags.includes(r) ? await efectoVisible(page, muestra[r], `${peso} 28px ${SANS}`, r) : false;
      informe.push(`Plex Sans ${peso} ${r}: archivo=${tags.includes(r) ? "sí" : "no"} efecto=${efecto ? "sí" : "no"}`);
    }
  }
  test.info().annotations.push({ type: "rasgos medidos", description: informe.join(" | ") });
  for (const l of informe) console.log(`T-t0 ${l}`);
});

test("T-t0 control negativo: el lector de rasgos rechaza un archivo que no es WOFF y un rasgo inexistente no tiene efecto", async ({ page }) => {
  expect(() => rasgosGsub(resolve(RAIZ, "package.json"))).toThrow();
  await abrir(page);
  await cargarFaces(page);
  expect(await efectoVisible(page, "1234567890", `400 28px ${SANS}`, "xxxx")).toBe(false);
});
