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
  lectura: { texto: "No se pudo leer el archivo correctamente. No se muestran datos.", botones: [["Reintentar", "reintentar"], ["Volver", "volver"]] },
  verificacion: { texto: "Este archivo no pasó la verificación. Avise a quien lo publicó.", botones: [["Volver", "volver"]] },
  "no-disponible": { texto: "Este archivo no está disponible.", botones: [["Volver a Archivos 3D", "volver"]] },
  sesion: { texto: "Su sesión venció.", botones: [["Ingresar", "ingresar"]] },
  conexion: { texto: "Se perdió la conexión.", botones: [["Reintentar", "reintentar"]] },
  "sin-webgl": { texto: "Este navegador no puede mostrar 3D.", botones: [["Volver", "volver"]] },
};

export function crearEstados(capa: HTMLElement, salidas: Salidas) {
  const boton = ([t, a]: [string, keyof Salidas]) => el("button", { type: "button", onclick: () => salidas[a]() }, t);
  return {
    abriendo(nombre: string): void {
      capa.hidden = false;
      capa.dataset.estado = "abriendo";
      reemplazar(capa, el("div", { role: "status" }, el("p", {}, `Abriendo ${nombre}…`), boton(["Volver", "volver"])));
    },
    /** `parcial`: se perdió la conexión con datos ya visibles; se avisa sin taparlos. */
    error(e: Exclude<Estado, "abriendo">, parcial: boolean): void {
      capa.hidden = false;
      capa.dataset.estado = e;
      capa.classList.toggle("aviso-parcial", parcial);
      const t = TEXTOS[e];
      const botones: Array<[string, keyof Salidas]> = e === "conexion" && !parcial ? [...t.botones, ["Volver", "volver"]] : t.botones;
      reemplazar(capa, el("div", { role: "alert" }, el("p", {}, t.texto), ...botones.map(boton)));
      if (!parcial) capa.querySelector("button")?.focus();
    },
    ocultar(): void {
      capa.hidden = true;
      delete capa.dataset.estado;
      reemplazar(capa);
    },
  };
}
