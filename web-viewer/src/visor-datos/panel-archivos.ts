// Panel «Archivos» (E66): qué se ve junto, mostrar u ocultar, agregar y quitar. Todo texto entra por `ui/dom`.
import { el, reemplazar } from "../ui/dom";
import type { DatosAgregable, DatosConjunto } from "./conjunto";

export interface FilaPanel {
  nombre: string;
  version: number;
  tipo: string;
  responder?: string;
  /** Solo en la vista conjunta. */
  alternar?: () => void;
  encuadrar?: () => void;
  quitar?: () => void;
  /** Controles propios de la capa (color y tamaño de una nube). */
  extra?: Node | null;
}

export interface FilaViva {
  /** Estado de carga; `falla` lo destaca y ofrece reintentar. */
  estado(texto: string, falla?: { reintentar?: () => void }): void;
  visible(si: boolean): void;
  /** La capa no se puede usar: quedan solo su nombre, el motivo y «Quitar». */
  anular(): void;
}

export interface PanelArchivos {
  filas: FilaViva[];
  avisos(textos: string[]): void;
  /** Antes de recargar con medidas: advierte y ofrece copiarlas. */
  confirmar(continuar: () => void, copiar: () => Promise<boolean>): void;
}

const tipoDe = (t: "NUBE" | "IFC") => (t === "NUBE" ? "Nube" : "Modelo");

export function crearArchivos(
  sec: HTMLElement,
  o: {
    filas: FilaPanel[];
    datos: DatosConjunto;
    /** Sistema declarado, solo en la vista conjunta. */
    sistema?: string;
    /** Pedidos que este dispositivo no carga: se pueden abrir solos. */
    fuera?: Array<{ nombre: string; abrir?: string }>;
    notaFuera?: string;
    /** Motivo por el que no cabe otro archivo, o null. */
    lleno?: string | null;
    /** Motivo por el que no se puede agregar `a`, o null. */
    impedimento: (a: DatosAgregable) => string | null;
    agregar: (a: DatosAgregable) => void;
    /** Controles comunes a la vista (relieve, rejilla, puntos a la vista). */
    comunes?: Node[];
  },
): PanelArchivos {
  const avisos = el("div", { class: "avisos-conjunto", role: "status" });
  const confirmacion = el("div", { class: "confirmacion" });

  const vivas: FilaViva[] = [];
  const lista = el("ul", { class: "archivos", "aria-label": "Archivos en la escena" });
  for (const f of o.filas) {
    const boton = (texto: string, accion: () => void) => el("button", { type: "button", "aria-label": `${texto} ${f.nombre}`, onclick: accion }, texto);
    const ver = f.alternar ? boton("Ocultar", f.alternar) : null;
    const encuadrar = f.encuadrar ? boton("Encuadrar", f.encuadrar) : null;
    const quitar = f.quitar ? boton("Quitar", f.quitar) : null;
    const texto = el("p", { class: "nota estado-archivo" });
    const reintento = el("div", {});
    const extra = f.extra ?? null;
    const li = el(
      "li",
      {},
      el("h3", {}, f.nombre),
      el("p", { class: "nota" }, `${f.tipo} · Versión ${f.version}`),
      texto,
      reintento,
      el("div", { class: "fila" }, ver, encuadrar, quitar, f.responder ? el("a", { href: f.responder, "aria-label": `Responder ${f.nombre}` }, "Responder") : null),
      extra,
    );
    lista.append(li);
    vivas.push({
      estado(t, falla) {
        if (texto.textContent !== t) texto.textContent = t;
        texto.classList.toggle("aviso", !!falla);
        reemplazar(reintento, falla?.reintentar ? el("button", { type: "button", onclick: falla.reintentar }, `Reintentar ${f.nombre}`) : null);
      },
      visible(si) {
        li.classList.toggle("apagado", !si);
        if (!ver) return;
        ver.textContent = si ? "Ocultar" : "Mostrar";
        ver.setAttribute("aria-label", `${ver.textContent} ${f.nombre}`);
      },
      anular() {
        li.classList.add("apagado");
        ver?.remove();
        encuadrar?.remove();
        (extra as Element | null)?.remove();
      },
    });
  }

  const agregables = o.datos.agregables.filter((a) => !o.datos.archivos.some((x) => x.id === a.id));
  // el título va siempre: si no se puede agregar, se dice por qué
  const porQue = !agregables.length ? "No hay más archivos para agregar." : (o.lleno ?? null);
  const agregar = [
    el("h2", {}, "Agregar"),
    ...(porQue ? [el("p", { class: "nota" }, porQue)] : []),
    ...(agregables.length
      ? [
          el(
            "ul",
            { class: "archivos", "aria-label": "Archivos para agregar" },
            ...agregables.map((a) => {
              const motivo = o.lleno ? null : o.impedimento(a);
              const b = el("button", { type: "button", "aria-label": `Agregar ${a.nombre}`, onclick: () => o.agregar(a) }, "Agregar");
              b.disabled = !!o.lleno || motivo !== null;
              return el("li", {}, el("h3", {}, a.nombre), el("p", { class: "nota" }, `${tipoDe(a.tipo)} · Versión ${a.version}`), b, motivo ? el("p", { class: "nota" }, motivo) : null);
            }),
          ),
        ]
      : []),
  ];
  const soloEnOtro = (titulo: string, items: Array<{ nombre: string; motivo?: string; abrir?: string }>, nota?: string) =>
    items.length
      ? [
          el("h2", {}, titulo),
          ...(nota ? [el("p", { class: "nota" }, nota)] : []),
          el(
            "ul",
            { class: "archivos", "aria-label": titulo },
            ...items.map((n) =>
              el("li", {}, el("h3", {}, n.nombre), n.motivo ? el("p", { class: "nota" }, n.motivo) : null, n.abrir ? el("a", { href: n.abrir, "aria-label": `Abrir solo ${n.nombre}` }, "Abrir solo") : null),
            ),
          ),
        ]
      : [];
  const fuera = [...soloEnOtro("No se muestran en este dispositivo", o.fuera ?? [], o.notaFuera), ...soloEnOtro("No se pueden superponer", o.datos.noCombinables)];
  const sistema = o.sistema ? el("p", { class: "nota" }, `Sistema declarado: ${o.sistema}`) : null;

  reemplazar(sec, confirmacion, ...(sistema ? [sistema] : []), avisos, lista, ...(o.comunes ?? []), ...agregar, ...fuera);

  return {
    filas: vivas,
    avisos(textos) {
      reemplazar(avisos, ...textos.map((t) => el("p", { class: "aviso" }, t)));
    },
    confirmar(continuar, copiar) {
      const mensaje = el("p", { role: "status" });
      const cancelar = () => reemplazar(confirmacion);
      reemplazar(
        confirmacion,
        el(
          "div",
          { role: "alert" },
          el("p", { class: "aviso" }, "Al continuar se borran las medidas. Cópielas antes."),
          el(
            "div",
            { class: "fila" },
            el("button", { type: "button", onclick: () => void copiar().then((ok) => (mensaje.textContent = ok ? "Copiado." : "No se pudo copiar.")) }, "Copiar medidas"),
            el("button", { type: "button", class: "principal", onclick: continuar }, "Continuar"),
            el("button", { type: "button", onclick: cancelar }, "Cancelar"),
          ),
          mensaje,
        ),
      );
      confirmacion.querySelector("button")?.focus();
    },
  };
}
