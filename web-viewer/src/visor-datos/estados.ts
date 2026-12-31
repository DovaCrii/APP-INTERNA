// Estados de la página (ficha T8). Los errores usan role="alert" y las cargas role="status".
import { el, reemplazar } from "../ui/dom";
import type { Falla } from "./fuente";

export type Estado = Falla | "abriendo" | "sin-webgl" | "gpu" | "sistema";

export interface Salidas {
  volver: () => void;
  reintentar: () => void;
  ingresar: () => void;
  /** Copia las mediciones; verdadero si se pudo. */
  copiarMedidas: () => Promise<boolean>;
}

type Accion = "volver" | "reintentar" | "ingresar";

const TEXTOS: Record<Exclude<Estado, "abriendo">, { texto: string; botones: Array<[string, Accion]> }> = {
  lectura: { texto: "No se pudo leer el archivo correctamente. No se muestran datos.", botones: [["Reintentar", "reintentar"], ["Volver", "volver"]] },
  verificacion: { texto: "Este archivo no pasó la verificación. Avise a quien lo publicó.", botones: [["Volver", "volver"]] },
  "no-disponible": { texto: "Este archivo no está disponible.", botones: [["Volver a Archivos 3D", "volver"]] },
  sesion: { texto: "Su sesión venció.", botones: [["Ingresar", "ingresar"]] },
  conexion: { texto: "Se perdió la conexión.", botones: [["Reintentar", "reintentar"]] },
  "sin-webgl": { texto: "Este navegador no puede mostrar 3D.", botones: [["Volver", "volver"]] },
  sistema: { texto: "No se pueden ver juntos: en conjunto abarcan demasiado. Revise el sistema declarado.", botones: [["Volver", "volver"]] },
  gpu: { texto: "No se pudo recuperar la vista 3D.", botones: [["Reintentar", "reintentar"], ["Volver", "volver"]] },
};

export function crearEstados(capa: HTMLElement, salidas: Salidas) {
  const boton = ([t, a]: [string, Accion]) => el("button", { type: "button", onclick: () => salidas[a]() }, t);
  let hayMedidas = false;
  // se ofrece junto a las salidas que recargan la página (y con ella se pierden las mediciones)
  function copiarMedidas(): Node[] {
    const mensaje = el("p", { role: "status" });
    const copiar = el("button", { type: "button", class: "copiar-medidas", hidden: !hayMedidas }, "Copiar medidas");
    copiar.addEventListener("click", () => void salidas.copiarMedidas().then((ok) => (mensaje.textContent = ok ? "Copiado." : "No se pudo copiar.")));
    return [copiar, mensaje];
  }
  return {
    medidas(si: boolean): void {
      hayMedidas = si;
      for (const x of capa.querySelectorAll<HTMLElement>(".copiar-medidas, .antes-copiar")) x.hidden = !si;
    },
    abriendo(nombre: string): void {
      capa.hidden = false;
      capa.dataset.estado = "abriendo";
      capa.classList.remove("aviso-parcial");
      reemplazar(capa, el("div", { role: "status" }, el("p", {}, `Abriendo ${nombre}…`), boton(["Volver", "volver"])));
    },
    /** Se perdió el contexto WebGL y aún se espera que vuelva. */
    interrumpido(): void {
      capa.hidden = false;
      capa.dataset.estado = "gpu-perdida";
      capa.classList.remove("aviso-parcial");
      reemplazar(capa, el("div", { role: "status" }, el("p", {}, "Se interrumpió la vista 3D. Recuperándola…")));
    },
    /** `parcial`: se perdió la conexión con datos ya visibles; se avisa sin taparlos. */
    error(e: Exclude<Estado, "abriendo">, parcial: boolean): void {
      capa.hidden = false;
      capa.dataset.estado = e;
      capa.classList.toggle("aviso-parcial", parcial);
      const t = TEXTOS[e];
      const botones: Array<[string, Accion]> = e === "conexion" && !parcial ? [...t.botones, ["Volver", "volver"]] : t.botones;
      const recarga = botones.some(([, a]) => a !== "volver");
      const antes = el("p", { class: "antes-copiar", hidden: !hayMedidas }, "Al continuar se borran las medidas. Cópielas antes.");
      reemplazar(capa, el("div", { role: "alert" }, el("p", {}, t.texto), ...(recarga ? [antes] : []), ...botones.map(boton), ...(recarga ? copiarMedidas() : [])));
      if (!parcial) capa.querySelector("button")?.focus();
    },
    ocultar(): void {
      capa.hidden = true;
      delete capa.dataset.estado;
      reemplazar(capa);
    },
  };
}
