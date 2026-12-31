// Sin importar «vite»: la carpeta no tiene node_modules; las dependencias salen de web-viewer (solo lectura).
import { resolve } from "node:path";
import { archivo } from "./datos.mjs";

const AQUI = import.meta.dirname;
const MODULOS = resolve(AQUI, "../../web-viewer/node_modules");

// /p/<clase>/<dx_dy_dz>/<ruta>, con respuesta 206 a los rangos (como el servidor real).
const paquetes = {
  name: "paquetes-spike",
  configureServer(server) {
    server.middlewares.use("/p", (req, res) => {
      const [, clase, d, ...resto] = (req.url ?? "").split("?")[0].split("/");
      const datos = archivo(clase, d.split("_").map(Number), resto.join("/"));
      if (!datos) return void ((res.statusCode = 404), res.end("no existe"));
      const rango = /^bytes=(\d+)-(\d+)$/.exec(req.headers.range ?? "");
      const desde = rango ? Number(rango[1]) : 0;
      const hasta = rango ? Math.min(Number(rango[2]), datos.length - 1) : datos.length - 1;
      res.statusCode = rango ? 206 : 200;
      res.setHeader("Cache-Control", "no-store");
      res.setHeader("Content-Length", String(hasta - desde + 1));
      if (rango) res.setHeader("Content-Range", `bytes ${desde}-${hasta}/${datos.length}`);
      res.end(datos.subarray(desde, hasta + 1));
    });
  },
};

export default {
  root: AQUI,
  publicDir: false,
  cacheDir: process.env.E66_CACHE,
  plugins: [paquetes],
  resolve: { alias: [{ find: /^three$/, replacement: resolve(MODULOS, "three/build/three.module.js") }] },
  optimizeDeps: { noDiscovery: true, include: [] },
  server: { host: "127.0.0.1", port: 5298, strictPort: true, fs: { allow: [resolve(AQUI, "../..")] } },
};
