import "./scene/escena"; // fija Z-up antes de crear cualquier objeto three.js
import { App } from "./app/app";
import "./ui/fuentes";
import { iniciarDensidad } from "./ui/densidad";
import { iniciarTema } from "./ui/tema";
import { iniciarPreferencias } from "./ui/preferencias";

iniciarTema(document.getElementById("tema") as HTMLButtonElement);
iniciarDensidad(document.getElementById("densidad") as HTMLButtonElement);
iniciarPreferencias(document.getElementById("cabecera")!, document.getElementById("densidad") as HTMLButtonElement, document.getElementById("tema") as HTMLButtonElement);

const q = new URLSearchParams(location.search);
const app = new App({
  linea: q.get("linea") ?? "FX-L1",
  version: Number(q.get("v") ?? 1),
  vista: q.get("vista"),
  pieza: q.get("pieza"),
  georef: q.get("georef") === "validada" ? "validada" : "fx",
});
if (import.meta.env.MODE === "test") app.instalarGanchos();
app.iniciar().catch((e) => {
  console.error("No se pudo iniciar el visor:", e);
  document.getElementById("carga-texto")!.textContent = `Error: ${e instanceof Error ? e.message : String(e)}`;
});
