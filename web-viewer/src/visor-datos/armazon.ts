// Armazón de la página del visor de datos. Django y Vite entregan solo `<div id="visor">`: el resto nace aquí.
import { el } from "../ui/dom";
import { icono } from "./iconos";

const AYUDA_LIENZO =
  "Escena 3D. Flechas giran, Mayús con flechas desplaza, más y menos acercan, Z encuadra, M mide, C corta, Escape cancela.";

export function montarArmazon(raiz: HTMLElement): void {
  const dato = (texto: string) => el("span", { class: "ancho" }, texto);
  // cabecera: segmentos con rótulo y dato, como un cajetín
  const segmento = (id: string, rotulo: Node | string, valor: Node) =>
    el("div", { class: "seg", id: `seg-${id}` }, el("span", { class: "rot" }, rotulo), valor);
  raiz.append(
    el(
      "header",
      {},
      el("div", { class: "seg seg-marca" }, el("span", { id: "marca" }, el("span", { class: "sofos" }, "SOFOS "), el("span", {}, "Viewer"))),
      el("div", { class: "seg seg-archivo" }, el("a", { id: "volver", href: "#" }, "‹ Volver"), el("h1", { id: "nombre" }, "Archivo")),
      segmento("tipo", "TIPO", el("span", { id: "tipo", class: "dato" }, "sin dato")),
      segmento("version", "VERSIÓN", el("span", { id: "version", class: "dato" })),
      segmento("cantidad", el("span", { id: "cantidad-rotulo" }), el("span", { id: "cantidad", class: "dato" })),
      el("div", { class: "seg seg-fx" }, el("span", { id: "fixture", hidden: true }, "FIXTURE")),
      el(
        "div",
        { class: "seg seg-acc", id: "seg-enlace", hidden: true },
        el("button", { type: "button", id: "copiar-enlace", "aria-label": "Copiar enlace", title: "Copiar enlace" }, icono("enlace"), el("span", {}, "Copiar enlace")),
      ),
      el("div", { class: "seg seg-acc", id: "seg-usuario" }, el("span", { id: "usuario" })),
      el("div", { id: "tira" }),
    ),
    // el orden de foco sigue la distribución: riel, panel, escena, barra, vistas y ficha (ADR 0052)
    el("nav", { id: "riel", "aria-label": "Secciones del panel" }),
    el(
      "aside",
      { id: "panel", "aria-label": "Panel", hidden: true },
      el("div", { class: "pan-cab" }, el("h2", { id: "panel-titulo" }), el("button", { type: "button", id: "panel-cerrar", "aria-label": "Cerrar", title: "Cerrar panel" }, icono("cerrar"))),
      el("div", { id: "secciones", tabindex: 0, role: "group", "aria-label": "Contenido del panel" }),
    ),
    el("div", { id: "avisos" }),
    el(
      "main",
      {},
      el("canvas", { id: "lienzo", tabindex: 0, "aria-label": AYUDA_LIENZO }),
      el("div", { id: "rotulos" }),
      el("div", { id: "pines" }),
      el("div", { id: "ejes" }),
      el("div", { id: "estado", hidden: true }),
    ),
    el("div", { id: "guia", role: "region", "aria-label": "Guía de la herramienta", hidden: true }),
    el("nav", { id: "herramientas", "aria-label": "Herramientas" }),
    el("div", { id: "sec-2", role: "dialog", "aria-label": "Valores del corte", hidden: true }),
    el("div", { id: "ficha", role: "region", "aria-label": "Ficha del elemento", hidden: true }, el("button", { type: "button", id: "ficha-cerrar", "aria-label": "Cerrar ficha", title: "Cerrar ficha" }, icono("cerrar"))),
    el(
      "footer",
      {},
      el("span", { id: "georef", class: "aviso" }, icono("aviso"), "Georreferencia: pendiente de declarar"),
      el("button", { type: "button", id: "georef-movil", class: "aviso" }, icono("aviso"), "Georreferencia: pendiente"),
      dato("Marco: sin dato"),
      el("span", { class: "ancho", id: "epsg" }, "EPSG: sin dato"),
      el("span", { class: "ancho", id: "datum" }, "Datum vertical: sin dato"),
      el("span", { class: "ancho", id: "unidad" }, "Unidad: m"),
      el("span", { class: "ancho", id: "coordenadas" }, "X, Y, Z locales: sin punto elegido"),
    ),
  );
}
