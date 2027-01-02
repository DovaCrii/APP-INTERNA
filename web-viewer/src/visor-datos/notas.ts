// Panel «Notas» (ADR 0057): lista, detalle y formulario. Todo texto entra por `textContent` (ui/dom): una nota es
// un dato, no marcado. Los permisos vienen resueltos por nota desde el servidor.
import { medir } from "../medir/medicion";
import { el, reemplazar } from "../ui/dom";
import { formatoEsCL } from "../ui/formato";
import type { Elemento } from "./elementos";
import { icono } from "./iconos";
import type { MedicionVista } from "./medida";
import type { Toque } from "./modelo";
import { actuar, crear, listar, nuevoId, type AccionNota, type EstadoNota, type ListaNotas, type NotaFila } from "./notas-api";
import { aLocalM, aMundoMm, camara, ubicar, type Ancla, type Aviso, type Terna, type Ubicacion } from "./notas-geo";
import type { Pin } from "./pines";

/** Largo máximo del texto: el del contrato `viewer-note-1`. */
const TEXTO_MAX = 500;

const ESTADO: Record<EstadoNota, string> = { BORRADOR: "Borrador", ABIERTA: "Abierta", RESUELTA: "Resuelta", DESCARTADA: "Descartada" };
const EVENTO: Record<string, string> = { ENVIADA: "Enviada", RESUELTA: "Resuelta", DESCARTADA: "Descartada", REABIERTA: "Reabierta", COMPARTIDA: "Compartida", NO_COMPARTIDA: "Dejó de compartirse" };
const AVISO: Record<Aviso, string> = { CARGA_INCOMPLETA: "carga incompleta al medir", DETALLE_REDUCIDO: "detalle reducido al medir", SUPERFICIE_TRIANGULADA: "superficie triangulada" };
const SIN_ID = "Este elemento no tiene un identificador único. Use un punto.";

export interface EntornoNotas {
  sec: HTMLElement;
  url: string;
  origenLocalM: Terna;
  /** El punto del paquete (mm) que está en el origen de la escena. */
  centroMm: Terna;
  elementos: readonly Elemento[] | null;
  camaraActual(): { posicion: Terna; mira: Terna; paralela: boolean };
  aplicarCamara(posicion: Terna, mira: Terna, paralela: boolean): void;
  enfocarElemento(numero: number): void;
  resaltar(numero: number | null): void;
  pines(lista: Pin[], seleccionado: string | null): void;
  contar(abiertas: number): void;
  abrirPanel(): void;
  plegarPanel(): void;
  /** Cambió si se está eligiendo un punto, o lo que la página puede ofrecer. */
  cambio(): void;
}

interface Borrador {
  /** Id que genera el navegador: repetir el envío no duplica. */
  id: string;
  ancla: unknown;
  descripcion: string[];
  vista: NotaFila["vista"];
  texto: string;
  /** Edición de un borrador guardado. */
  existente: { rev: number } | null;
}

export type Notas = ReturnType<typeof crearNotas>;

export function crearNotas(e: EntornoNotas) {
  let lista: ListaNotas | null = null;
  let estado: "cargando" | "error" | "listo" = "cargando";
  let filtro: "abiertas" | "todas" = "abiertas";
  let elegida: string | null = null;
  let borrador: Borrador | null = null;
  let marcando = false;
  /** Confirmación o texto pedido por una acción del detalle. */
  let pide: AccionNota | null = null;
  let mensaje = "";
  /** Comentario o motivo a medio escribir de la acción pedida; `sobrante`, el que ya no se puede enviar. */
  let escrito = "";
  let sobrante = "";
  const ocupadas = new Set<string>();

  const alerta = el("p", { role: "alert", class: "aviso", tabindex: "-1" });
  const errar = (t: string) => {
    mensaje = t;
    alerta.textContent = t;
    alerta.hidden = !t;
    if (t) alerta.focus();
  };
  const boton = (texto: string, al: () => void, atributos: Record<string, string | boolean> = {}) => el("button", { type: "button", onclick: al, ...atributos }, texto);
  const sucio = () => borrador !== null && borrador.texto.trim() !== "";
  window.addEventListener("beforeunload", (ev) => {
    if (sucio()) ev.preventDefault();
  });

  const abierta = () => ({ version: lista!.version, origen_local_m: e.origenLocalM });
  const dondeEsta = (n: NotaFila): Ubicacion => ubicar(n, abierta(), e.elementos);
  const nombreAncla = (a: Ancla): string => {
    if (a.tipo === "PUNTO") return "Punto";
    if (a.tipo === "MEDIDA") return "Medida";
    const x = a.elementos![0];
    return `${x.nombre ?? x.clase_ifc} · Elemento`;
  };
  const textoUbicacion = (n: NotaFila, u: Ubicacion): string =>
    u.tipo === "encontrado" ? "Encontrado en esta versión" : u.tipo === "anterior" ? `Posición de la versión ${n.version}` : u.tipo === "sin_ubicar" ? "Sin ubicar" : "";
  const simbolo = (u: Ubicacion) => (u.tipo === "sin_ubicar" ? "?" : u.tipo === "anterior" ? "◌" : "●");
  const valorMedida = (n: NotaFila): string | null => {
    const p = n.ancla.puntos_local_m;
    if (!p) return null;
    const anterior = n.version === lista!.version ? "" : ` (medido en la versión ${n.version})`;
    return `${formatoEsCL(medir(p[0], p[1]).L3d_m)} m${anterior}`;
  };

  const visibles = () => (lista?.notas ?? []).filter((n) => filtro === "todas" || n.estado === "ABIERTA");

  function pintarPines(): void {
    const pines: Pin[] = [];
    // la elegida se dibuja aunque el filtro no la muestre
    const aDibujar = new Set(visibles());
    const sel = lista?.notas.find((n) => n.id === elegida);
    if (sel) aDibujar.add(sel);
    for (const n of aDibujar) {
      const u = dondeEsta(n);
      if ((u.tipo !== "actual" && u.tipo !== "anterior") || !u.puntos.length) continue;
      const detalle = textoUbicacion(n, u);
      pines.push({
        id: n.id,
        puntos: u.puntos.map((p) => aMundoMm(p, e.centroMm)),
        anterior: u.tipo === "anterior",
        nombre: [n.codigo, ESTADO[n.estado], nombreAncla(n.ancla), detalle].filter(Boolean).join(", "),
      });
    }
    e.pines(pines, elegida);
  }

  /** Lleva a la cámara guardada y resalta el ancla; si no se puede sin engañar, no se mueve nada. */
  function ver(n: NotaFila): void {
    const u = dondeEsta(n);
    const c = camara(n, abierta());
    if (c && u.tipo !== "sin_ubicar") e.aplicarCamara(aMundoMm(c.posicion, e.centroMm), aMundoMm(c.mira, e.centroMm), c.paralela);
    const numero = u.tipo === "actual" ? u.numero : u.tipo === "encontrado" ? u.numero : null;
    e.resaltar(numero);
    if (!c && numero !== null) e.enfocarElemento(numero);
  }

  function elegir(id: string | null): void {
    // volver a elegir la misma (su pin, por ejemplo) no descarta lo que se está escribiendo
    if (id !== elegida) {
      pide = null;
      escrito = sobrante = "";
    }
    elegida = id;
    errar("");
    const n = lista?.notas.find((x) => x.id === id);
    if (n) ver(n);
    else e.resaltar(null);
    pintar();
  }

  async function cargar(): Promise<boolean> {
    const r = await listar(e.url);
    if (r.ok) {
      lista = r.datos;
      estado = "listo";
      if (!lista.notas.some((n) => n.id === elegida)) elegida = null;
    } else if (!lista) estado = "error";
    e.contar(lista?.notas.filter((n) => n.estado === "ABIERTA").length ?? 0);
    pintar();
    e.cambio();
    return r.ok;
  }

  // --- formulario -------------------------------------------------------------------------------------------

  /** Con texto sin guardar se pide confirmar antes de reemplazar el formulario. */
  function antesDeReemplazar(seguir: () => void): void {
    if (marcando) {
      marcando = false;
      e.cambio();
    }
    if (!sucio()) return seguir();
    e.abrirPanel();
    pintar();
    vistaFormulario!.querySelector<HTMLButtonElement>("[data-k='cancelar']")!.click();
    vistaFormulario!.querySelector<HTMLButtonElement>("[data-k='salir']")!.onclick = () => {
      borrador = null;
      seguir();
    };
  }

  const formulario = (ancla: unknown, descripcion: string[]) => antesDeReemplazar(() => nuevoFormulario(ancla, descripcion));

  function nuevoFormulario(ancla: unknown, descripcion: string[]): void {
    const c = e.camaraActual();
    borrador = {
      id: nuevoId(),
      ancla,
      descripcion,
      vista: { posicion_local_m: aLocalM(c.posicion, e.centroMm), mira_local_m: aLocalM(c.mira, e.centroMm), paralela: c.paralela },
      texto: "",
      existente: null,
    };
    abrirFormulario();
  }

  function editar(n: NotaFila): void {
    // solo se llega desde el detalle, que no convive con un formulario abierto
    borrador = { id: n.id, ancla: n.ancla, descripcion: [`Ancla: ${nombreAncla(n.ancla)}`], vista: n.vista, texto: n.texto, existente: { rev: n.rev } };
    abrirFormulario();
  }

  let vistaFormulario: HTMLElement | null = null;
  function abrirFormulario(): void {
    const b = borrador!;
    errar("");
    const texto = el("textarea", { id: "nota-texto", rows: "5", maxlength: String(TEXTO_MAX), required: true });
    texto.value = b.texto;
    const cuenta = el("p", { class: "nota" }, `${b.texto.length} / ${TEXTO_MAX}`);
    texto.addEventListener("input", () => {
      b.texto = texto.value;
      cuenta.textContent = `${texto.value.length} / ${TEXTO_MAX}`;
    });
    const enviar = boton("Enviar", () => void guardar(true), { class: "principal" });
    const guardarBoton = boton("Guardar borrador", () => void guardar(false));
    const confirmar = el("div", { class: "nota-confirma", role: "group", "aria-label": "Descartar el texto" });
    confirmar.hidden = true;
    const cancelar = boton("Cancelar", () => {
      if (!sucio()) return cerrarFormulario();
      confirmar.hidden = false;
      reemplazar(
        confirmar,
        el("p", {}, "¿Salir sin guardar el texto?"),
        el("div", { class: "fila" }, boton("Salir sin guardar", cerrarFormulario, { "data-k": "salir" }), boton("Seguir escribiendo", () => ((confirmar.hidden = true), texto.focus()))),
      );
      confirmar.querySelector("button")!.focus();
    }, { "data-k": "cancelar" });
    vistaFormulario = el(
      "div",
      { class: "nota-form" },
      el("h2", {}, b.existente ? "Editar borrador" : "Nueva nota"),
      ...b.descripcion.map((d, i) => el("p", { class: i ? "aviso" : "" }, d)),
      el("label", { for: "nota-texto", class: "rotulo-campo" }, "Nota *"),
      texto,
      cuenta,
      alerta,
      el("div", { class: "fila" }, enviar, guardarBoton, cancelar),
      confirmar,
    );
    e.abrirPanel();
    pintar();
    texto.focus();
  }

  function cerrarFormulario(): void {
    borrador = null;
    vistaFormulario = null;
    errar("");
    pintar();
    (e.sec.querySelector<HTMLElement>("[data-k='nueva']") ?? e.sec.querySelector<HTMLElement>("button"))?.focus();
  }

  async function guardar(enviar: boolean): Promise<void> {
    const b = borrador!;
    if (!b.texto.trim()) return errar("Escriba la nota.");
    errar("");
    const botones = vistaFormulario!.querySelectorAll("button");
    botones.forEach((x) => (x.disabled = true));
    const r = b.existente
      ? await actuar(e.url, b.id, enviar ? "enviar" : "editar", { rev: b.existente.rev, texto: b.texto })
      : await crear(e.url, { id: b.id, texto: b.texto, ancla: b.ancla, vista: b.vista, enviar });
    botones.forEach((x) => (x.disabled = false));
    if (borrador !== b) return;
    if (r.ok) {
      borrador = null;
      vistaFormulario = null;
      elegida = r.datos.id;
      if (!enviar) filtro = "todas"; // un borrador no cuenta como abierta
      await cargar();
      e.sec.querySelector<HTMLElement>("[data-k='volver']")?.focus();
      return;
    }
    if (r.estado === 0) return errar(enviar ? "No se envió. Su texto sigue aquí." : "No se guardó. Su texto sigue aquí.");
    // al emitirse la versión siguiente, la anterior se cierra mientras se escribe
    if (r.estado === 404) {
      // con la lista al día y sin el borrador, no se afirma que se borró: también pudo retirarse su versión de origen
      const alDia = b.existente !== null && (await cargar());
      if (borrador !== b) return;
      if (alDia && !lista?.notas.some((n) => n.id === b.id))
        return errar("Este borrador ya no está disponible: puede haberse borrado en otra pestaña o equipo. No se guardó: copie su texto si lo necesita.");
      return errar("La revisión se cerró o ya no tiene acceso. No se guardó: copie su texto si lo necesita.");
    }
    if (r.estado === 401) return errar("Su sesión venció. No se guardó: copie su texto antes de ingresar de nuevo.");
    if (r.estado === 409) {
      // sin la lista al día no se afirma qué hay guardado
      if (!(await cargar())) return errar(r.mensaje);
      const actual = lista?.notas.find((n) => n.id === b.id);
      // el texto escrito se conserva; antes de pisar nada se muestra lo guardado
      if (actual?.acciones.includes("editar")) {
        b.existente = { rev: actual.rev };
        return errar(`La nota cambió en otra pestaña o equipo. Guardado ahora: «${actual.texto}». Su texto sigue aquí; si guarda o envía, reemplazará lo guardado.`);
      }
      if (actual && actual.estado !== "BORRADOR") return errar(`La nota ${actual.codigo} ya se envió y no se puede cambiar. Su texto sigue aquí: cópielo si lo necesita.`);
      if (actual) return errar("Este borrador ya no se puede editar. Su texto sigue aquí: cópielo si lo necesita.");
    }
    errar(r.mensaje);
  }

  // --- acciones del detalle ---------------------------------------------------------------------------------

  async function hacer(n: NotaFila, accion: AccionNota, texto?: string): Promise<void> {
    if (ocupadas.has(n.id)) return;
    ocupadas.add(n.id);
    errar("");
    sobrante = "";
    const botones = [...e.sec.querySelectorAll("button")].filter((x) => !x.disabled);
    botones.forEach((x) => (x.disabled = true));
    const r = await actuar(e.url, n.id, accion, { rev: n.rev, ...(texto === undefined ? {} : { texto }) });
    ocupadas.delete(n.id);
    botones.forEach((x) => (x.disabled = false));
    const mensajeDe = r.ok ? "" : r.estado === 0 ? "No se pudo completar. Revise la conexión." : r.mensaje;
    // mientras tanto se pasó a otra nota: su formulario y lo escrito en ella no se tocan
    if (elegida !== n.id) {
      await cargar();
      if (mensajeDe) errar(`${n.codigo}: ${mensajeDe}`);
      return;
    }
    if (r.ok) {
      pide = null;
      escrito = "";
      if (accion === "borrar") elegida = null;
      await cargar();
      e.sec.querySelector<HTMLElement>(`[data-k='${accion}'], [data-k='volver'], [data-k='nueva']`)?.focus();
      return;
    }
    if (r.estado === 409 || r.estado === 404) {
      await cargar();
      // si la acción ya no está permitida, su formulario se cierra y lo escrito queda a la vista
      if (pide && !lista?.notas.find((x) => x.id === n.id)?.acciones.includes(pide)) {
        pide = null;
        sobrante = escrito;
        pintar();
      }
    }
    errar(mensajeDe);
  }

  const CONFIRMA: Partial<Record<AccionNota, [string, string]>> = {
    compartir: ["", "Compartir"], // el texto nombra la versión de origen
    dejar: ["Los demás revisores dejarán de verla.", "Dejar de compartir"],
    borrar: ["El borrador no se puede recuperar.", "Borrar borrador"],
  };
  const ROTULO: Record<AccionNota, string> = { editar: "Editar", enviar: "Enviar", borrar: "Borrar", resolver: "Resolver", descartar: "Descartar", reabrir: "Reabrir", compartir: "Compartir", dejar: "Dejar de compartir" };

  function pedido(n: NotaFila, accion: AccionNota): HTMLElement {
    const cancelar = boton("Cancelar", () => {
      pide = null;
      escrito = "";
      errar("");
      pintar();
      e.sec.querySelector<HTMLElement>(`[data-k='${accion}']`)?.focus();
    });
    const confirma = CONFIRMA[accion];
    if (confirma) return el("div", { class: "nota-confirma" }, el("p", {}, accion === "compartir" ? `Los revisores de la versión ${n.version} verán esta nota y su historial, con los comentarios, sin el nombre del autor.` : confirma[0]), el("div", { class: "fila" }, boton(confirma[1], () => void hacer(n, accion)), cancelar));
    const obligatorio = accion === "descartar";
    const campo = el("textarea", { id: "nota-accion", rows: "3", maxlength: String(TEXTO_MAX) });
    campo.value = escrito;
    campo.addEventListener("input", () => (escrito = campo.value));
    return el(
      "div",
      { class: "nota-confirma" },
      el("label", { for: "nota-accion", class: "rotulo-campo" }, obligatorio ? "Motivo *" : "Comentario (opcional)"),
      campo,
      n.compartida ? el("p", { class: "nota" }, `Los revisores de la versión ${n.version} verán este texto.`) : null,
      el(
        "div",
        { class: "fila" },
        boton(ROTULO[accion], () => {
          if (obligatorio && !campo.value.trim()) return errar("Escriba el motivo.");
          void hacer(n, accion, campo.value);
        }),
        cancelar,
      ),
    );
  }

  const textoSobrante = (): Node[] => (sobrante ? [el("p", { class: "nota" }, "Texto que escribió:"), el("p", { class: "nota-texto nota-sobrante" }, sobrante)] : []);

  function detalle(n: NotaFila): Node[] {
    const u = dondeEsta(n);
    const otra = n.version !== lista!.version;
    const valor = valorMedida(n);
    return [
      el("div", { class: "fila" }, boton("‹ Notas", () => elegir(null), { "data-k": "volver" })),
      el("h2", {}, [n.codigo, ESTADO[n.estado], ...(n.compartida ? ["Compartida"] : [])].join(" · ")),
      el("p", {}, nombreAncla(n.ancla)),
      ...(otra ? [el("p", { class: "nota" }, [`De la versión ${n.version}`, textoUbicacion(n, u)].filter(Boolean).join(" · "))] : u.tipo === "sin_ubicar" ? [el("p", { class: "nota" }, "Sin ubicar")] : []),
      ...(valor ? [el("p", { class: "nota-valor" }, valor)] : []),
      ...(n.ancla.avisos ?? []).map((a) => el("p", { class: "aviso" }, `Aviso: ${AVISO[a]}`)),
      el("p", { class: "nota-texto" }, n.texto),
      el("p", { class: "nota" }, `${n.autor ?? "Compartida por quien publica"} · ${n.fecha}`),
      el("p", { class: "nota" }, "Posiciones locales del paquete, en metros."),
      ...(u.tipo === "sin_ubicar" ? [] : [el("div", { class: "fila" }, boton("Ver en la escena", () => (e.plegarPanel(), ver(n))))]),
      alerta,
      ...textoSobrante(),
      pide
        ? pedido(n, pide)
        : el(
            "div",
            { class: "fila" },
            ...n.acciones.map((a) =>
              boton(
                ROTULO[a],
                () => {
                  if (a === "editar") return editar(n);
                  if (a === "reabrir" || a === "enviar") return void hacer(n, a);
                  pide = a;
                  escrito = sobrante = "";
                  errar("");
                  pintar();
                  e.sec.querySelector<HTMLElement>(".nota-confirma textarea, .nota-confirma button")?.focus();
                },
                { "data-k": a },
              ),
            ),
          ),
      ...(n.historial.length
        ? [el("h3", {}, "Historial"), el("ul", {}, ...n.historial.map((h) => el("li", {}, `${EVENTO[h.accion] ?? h.accion} · ${h.fecha}`, h.texto ? el("p", { class: "nota-texto" }, h.texto) : null)))]
        : []),
    ];
  }

  function fila(n: NotaFila): HTMLElement {
    const u = dondeEsta(n);
    const segunda = [n.version === lista!.version ? "" : `De la versión ${n.version}`, textoUbicacion(n, u), nombreAncla(n.ancla)].filter(Boolean).join(" · ");
    return el(
      "li",
      {},
      el(
        "button",
        { type: "button", class: "nota-fila", "data-nota": n.id, onclick: () => (elegir(n.id), e.sec.querySelector<HTMLElement>("[data-k='volver']")?.focus()) },
        el("span", { class: "nota-titulo" }, el("span", { "aria-hidden": "true" }, `${simbolo(u)} `), `${n.codigo} · ${ESTADO[n.estado]}`),
        el("span", { class: "nota" }, segunda),
        !n.autor && n.compartida ? el("span", { class: "nota" }, "Compartida por quien publica") : null,
        el("span", { class: "nota-extracto" }, n.texto),
      ),
    );
  }

  function listado(): Node[] {
    const todas = lista!.notas;
    const nAbiertas = todas.filter((n) => n.estado === "ABIERTA").length;
    const opcion = (clave: typeof filtro, texto: string) =>
      boton(texto, () => ((filtro = clave), pintar(), e.sec.querySelector<HTMLElement>(`[data-k='f-${clave}']`)?.focus()), { "aria-pressed": String(filtro === clave), "data-k": `f-${clave}` });
    const filas = visibles();
    return [
      ...(lista!.crear ? [el("div", { class: "fila" }, el("button", { type: "button", class: "principal", "data-k": "nueva", onclick: marcar }, icono("nota"), "Nueva nota en un punto"))] : []),
      ...(todas.length
        ? [el("div", { class: "fila segmentos", role: "group", "aria-label": "Filtro de notas" }, opcion("abiertas", `Abiertas ${nAbiertas}`), opcion("todas", `Todas ${todas.length}`))]
        : []),
      alerta,
      ...textoSobrante(),
      !todas.length
        ? el("p", {}, lista!.crear ? "Todavía no hay notas. Marque un punto, un elemento o una medida." : "Todavía no hay notas.")
        : filas.length
          ? el("ul", { class: "notas", "aria-label": "Notas" }, ...filas.map(fila))
          : el("p", {}, "No hay notas abiertas."),
    ];
  }

  function pintar(): void {
    alerta.textContent = mensaje;
    alerta.hidden = !mensaje;
    if (borrador) {
      if (vistaFormulario && !e.sec.contains(vistaFormulario)) reemplazar(e.sec, vistaFormulario);
    } else if (!lista)
      reemplazar(
        e.sec,
        ...(estado === "error"
          ? [el("p", { role: "alert" }, "No se pudieron cargar las notas."), boton("Reintentar", () => ((estado = "cargando"), pintar(), void cargar()))]
          : [el("p", { role: "status" }, "Cargando notas…")]),
      );
    else {
      const n = lista.notas.find((x) => x.id === elegida);
      reemplazar(e.sec, ...(n ? detalle(n) : listado()));
    }
    if (lista) pintarPines();
  }

  // --- entradas ---------------------------------------------------------------------------------------------

  function marcar(): void {
    marcando = true;
    e.plegarPanel();
    e.cambio();
  }

  function dejarDeMarcar(volver = true): boolean {
    if (!marcando) return false;
    marcando = false;
    if (volver) e.abrirPanel();
    e.cambio();
    return true;
  }

  pintar();

  return {
    cargar,
    elegir,
    get marcando() {
      return marcando;
    },
    get puedeCrear() {
      return !!lista?.crear;
    },
    cancelarMarcado: dejarDeMarcar,
    recibirPunto(t: Toque): void {
      marcando = false;
      e.cambio();
      formulario({ tipo: "PUNTO", punto_local_m: t.local }, [`Ancla: Punto X ${formatoEsCL(t.local[0])} · Y ${formatoEsCL(t.local[1])} · Z ${formatoEsCL(t.local[2])} m (local)`]);
    },
    motivoElemento(x: Elemento): string | null {
      const unico = !!x.global_id && e.elementos?.filter((y) => y.global_id === x.global_id).length === 1;
      return unico ? null : SIN_ID;
    },
    nuevaElemento(x: Elemento, punto: Terna | null): void {
      formulario({ tipo: "ELEMENTO", elementos: [{ global_id: x.global_id }], ...(punto ? { punto_local_m: punto } : {}) }, [`Ancla: ${x.nombre ?? x.clase_ifc} · ${x.clase_ifc}`]);
    },
    nuevaMedida(x: MedicionVista): void {
      formulario({ tipo: "MEDIDA", puntos_local_m: x.puntos, avisos: x.avisos }, [
        `Ancla: Medida ${x.cod} · ${formatoEsCL(x.L3d_m)} m (local)`,
        ...x.avisos.map((a) => `Aviso: ${AVISO[a]}`),
      ]);
    },
  };
}
