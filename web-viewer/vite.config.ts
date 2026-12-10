import { createReadStream, existsSync, statSync } from "node:fs";
import { join, resolve } from "node:path";
import { defineConfig, type Plugin } from "vite";

// Datos locales del visor (FIXTURE) generados por `pixi run gen-visor-fx`; viven fuera de Git.
const AQUI = import.meta.dirname;
const DATOS = resolve(AQUI, "../datos_locales/visor_fx");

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
  plugins: [datosLocales()],
  server: { host: "127.0.0.1", port: 5173, fs: { allow: [resolve(AQUI, "..")] } },
  build: { outDir: "dist", sourcemap: false },
});
