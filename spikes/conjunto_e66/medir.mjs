// Spike T-D0: levanta vite en 127.0.0.1:5298, abre UN Chrome a la vez y mide. Uso:
//   node medir.mjs <salida> [software|gpu]
// Se detiene si hay menos de 8 GB de RAM libre. Solo cierra lo que abre.
import { execFileSync } from "node:child_process";
import { mkdirSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import { freemem } from "node:os";
import { join, resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { CONOCIDOS, VERTICES_IFC } from "./datos.mjs";

const AQUI = import.meta.dirname;
const salida = resolve(process.argv[2] ?? join(AQUI, "files"));
const modo = process.argv[3] ?? "software";
mkdirSync(salida, { recursive: true });
process.env.E66_CACHE = join(salida, "vite-cache");
const req = createRequire(resolve(AQUI, "../../web-viewer/package.json"));
const { chromium } = req("@playwright/test");
const { createServer } = await import(pathToFileURL(resolve(AQUI, "../../web-viewer/node_modules/vite/dist/node/index.js")).href);

const comunes = await import(pathToFileURL(join(AQUI, "datos-comunes.ts")).href);
if (JSON.stringify([comunes.CONOCIDOS, comunes.VERTICES_IFC]) !== JSON.stringify([CONOCIDOS, VERTICES_IFC])) throw new Error("datos-comunes.ts no coincide con datos.mjs");

const libreGb = () => freemem() / 2 ** 30;
const exigirMemoria = () => {
  if (libreGb() < 8) throw new Error(`RAM libre ${libreGb().toFixed(1)} GB: se detiene`);
};

const server = await createServer({ configFile: join(AQUI, "vite.config.mjs") });
await server.listen();
const GB = 2 ** 30;
const MB = 2 ** 20;
const args = modo === "gpu"
  ? ["--use-angle=d3d11", "--ignore-gpu-blocklist", "--enable-gpu", "--enable-precise-memory-info"]
  : ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist", "--enable-precise-memory-info"];
exigirMemoria();
const libreAntes = libreGb();
const browser = await chromium.launch({ channel: "chrome", headless: true, args });
const cdp = await browser.newBrowserCDPSession();
const informe = { modo, ramLibreAntesGb: +libreAntes.toFixed(1), consola: [] };

async function memoriaProcesos() {
  const { processInfo } = await cdp.send("SystemInfo.getProcessInfo");
  const ids = processInfo.map((p) => p.id).join(",");
  const texto = execFileSync("powershell", ["-NoProfile", "-Command", `Get-Process -Id ${ids} -ErrorAction SilentlyContinue | ForEach-Object { "$($_.Id) $($_.WorkingSet64) $($_.PrivateMemorySize64)" }`], { encoding: "utf8" });
  const tipo = new Map(processInfo.map((p) => [p.id, p.type]));
  const r = { totalPrivadoMb: 0, totalWsMb: 0 };
  for (const l of texto.trim().split(/\r?\n/)) {
    const [id, ws, privado] = l.split(" ").map(Number);
    const t = tipo.get(id) ?? "otro";
    r[`${t}PrivadoMb`] = (r[`${t}PrivadoMb`] ?? 0) + Math.round(privado / MB);
    r.totalPrivadoMb += Math.round(privado / MB);
    r.totalWsMb += Math.round(ws / MB);
  }
  return r;
}

const t0 = Date.now();
const paso = (t) => console.log(`[${((Date.now() - t0) / 1000).toFixed(0)} s] ${t}`);

async function escena(config, fn) {
  exigirMemoria();
  paso(`escena ${config.capas.map((c) => c.clase + "@" + c.d.join("_")).join(" ")}`);
  const context = await browser.newContext({ viewport: { width: 1280, height: 800 } });
  const page = await context.newPage();
  page.setDefaultTimeout(600_000);
  page.on("pageerror", (e) => informe.consola.push(String(e)));
  page.on("console", (m) => {
    if (m.text().startsWith("sin reposo")) paso(m.text());
    else if (m.type() === "error") informe.consola.push(m.text());
  });
  try {
    await page.goto("http://127.0.0.1:5298/");
    await page.waitForFunction(() => window.e66);
    await page.evaluate((c) => window.e66.cargar(c), config);
    paso(`cargada, reposo=${await page.evaluate(() => window.e66.reposo())}`);
    return await fn(page);
  } finally {
    await context.close();
  }
}

// Vista común (mm de escena, centrada en el primer paquete: su centro está en 16, 16, 4 m locales).
const local = (x, y, z) => [(x - 16) * 1000, (y - 16) * 1000, (z - 4) * 1000];
const ev = async (page, nombre, ...a) => {
  const r = await page.evaluate(([n, x]) => window.e66[n](...x), [nombre, a]);
  paso(nombre);
  return r;
};
const nube = (d) => ({ clase: "escalon", d });
const ifc = (d) => ({ clase: "ifc", d });

try {
  informe.gpu = await escena({ capas: [nube([0, 0, 0])] }, (p) => ev(p, "gpu"));

  // 1. Posición, con desplazamientos chico y cercano al límite de 8.192 m (FIXTURE), y control negativo.
  informe.posicion = {};
  const casos = {
    cercano: { capas: [nube([0, 0, 0]), nube([200, 150, 3]), ifc([10, 40, 0])] },
    lejano: { capas: [nube([0, 0, 0]), nube([8000, 8000, 10]), ifc([4000, -3000, 5])] },
    control_centrado_en_su_caja: { capas: [nube([0, 0, 0]), nube([200, 150, 3]), ifc([10, 40, 0])], centrarPropio: true },
  };
  for (const [nombre, config] of Object.entries(casos)) {
    informe.posicion[nombre] = await escena(config, async (p) => {
      // todo cargado: vista amplia que cubre las tres capas
      const medio = config.capas[1].d;
      await ev(p, "vista", "orto", [medio[0] * 500, medio[1] * 500, 0], Math.max(400_000, medio[0] * 2200));
      const r = { estado: await ev(p, "estado") };
      // cada capa de cerca para que cargue su detalle antes de medir
      const vertices = [];
      for (const c of config.capas) {
        const o = config.centrarPropio ? [0, 0, 0] : c.d;
        await ev(p, "vista", "orto", local(16 + o[0], 16 + o[1], 4 + o[2]), 60_000);
        vertices.push(await ev(p, "errorPosicion"));
      }
      r.cpu = vertices.at(-1).map((x, i) => ({ ...x, errorMaxMm: Math.max(...vertices.map((v) => v[i].errorMaxMm)), vertices: Math.max(...vertices.map((v) => v[i].vertices)) }));
      r.picking = await ev(p, "errorPicking");
      r.pixel = await ev(p, "errorPixel");
      return r;
    });
  }

  // 2. Relieve: lado a lado y una nube encima de la otra, paralela y perspectiva.
  informe.relieve = {};
  const disposiciones = { lado_a_lado: [40, 0, 0], superpuestas: [6, 3, 20] };
  for (const [nombre, d] of Object.entries(disposiciones)) {
    informe.relieve[nombre] = await escena({ capas: [nube([0, 0, 0]), nube(d)] }, async (p) => {
      const r = {};
      for (const tipo of ["orto", "persp"]) {
        await ev(p, "vista", tipo, local(16 + d[0] / 2, 16 + d[1] / 2, 4), tipo === "orto" ? 90_000 : 70_000);
        r[tipo] = await ev(p, "relieve", 1);
        await p.screenshot({ path: join(salida, `${modo}-relieve-${nombre}-${tipo}.png`) });
      }
      return r;
    });
  }

  // 3. Caché: por defecto (control) y reducida.
  informe.cache = {};
  const capasCache = [{ clase: "g1000000", d: [0, 0, 0] }, { clase: "g1000000", d: [40, 0, 0] }, ifc([10, 40, 0])];
  for (const [nombre, cache] of Object.entries({ por_defecto: undefined, reducida_8MB: { maxBytesSize: 8 * MB, minBytesSize: 6 * MB, minSize: 0 } })) {
    informe.cache[nombre] = await escena({ capas: capasCache, tope: 1_000_000, cache }, async (p) => {
      await ev(p, "vista", "orto", local(36, 26, 4), 90_000);
      return ev(p, "estado");
    });
  }
  informe.cache.solo_ifc_una_tesela_de_cupo = await escena({ capas: [ifc([0, 0, 0])], cache: { maxSize: 1, minSize: 0 } }, async (p) => {
    await ev(p, "vista", "orto", [0, 0, 0], 40_000);
    return ev(p, "estado");
  });

  // 4. Memoria: recorrido de cámara con 1, 2, 2+IFC y 4 capas; tope total y tope por nube.
  informe.memoria = {};
  const g = (d) => ({ clase: "g3000000", d });
  const escenarios = {
    una_nube: { capas: [g([0, 0, 0])], tope: 1_000_000 },
    dos_nubes: { capas: [g([0, 0, 0]), g([40, 0, 0])], tope: 1_000_000 },
    dos_nubes_tope_400k: { capas: [g([0, 0, 0]), g([40, 0, 0])], tope: 400_000 },
    dos_nubes_un_ifc: { capas: [g([0, 0, 0]), g([40, 0, 0]), ifc([10, 40, 0])], tope: 1_000_000 },
    dos_nubes_sin_reparto: { capas: [g([0, 0, 0]), g([40, 0, 0])] },
    cuatro_nubes: { capas: [g([0, 0, 0]), g([40, 0, 0]), g([0, 40, 0]), g([40, 40, 0])], tope: 1_000_000 },
  };
  if (modo === "gpu") delete escenarios.cuatro_nubes;
  for (const [nombre, config] of Object.entries(escenarios)) {
    informe.memoria[nombre] = await escena(config, async (p) => {
      const pasos = [];
      const vistas = [[36, 16, 90_000], [8, 8, 8_000], [56, 8, 8_000], [24, 24, 8_000], [48, 24, 8_000], [8, 56, 8_000], [36, 36, 90_000]];
      let pico = null;
      let picoCache = 0;
      let picoPuntos = 0;
      for (const [x, y, ancho] of vistas) {
        await ev(p, "vista", "orto", local(x, y, 4), ancho);
        const e = await ev(p, "estado");
        picoCache = Math.max(picoCache, e.cacheBytes);
        picoPuntos = Math.max(picoPuntos, e.puntos.reduce((a, b) => a + (b ?? 0), 0));
        const m = await memoriaProcesos();
        if (!pico || m.totalPrivadoMb > pico.totalPrivadoMb) pico = m;
        pasos.push({ x, y, ancho, puntos: e.puntos, rechazadas: e.rechazadas, cacheMb: Math.round(e.cacheBytes / MB), heapMb: Math.round(e.heapJsBytes / MB), privadoMb: m.totalPrivadoMb });
      }
      return { picoProcesos: pico, picoCacheMb: Math.round(picoCache / MB), picoPuntosDibujados: picoPuntos, pasos };
    });
  }
  informe.ramLibreDespuesGb = +(freemem() / GB).toFixed(1);
} finally {
  await browser.close();
  await server.close();
  writeFileSync(join(salida, `informe-${modo}.json`), JSON.stringify(informe, null, 2));
}
console.log("listo", join(salida, `informe-${modo}.json`));
