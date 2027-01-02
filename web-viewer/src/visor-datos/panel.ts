// Contenido de las secciones del panel. Todo texto entra por `textContent` (ui/dom): los datos del paquete no son marcado.
import type { Caja } from "../corte/caja";
import { CLAVES_CAJA, validarCaja } from "../corte/caja";
import { el, reemplazar, tablaClaveValor } from "../ui/dom";
import { formatoEsCL, parsearEsCL } from "../ui/formato";
import { copiarAlPortapapeles } from "../ui/portapapeles";
import { RELIEVES, TAMANOS_PUNTO, type Relieve, type TamanoPunto } from "./config";
import { buscar, type Conjunto, type Elemento, type IndiceElementos } from "./elementos";
import type { Fondo } from "./fondo";
import { icono } from "./iconos";
import type { Manifiesto } from "./manifiesto";
import type { ModoColor } from "./rampa";

export interface VistaNube {
  modo: ModoColor;
  modos: ModoColor[];
  tamano: TamanoPunto;
  alturas: [number, number];
  relieve: Relieve;
  relieveDisponible: boolean;
  /** Rejilla visual de la escena (ADR 0052); ausente sin SOFOS Viewer. */
  rejilla?: Fondo;
  realzar: (r: Relieve) => void;
  colorear: (m: ModoColor) => void;
  dimensionar: (t: TamanoPunto) => void;
}

const NOMBRE_MODO: Record<ModoColor, string> = { color: "RGB", intensidad: "Intensidad", altura: "Altura" };
export const NOMBRE_RELIEVE: Record<Relieve, string> = { no: "No", suave: "Suave", fuerte: "Fuerte" };
const NOMBRE_TAMANO: Record<TamanoPunto, string> = { fino: "Fino", normal: "Normal", grueso: "Grueso" };

/** Color (con la leyenda de altura) y tamaño de punto de una nube. `grupo` distingue los radios de cada una. */
export function controlesNube(v: Pick<VistaNube, "modo" | "modos" | "tamano" | "alturas" | "colorear" | "dimensionar">, grupo = "modo"): Node[] {
  const leyenda = el(
    "div",
    { class: "leyenda-altura" },
    el("span", { class: "barra-rampa", "aria-hidden": "true" }),
    el("p", {}, `Altura local: de ${formatoEsCL(v.alturas[0])} m a ${formatoEsCL(v.alturas[1])} m`),
  );
  leyenda.hidden = v.modo !== "altura";
  const radios = v.modos.map((m) => {
    const r = el("input", { type: "radio", name: grupo, value: m, checked: m === v.modo });
    r.addEventListener("change", () => {
      v.colorear(m);
      leyenda.hidden = m !== "altura";
    });
    return el("label", { class: "opcion" }, r, el("span", {}, NOMBRE_MODO[m]));
  });
  const tamanos = (Object.keys(TAMANOS_PUNTO) as TamanoPunto[]).map((t) => {
    const b = el("button", { type: "button", "aria-pressed": String(t === v.tamano) }, NOMBRE_TAMANO[t]);
    b.addEventListener("click", () => {
      v.dimensionar(t);
      tamanos.forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
    });
    return b;
  });
  return [
    el("h2", {}, "Color de los puntos"),
    el("fieldset", { class: "segmentos" }, el("legend", { class: "oculto" }, "Color de los puntos"), ...radios),
    leyenda,
    el("h2", {}, "Tamaño de punto"),
    el("div", { class: "fila segmentos", role: "group", "aria-label": "Tamaño de punto" }, ...tamanos),
  ];
}

/** Relieve y rejilla visual: son de la vista entera. */
export function controlesVista(v: Pick<VistaNube, "relieve" | "relieveDisponible" | "realzar" | "rejilla">): Array<Node | null> {
  const relieves = (Object.keys(RELIEVES) as Relieve[]).map((r) => {
    const b = el("button", { type: "button", "aria-pressed": String(r === v.relieve) }, NOMBRE_RELIEVE[r]);
    b.disabled = !v.relieveDisponible;
    b.addEventListener("click", () => {
      v.realzar(r);
      relieves.forEach((x) => x.setAttribute("aria-pressed", String(x === b)));
    });
    return b;
  });
  const notaRelieve = v.relieveDisponible ? "Realce visual. No agrega detalle al levantamiento." : "Este equipo no permite mostrar el relieve.";
  return [
    el("h2", {}, "Relieve"),
    el("div", { class: "fila segmentos", role: "group", "aria-label": "Relieve" }, ...relieves),
    el("p", { class: "nota" }, notaRelieve),
    v.rejilla ? interruptorRejilla(v.rejilla) : null,
  ];
}

export function interruptorRejilla(f: Fondo): HTMLElement {
  const b = el("button", { type: "button", role: "switch", class: "interruptor", "aria-checked": String(f.rejilla), "aria-label": "Rejilla visual" });
  b.addEventListener("click", () => {
    f.mostrarRejilla(!f.rejilla);
    b.setAttribute("aria-checked", String(f.rejilla));
  });
  return el("div", { class: "fila-int" }, el("span", {}, "Rejilla visual"), b);
}

/** Devuelve la función que anota cuántos puntos hay a la vista. */
export function pintarVista(sec: HTMLElement, v: VistaNube): (visibles: number, total: number | undefined) => void {
  const aLaVista = el("p", { class: "puntos-vista" });
  reemplazar(sec, ...controlesNube(v), ...controlesVista(v), aLaVista);
  return (visibles, total) => (aLaVista.textContent = `Puntos a la vista: ${formatoEsCL(visibles, 0)} de ${formatoEsCL(total, 0)}`);
}

/** Valores de la caja. Devuelve lo que la guía ofrece fuera del diálogo. */
export function pintarCorte(sec: HTMLElement, inicial: Caja, aplicar: (c: Caja) => string | null, apagar: () => void, cerrar: () => void) {
  const EJES = ["X", "Y", "Z"] as const;
  const campos = new Map<keyof Caja, HTMLInputElement>();
  const filas = EJES.map((eje, i) => {
    const errorId = `error-corte-${eje}`;
    const [min, max] = [CLAVES_CAJA[i * 2], CLAVES_CAJA[i * 2 + 1]].map((k, j) => {
      const c = el("input", { type: "text", inputmode: "decimal", size: "9", "aria-label": `${eje} ${j ? "máximo" : "mínimo"}`, value: formatoEsCL(inicial[k]) });
      campos.set(k, c);
      return c;
    });
    const texto = el("span", {});
    const error = el("p", { role: "alert", class: "aviso error-eje", id: errorId }, icono("aviso"), texto);
    error.hidden = true;
    const marcar = (motivo: string | null) => {
      error.hidden = !motivo;
      texto.textContent = motivo ? `Error · ${motivo}. Se conserva el corte anterior.` : "";
      for (const c of [min, max]) {
        if (motivo) {
          c.setAttribute("aria-invalid", "true");
          c.setAttribute("aria-describedby", errorId);
        } else {
          c.removeAttribute("aria-invalid");
          c.removeAttribute("aria-describedby");
        }
      }
    };
    return { eje, i, marcar, nodos: [el("b", { "data-eje": eje }, eje), min, max, error] };
  });
  const estado = el("p", { role: "status" }, "Corte apagado");
  const leer = () => Object.fromEntries([...campos].map(([k, c]) => [k, parsearEsCL(c.value) ?? NaN])) as unknown as Caja;
  /** El motivo de un solo eje, con la regla compartida: los otros dos se completan con un rango válido. */
  const motivoDe = (c: Caja, i: number, eje: string): string | null => {
    const claves = [CLAVES_CAJA[i * 2], CLAVES_CAJA[i * 2 + 1]];
    if (!claves.every((k) => Number.isFinite(c[k]))) return `${eje}: falta un número válido`;
    const solo = Object.fromEntries(CLAVES_CAJA.map((k, n) => [k, claves.includes(k) ? c[k] : n % 2])) as unknown as Caja;
    return validarCaja(solo, EJES);
  };
  const enviar = () => {
    const c = leer();
    filas.forEach((f) => f.marcar(motivoDe(c, f.i, f.eje)));
    // con un eje inválido no se aplica nada: queda el corte vigente
    if (!aplicar(c)) estado.textContent = "Corte activo";
  };
  const apagarCorte = () => {
    apagar();
    estado.textContent = "Corte apagado";
  };
  const restablecer = () => {
    for (const [k, c] of campos) c.value = formatoEsCL(inicial[k]);
    filas.forEach((f) => f.marcar(null));
    apagarCorte();
  };
  reemplazar(
    sec,
    el("h2", {}, "Límites de la caja (m, locales)"),
    el("div", { class: "caja-corte" }, el("span", {}), el("span", { class: "rotulo-campo" }, "Mínimo"), el("span", { class: "rotulo-campo" }, "Máximo"), ...filas.flatMap((f) => f.nodos)),
    estado,
    el("div", { class: "fila pop-acc" }, el("button", { type: "button", onclick: cerrar }, "Cerrar"), el("button", { type: "button", class: "principal", onclick: enviar }, "Aplicar")),
  );
  sec.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && e.target instanceof HTMLInputElement) enviar();
  });
  return {
    restablecer,
    apagar: apagarCorte,
    /** El corte vigente cambió desde fuera (guía o Resultados). */
    anotar: (activo: boolean) => (estado.textContent = activo ? "Corte activo" : "Corte apagado"),
  };
}

const PRECISION_NUBE = (m: Manifiesto) => `guardado con error máximo de ${formatoEsCL(m.nube!.resolucion.error_guardado_max_mm, 4)} mm`;

export function toleranciaMm(m: Manifiesto): number | null {
  const v = m.parametros.find((p) => p.nombre === "tolerancia_lineal" && p.unidad === "m")?.valor;
  return typeof v === "number" ? v * 1000 : null;
}

/** Devuelve la función que anota el último punto elegido. */
export function pintarInformacion(sec: HTMLElement, m: Manifiesto, version?: string, sistema?: string): (punto: string) => void {
  const punto = el("span", {}, "sin dato");
  const georef: Array<[string, string]> = sistema ? [["Sistema declarado", sistema], ["Georreferencia", "EPSG y datum pendientes"]] : [["Georreferencia", "pendiente de declarar"]];
  const marco = tablaClaveValor([...georef, ["Marco", "sin dato"], ["EPSG", "sin dato"], ["Datum vertical", "sin dato"], ["Unidad", "m"]], {}, true);
  const ultimo = el("p", {}, "Último punto elegido (m locales): ", punto);
  const filas: Array<[string, string]> = [["Tipo", `${m.tipo === "NUBE" ? "Nube" : "Modelo"} ${m.origen.formato}`], ["Versión", version ?? "sin dato"], ["Original", m.origen.nombre], ["SHA-256", m.origen.sha256]];
  const extra: Node[] = [];
  if (m.nube) {
    filas.push(["Puntos", formatoEsCL(m.nube.puntos_publicados_adim, 0)], ["Precisión", PRECISION_NUBE(m)]);
  } else if (m.ifc) {
    const de = (c: string) => m.ifc!.omitidos.filter((o) => o.codigo === c);
    const fallas = de("GEOMETRIA_FALLIDA");
    const sinCaras = de("SIN_TRIANGULOS");
    const n = (lista: unknown[]) => formatoEsCL(lista.length, 0);
    filas.push(["Elementos", formatoEsCL(m.ifc.elementos_publicados_adim, 0)], ["Con falla", n(fallas)], ["Sin caras (ejes, anotaciones)", n(sinCaras)], ["Huecos", n(de("HUECO"))], ["Espacios", n(de("ESPACIO"))]);
    const tol = toleranciaMm(m);
    if (tol !== null) extra.push(el("h2", {}, "Precisión de curvas"), el("p", {}, `Desviación pedida: hasta ${formatoEsCL(tol, tol % 1 ? 2 : 0)} mm.`));
    const listado = (titulo: string, id: string, omitidos: typeof fallas) =>
      omitidos.length
        ? [el("h2", { id, tabindex: "-1" }, titulo), el("ul", {}, ...omitidos.map((o) => el("li", { class: "mono" }, `${o.detalle ?? "sin dato"} · ${o.global_id}`)))]
        : [];
    extra.push(...listado("Elementos no mostrados", "no-mostrados", fallas), ...listado("Elementos sin caras", "sin-caras", sinCaras));
  }
  reemplazar(
    sec,
    marco,
    ultimo,
    tablaClaveValor(filas, {}, true),
    m.origen.trae_crs ? el("p", { class: "aviso" }, `El archivo trae un sistema de coordenadas. ${sistema ? "No se comparó con el sistema declarado." : "No se usa hasta que una persona lo declare."}`) : null,
    ...extra,
    el("h2", {}, "Qué no demuestra"),
    el("ul", {}, ...m.que_no_demuestra.map((t) => el("li", {}, t))),
  );
  return (t) => (punto.textContent = t);
}

/** Teclas y gestos (maqueta v5). */
export function pintarAyuda(sec: HTMLElement): void {
  const tecla = (k: string, t: string) => [el("dt", {}, el("kbd", {}, k)), el("dd", {}, t)];
  reemplazar(
    sec,
    el("dl", {}, ...tecla("M", "Medir"), ...tecla("C", "Cortar"), ...tecla("Z", "Encuadrar"), ...tecla("Esc", "Cancela el punto, luego la herramienta y al final la selección")),
    el("p", {}, "Ratón: arrastre para girar, rueda para acercar, Mayús + arrastre para desplazar."),
    el("p", {}, "Con la escena enfocada: flechas para girar, + y − para acercar."),
  );
}

/** Buscador en la sección; la ficha del elegido va en `destino`, que la página ubica. */
/** «Crear nota» en la ficha (ADR 0057): solo si la página las ofrece; `motivo` lo deshabilita y lo explica. */
export interface NotaDeElemento {
  disponible(): boolean;
  motivo(e: Elemento): string | null;
  crear(e: Elemento): void;
}

export function crearElementos(sec: HTMLElement, destino: HTMLElement, elementos: IndiceElementos, elegir: (numero: number) => void, enfocar: () => void, nota?: NotaDeElemento) {
  const campo = el("input", { type: "search", id: "buscar-elemento", placeholder: "Nombre, clase o GlobalId" });
  const rotuloCampo = el("label", { for: "buscar-elemento", class: "rotulo-campo" }, "Buscar elemento");
  const resultados = el("ul", { class: "resultados", "aria-label": "Resultados" });
  const cuenta = el("p", { role: "status", class: "oculto" });
  const ficha = destino;
  reemplazar(ficha, el("p", {}, "Elija un elemento en la escena o búsquelo."));
  const rotulo = (e: Elemento) => `${e.nombre ?? "sin dato"} · ${e.clase_ifc}${e.archivo ? ` · ${e.archivo}` : ""}`;
  campo.addEventListener("input", () => {
    const r = buscar(elementos.lista, campo.value);
    cuenta.textContent = campo.value.trim() ? (r.length === 1 ? "1 resultado" : `${r.length} resultados`) : "";
    reemplazar(resultados, ...r.map((e) => el("li", {}, el("button", { type: "button", onclick: () => elegir(e.numero) }, rotulo(e)))));
  });
  campo.addEventListener("keydown", (ev) => {
    if (ev.key === "Enter") resultados.querySelector("button")?.click();
  });
  reemplazar(sec, rotuloCampo, campo, cuenta, resultados);
  let turno = 0;
  const botonNota = (e: Elemento): Node[] => {
    if (!nota?.disponible()) return [];
    const motivo = nota.motivo(e);
    const b = el("button", { type: "button", class: "crear-nota", onclick: () => nota.crear(e) }, "Crear nota");
    b.disabled = motivo !== null;
    return motivo ? [b, el("p", { class: "nota" }, motivo)] : [b];
  };
  const mostrar = async (numero: number | null): Promise<void> => {
    const t = ++turno;
    const e = numero === null ? undefined : elementos.porNumero(numero);
    if (!e) {
      reemplazar(ficha, el("p", {}, numero === null ? "Elija un elemento en la escena o búsquelo." : "Ese elemento no figura en la tabla."));
      return;
    }
    const props = el("div", {}, el("p", { role: "status" }, "Cargando propiedades…"));
    const copiado = el("p", { role: "status" });
    const copiarGuid = () => void copiarAlPortapapeles(e.global_id).then((ok) => (copiado.textContent = ok ? "Copiado." : "No se pudo copiar."));
    reemplazar(
      ficha,
      el("h2", {}, e.nombre ?? "sin dato"),
      el("button", { type: "button", onclick: enfocar }, "Enfocar"),
      ...botonNota(e),
      el("h3", {}, "Identificación"),
      tablaClaveValor([...(e.archivo ? [["Archivo", e.archivo] as [string, string]] : []), ["Clase", e.clase_ifc]], {}, true),
      el(
        "div",
        { class: "guid" },
        el("span", {}, "GlobalId"),
        el("span", { class: "mono" }, e.global_id),
        el("button", { type: "button", onclick: copiarGuid }, icono("copiar"), "Copiar identificador"),
        copiado,
      ),
      props,
    );
    try {
      const conjuntos = await elementos.propiedades(e.numero);
      if (t === turno) reemplazar(props, ...pintarConjuntos(conjuntos));
    } catch {
      if (t === turno) reemplazar(props, el("p", { role: "alert" }, "No se pudieron cargar las propiedades."), el("button", { type: "button", onclick: () => void mostrar(numero) }, "Reintentar"));
    }
  };
  return { mostrar };
}

function pintarConjuntos(conjuntos: Conjunto[]): Node[] {
  if (!conjuntos.length) return [el("p", {}, "El archivo no trae propiedades para este elemento.")];
  const valor = (p: Conjunto["propiedades"][number]) => {
    if (p.valor === null || p.valor === "") return "sin dato";
    if (typeof p.valor === "boolean") return p.valor ? "Sí" : "No";
    if (typeof p.valor === "number") return `${String(p.valor).replace(".", ",")} ${p.unidad ?? "(unidad no declarada)"}`;
    return p.unidad ? `${p.valor} ${p.unidad}` : p.valor;
  };
  return conjuntos.flatMap((c) => [el("h3", {}, c.nombre), tablaClaveValor(c.propiedades.map((p): [string, string] => [p.nombre, valor(p)]), {}, true)]);
}
