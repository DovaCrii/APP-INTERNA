// Estados de la página (ficha T8). Los errores usan role="alert" y las cargas role="status".
import { el, reemplazar } from "../ui/dom";
import type { Falla } from "./fuente";

export type Estado = Falla | "abriendo" | "sin-webgl";

export interface Salidas {
  volver: () => void;
  reintentar: () => void;
  ingresar: () => void;
}

const TEXTOS: Record<Exclude<Estado, "abriendo">, { texto: string; botones: Array<[string, keyof Salidas]> }> = {
  lectura: { texto: "No se pudo leer la nube correctamente. No se muestran datos.", botones: [["Reintentar", "reintentar"], ["Volver", "volver"]] },
  verificacion: { texto: "Este archivo no pasó la verificación. Avise a quien lo publicó.", botones: [["Volver", "volver"]] },
  "no-disponible": { texto: "Este archivo no está disponible.", botones: [["Volver a Archivos 3D", "volver"]] },
  sesion: { texto: "Su sesión venció.", botones: [["Ingresar", "ingresar"]] },
  conexion: { texto: "Se perdió la conexión.", botones: [["Reintentar", "reintentar"]] },
  "sin-webgl": { texto: "Este navegador no puede mostrar 3D.", botones: [["Volver", "volver"]] },
};

export function crearEstados(capa: HTMLElement, salidas: Salidas, esIfc: () => boolean) {
  const boton = ([t, a]: [string, keyof Salidas]) => el("button", { type: "button", onclick: () => salidas[a]() }, t);
  return {
    mostrar(e: Estado, nombre = ""): void {
      capa.hidden = false;
      capa.dataset.estado = e;
      capa.classList.toggle("aviso-parcial", e === "conexion"); // lo ya cargado sigue visible
      if (e === "abriendo") {
        reemplazar(capa, el("div", { role: "status" }, el("p", {}, `Abriendo ${nombre}…`), boton(["Volver", "volver"])));
        return;
      }
      const t = TEXTOS[e];
      const texto = e === "lectura" && esIfc() ? t.texto.replace("la nube", "el modelo") : t.texto;
      reemplazar(capa, el("div", { role: "alert" }, el("p", {}, texto), ...t.botones.map(boton)));
    },
    ocultar(): void {
      capa.hidden = true;
      delete capa.dataset.estado;
      reemplazar(capa);
    },
  };
}
