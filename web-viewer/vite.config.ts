import { createReadStream, existsSync, statSync } from "node:fs";
import { join, resolve, sep } from "node:path";
import { defineConfig, type Plugin } from "vite";

// Datos locales del visor (FIXTURE) generados por `pixi run gen-visor-fx`; viven fuera de Git.
const AQUI = import.meta.dirname;
const DATOS = resolve(AQUI, "../datos_locales/visor_fx");
// Paquetes del visor de datos (E42): solo desarrollo, con respuesta 206 a los rangos.
const PAQUETES = resolve(AQUI, "../datos_locales/visor_paquetes");

function paquetesLocales(): Plugin {
  return {
    name: "paquetes-locales",
    configureServer(server) {
      server.middlewares.use("/paquetes", (req, res) => {
        const ruta = join(PAQUETES, decodeURIComponent((req.url ?? "/").split("?")[0]));
        if (!ruta.startsWith(PAQUETES + sep) || !existsSync(ruta) || statSync(ruta).isDirectory()) {
          res.statusCode = 404;
          res.end("no existe");
          return;
        }
        const total = statSync(ruta).size;
        const rango = /^bytes=(\d+)-(\d+)$/.exec(req.headers.range ?? "");
        const desde = rango ? Number(rango[1]) : 0;
        const hasta = rango ? Math.min(Number(rango[2]), total - 1) : total - 1;
        res.statusCode = rango ? 206 : 200;
        res.setHeader("Content-Type", ruta.endsWith(".json") ? "application/json" : "application/octet-stream");
        res.setHeader("Content-Length", String(hasta - desde + 1));
        if (rango) res.setHeader("Content-Range", `bytes ${desde}-${hasta}/${total}`);
        createReadStream(ruta, { start: desde, end: hasta }).pipe(res);
      });
    },
  };
}

function datosLocales(): Plugin {
  return {
    name: "datos-locales",
    configureServer(server) {
      server.middlewares.use("/datos", (req, res) => {
        const ruta = join(DATOS, decodeURIComponent((req.url ?? "/").split("?")[0]));
        if (!ruta.startsWith(DATOS) || !existsSync(ruta) || statSync(ruta).isDirectory()) {
          res.statusCode = 404;
          res.end("no existe");
          return;
        }
        res.setHeader(
          "Content-Type",
          ruta.endsWith(".glb") ? "model/gltf-binary" : ruta.endsWith(".json") ? "application/json" : "application/octet-stream",
        );
        res.setHeader("Content-Length", String(statSync(ruta).size));
        createReadStream(ruta).pipe(res);
      });
    },
  };
}

export default defineConfig({
  plugins: [datosLocales(), paquetesLocales()],
  server: { host: "127.0.0.1", port: 5173, fs: { allow: [resolve(AQUI, "..")] } },
  // rutas relativas: Django sirve el visor compilado bajo /static/visor/ (ver scripts/sync_estaticos.py)
  base: "./",
  build: { outDir: "dist", sourcemap: false, manifest: "manifiesto-vite.json", rollupOptions: { input: { index: resolve(AQUI, "index.html"), visor: resolve(AQUI, "visor.html") } } },
});
