// © 2026 Cristobal Muñoz Montiel. Todos los derechos reservados.
// Imagen fija del fondo «templo» (templo_1600.webp y templo_800.webp), a partir de templo.js y templo.bin.
// Uso, desde web-viewer: node scripts/afiche-templo.mjs [--capturas <carpeta>]
// Usa el Chrome instalado (Playwright) y codifica con canvas.toBlob; no descarga nada ni abre puertos.
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { chromium } from "@playwright/test";

const ESTATICOS = resolve(dirname(fileURLToPath(import.meta.url)), "../../server/viewer_ui/static/viewer");
const FONDO = "#141416"; // --bg de viewer.css
const SALIDAS = [
  { ancho: 1600, tope: 155_000 },
  { ancho: 800, tope: 54_000 } /* con templo.js, <= 75 kB antes de load a 390 */,
];
const i = process.argv.indexOf("--capturas");
const capturas = i > 0 ? resolve(process.argv[i + 1]) : null;

// con la GPU del equipo, para que los tiempos medidos sean representativos
const navegador = await chromium.launch({ channel: "chrome", args: ["--use-angle=d3d11", "--enable-gpu"] });
const pagina = await navegador.newPage();
pagina.on("pageerror", (e) => { throw e; });
await pagina.route("http://templo.test/**", (ruta) => {
  const nombre = new URL(ruta.request().url()).pathname.slice(1);
  if (!nombre) return ruta.fulfill({ contentType: "text/html", body: '<script src="templo.js"></script>' });
  return ruta.fulfill({
    contentType: nombre.endsWith(".js") ? "text/javascript" : "application/octet-stream",
    body: readFileSync(join(ESTATICOS, nombre)),
  });
});
await pagina.goto("http://templo.test/");

const r = await pagina.evaluate(async ({ salidas, fondo }) => {
  const datos = await (await fetch("templo.bin")).arrayBuffer();
  const lienzo = Object.assign(document.createElement("canvas"), { width: 3200, height: 2000 });
  const { crear, vistaEn, FRENTE } = window.SofosTemplo;
  const escena = crear(lienzo, datos);
  const reducir = (ancho, opaco, origen = lienzo) => {
    const c = Object.assign(document.createElement("canvas"), { width: ancho, height: (ancho * 10) / 16 });
    const x = c.getContext("2d", { willReadFrequently: true });
    if (opaco) { x.fillStyle = fondo; x.fillRect(0, 0, c.width, c.height); }
    x.imageSmoothingQuality = "high";
    x.drawImage(origen, 0, 0, c.width, c.height);
    return c;
  };
  const b64 = (c, tipo, q) => c.toDataURL(tipo, q).split(",")[1];
  const leer = (c) => c.getContext("2d").getImageData(0, 0, c.width, c.height).data;
  const png = {};
  for (const [nombre, frente, giro, laser] of [["afiche", FRENTE, 0, 0.05], ["solo_nube", 23, 0, 0.05],
    ["entrada_t1", 16.5, -3, 0.14]]) {
    escena.dibujar(frente, giro, { laser });
    png[nombre] = b64(reducir(1600, true), "image/png");
  }

  // encuadre: caja de los píxeles del templo (sin suelo ni láser) en cada giro
  const encuadres = [0, -6, -3, 3].map((giro) => {
    escena.dibujar(FRENTE, giro, { capas: ["modelo", "nube"] });
    const m = reducir(1600, false), px = leer(m);
    let x0 = m.width, x1 = 0, y0 = m.height, y1 = 0;
    for (let y = 0; y < m.height; y++)
      for (let x = 0; x < m.width; x++)
        if (px[(y * m.width + x) * 4 + 3] > 40) {
          x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y);
        }
    return { giro, x0: x0 / m.width, x1: (x1 + 1) / m.width, y0: y0 / m.height, y1: (y1 + 1) / m.height };
  });

  const vista = vistaEn(0, 1.6);
  const pantalla = (x, y, z) => {
    const c = [0, 1, 3].map((f) => vista[f] * x + vista[4 + f] * y + vista[8 + f] * z + vista[12 + f]);
    return [Math.round((c[0] / c[2] / 2 + 0.5) * 1600), Math.round((0.5 - c[1] / c[2] / 2) * 1000)];
  };
  const luminancia = (px, [x, y]) => {
    const i = (y * 1600 + x) * 4;
    return 0.2126 * px[i] + 0.7152 * px[i + 1] + 0.0722 * px[i + 2];
  };
  const mediana = (v) => v.sort((a, b) => a - b)[v.length >> 1];

  // arquitrabe: cara este frente a cara sur (parte sólida)
  escena.dibujar(FRENTE, 0);
  let px = leer(reducir(1600, true));
  const sur = [], este = [];
  for (let z = 10.25; z < 11.2; z += 0.05) {
    for (let x = FRENTE + 1.5; x < 19.5; x += 0.1) sur.push(luminancia(px, pantalla(x, -10.75, z)));
    for (let y = -9; y < 9; y += 0.1) este.push(luminancia(px, pantalla(20.75, y, z)));
  }

  // nube: píxeles encendidos dentro de las columnas del lado sur entre x = -8 y el frente
  escena.dibujar(FRENTE, 0, { capas: ["nube"] });
  px = leer(reducir(1600, true));
  let encendidos = 0, total = 0;
  const lado = [36 / Math.hypot(36, 41), 41 / Math.hypot(36, 41)];
  for (let cx = -8; cx < FRENTE - 1; cx += 4)
    for (let u = -0.55; u <= 0.55; u += 0.05)
      for (let z = 1.7; z < 9.1; z += 0.05) {
        total++;
        if (luminancia(px, pantalla(cx + lado[0] * u, -10 + lado[1] * u, z)) > 40) encendidos++;
      }

  escena.dibujar(FRENTE, 0);
  const webp = salidas.map(({ ancho, tope }) => {
    const c = reducir(ancho, false);
    // el alfa va en pasos de 32: sin eso el canal (nube y suelo) pesa más que el color
    const x = c.getContext("2d"), imagen = x.getImageData(0, 0, c.width, c.height);
    for (let k = 3; k < imagen.data.length; k += 4) imagen.data[k] = Math.round(imagen.data[k] / 32) * 32;
    x.putImageData(imagen, 0, 0);
    for (let q = 0.92; q >= 0.699; q -= 0.02) {
      const s = b64(c, "image/webp", q);
      if ((s.length * 3) / 4 - 2 <= tope) return { ancho, q: +q.toFixed(2), s };
    }
    throw new Error(`no cabe en ${tope} bytes: ${ancho}`);
  });

  // vivo, al tamaño que tiene a 1440 x 900: muestreo, cuadro y captura
  const chico = Object.assign(document.createElement("canvas"), { width: 1181, height: 738 });
  const viva = crear(chico, datos);
  const tiempos = [];
  const un = new Uint8Array(4);
  for (let k = 0; k < 90; k++) {
    const t = performance.now();
    viva.dibujar(FRENTE, (k % 30) / 10 - 1.5);
    viva.gl.readPixels(0, 0, 1, 1, viva.gl.RGBA, viva.gl.UNSIGNED_BYTE, un);
    if (k >= 30) tiempos.push(performance.now() - t);
  }
  viva.dibujar(FRENTE, 0);
  const captura = Object.assign(document.createElement("canvas"), { width: 1181, height: 738 });
  const x = captura.getContext("2d");
  x.fillStyle = fondo;
  x.fillRect(0, 0, 1181, 738);
  x.drawImage(chico, 0, 0);
  png["1181x738"] = b64(captura, "image/png");
  const info = viva.gl.getExtension("WEBGL_debug_renderer_info");

  return {
    webp, png, encuadres, error: escena.gl.getError(),
    arquitrabe: { sur: mediana(sur), este: mediana(este) },
    nube: encendidos / total,
    muestreoMs: viva.muestreoMs,
    cuadroMs: mediana(tiempos),
    equipo: info ? viva.gl.getParameter(info.UNMASKED_RENDERER_WEBGL) : "sin dato",
  };
}, { salidas: SALIDAS, fondo: FONDO });
await navegador.close();

for (const { ancho, q, s } of r.webp) {
  const datos = Buffer.from(s, "base64");
  writeFileSync(join(ESTATICOS, `templo_${ancho}.webp`), datos);
  console.log(`templo_${ancho}.webp ${datos.length} bytes (calidad ${q})`);
}
if (capturas) {
  mkdirSync(capturas, { recursive: true });
  for (const [nombre, s] of Object.entries(r.png)) {
    writeFileSync(join(capturas, `templo_${nombre}.png`), Buffer.from(s, "base64"));
  }
}
const pct = (v) => (100 * v).toFixed(1);
for (const { giro, x0, x1, y0, y1 } of r.encuadres) {
  console.log(`giro ${giro}: ancho ${pct(x1 - x0)} % (${pct(x0)}-${pct(x1)}), alto ${pct(y1 - y0)} % (${pct(y0)}-${pct(y1)})`);
}
const { sur, este } = r.arquitrabe;
console.log(`arquitrabe: este ${este.toFixed(1)}, sur ${sur.toFixed(1)}, razón ${(este / sur).toFixed(2)}`);
console.log(`nube en columnas: ${pct(r.nube)} % de píxeles encendidos`);
console.log(`muestreo ${r.muestreoMs.toFixed(0)} ms, cuadro ${r.cuadroMs.toFixed(1)} ms; ${r.equipo}`);
console.log(`gl.getError: ${r.error}`);
