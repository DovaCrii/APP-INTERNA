// Página del visor de datos (ficha T8): abre un paquete publicado y arma barra, escena, panel y línea de marco.
import "../scene/escena"; // fija Z-up antes de crear cualquier objeto three.js
import "../ui/fuentes";
import "./visor-datos.css";
import type { CadNav } from "../nav/cadnav";
import type { BBox, PresetVista } from "../nav/vistas";
import { Escena } from "../scene/escena";
import { el, reemplazar } from "../ui/dom";
import { conUnidad, formatoEsCL } from "../ui/formato";
import { icono, type NombreIcono } from "../ui/iconos";
import { copiarAlPortapapeles } from "../ui/portapapeles";
import { montarArmazon } from "./armazon";
import { ARRASTRE_MAX_PX } from "./config";
import { cajaInicial, CajaCorte } from "./corte";
import { crearEjes } from "./ejes";
import { Elementos } from "./elementos";
import { crearEstados, type Estado } from "./estados";
import { ErrorDatos, Fuente, resolverBase } from "./fuente";
import { Ifc } from "./ifc";
import { leerManifiesto, type Manifiesto } from "./manifiesto";
import { Mediciones } from "./medida";
import type { Modelo } from "./modelo";
import { crearNav, ndcDe, teclaDeNavegacion, tocar } from "./navegar";
import { abrirNube, centroMm, Nube } from "./nube";
import { crearElementos, crearMediciones, crearPestanas, pintarCorte, pintarInformacion, pintarVista, toleranciaMm } from "./panel";
import { instalarTactil } from "./tactil";

const porId = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const raiz = porId("visor");
montarArmazon(raiz);
const datos = raiz.dataset;
const canvas = porId<HTMLCanvasElement>("lienzo");

const mismaPagina = (url: string | undefined): string | null => {
  if (!url) return null;
  const u = new URL(url, location.href);
  return u.origin === location.origin ? u.href : null;
};

const volver = porId<HTMLAnchorElement>("volver");
const destinoVolver = mismaPagina(datos.volver);
// en pantallas angostas queda solo «‹»
reemplazar(volver, "‹", el("span", { class: "ancho" }, ` ${datos.carpeta ?? "Volver"}`));
volver.setAttribute("aria-label", datos.carpeta ? `Volver a ${datos.carpeta}` : "Volver");
volver.href = destinoVolver ?? "#";
if (!destinoVolver) volver.addEventListener("click", (e) => (e.preventDefault(), history.back()));
porId("usuario").textContent = datos.usuario ?? "";

let fallo = false;
let conError: Estado | null = null; // aviso de error a la vista
let medidas: Mediciones | null = null;
let visible = false; // ya se mostraron datos
const detalle = el("p", { role: "status", class: "detalle" });
porId("avisos").append(detalle);
const estados = crearEstados(
  porId("estado"),
  {
    volver: () => volver.click(),
    reintentar: () => location.reload(),
    ingresar: () => {
      const destino = new URL(mismaPagina(datos.ingreso) ?? "/", location.href);
      destino.searchParams.set("next", location.pathname + location.search);
      location.assign(destino);
    },
    copiarMedidas: async () => medidas !== null && copiarAlPortapapeles(medidas.texto()),
  },
);

/** Todo error bloquea la página, salvo la pérdida de conexión con datos ya visibles. */
function mostrarError(e: Exclude<Estado, "abriendo">): void {
  fallo = true;
  conError = e;
  detalle.textContent = "";
  const parcial = e === "conexion" && visible;
  if (!parcial) {
    raiz.classList.add("bloqueado");
    canvas.classList.add("sin-datos"); // no se muestran datos parciales
  }
  estados.error(e, parcial);
}

function alFallar(e: ErrorDatos): void {
  console.error("Datos del paquete:", e.message);
  // un corte de conexión no tapa un error que no se arregla reintentando
  if (e.falla === "conexion" && conError && conError !== "conexion") return;
  mostrarError(e.falla);
}

/** Volvió la conexión: se quita el aviso sin recargar; la escena y las mediciones siguen donde estaban. */
function alRecuperar(): void {
  if (conError !== "conexion") return;
  conError = null;
  fallo = false;
  raiz.classList.remove("bloqueado");
  canvas.classList.remove("sin-datos");
  if (visible) estados.ocultar();
  else estados.abriendo(datos.nombre ?? "el archivo");
}

async function iniciar(): Promise<void> {
  const base = resolverBase(datos.base, location.search, location.href, import.meta.env.DEV);
  if (!base) return mostrarError("no-disponible");
  estados.abriendo(datos.nombre ?? "el archivo");
  let esc: Escena;
  try {
    esc = new Escena(canvas);
  } catch {
    return mostrarError("sin-webgl");
  }
  const fuente = new Fuente(base, alFallar, alRecuperar);
  let m: Manifiesto;
  try {
    m = leerManifiesto(await fuente.json("paquete.json"));
  } catch (e) {
    if (!(e instanceof ErrorDatos)) alFallar(new ErrorDatos("lectura", String(e)));
    return;
  }
  fuente.declarar(m.archivos);
  const nombre = datos.nombre ?? m.origen.nombre;
  document.title = `${nombre} · Levantamiento Digital`;
  porId("nombre").textContent = nombre;
  porId("tipo").textContent = `${m.tipo === "NUBE" ? "Nube" : "Modelo"} ${m.origen.formato}`;
  porId("fixture").hidden = !m.es_fixture;
  if (fallo) return;
  estados.abriendo(nombre);
  try {
    if (m.tipo === "NUBE") await armar(esc, fuente, m, await abrirNube(esc, fuente, m), null);
    else {
      const elementos = await Elementos.abrir(fuente, m.ifc!.bloque_adim);
      await armar(esc, fuente, m, new Ifc(esc, fuente, m), elementos);
    }
  } catch (e) {
    if (!(e instanceof ErrorDatos)) alFallar(new ErrorDatos("lectura", String(e)));
  }
}

async function armar(esc: Escena, fuente: Fuente, m: Manifiesto, mod: Modelo, elementos: Elementos | null): Promise<void> {
  const c = centroMm(m);
  const caja: BBox = {
    min: m.caja_local_m.min.map((v, i) => v * 1000 - c[i]) as BBox["min"],
    max: m.caja_local_m.max.map((v, i) => v * 1000 - c[i]) as BBox["max"],
  };
  // encuadre automático: mientras la persona no mueva la cámara, se rehace al cambiar el tamaño de la escena
  let auto: { caja: BBox; pos: CadNav["pos"]; target: CadNav["target"] } | null = null;
  const sigueIgual = () => auto !== null && nav.pos.distanceTo(auto.pos) < 1e-3 && nav.target.distanceTo(auto.target) < 1e-3;
  const recordar = (b: BBox) => (auto = { caja: b, pos: nav.pos.clone(), target: nav.target.clone() });
  const vista = {
    encuadrar: (b: BBox) => {
      nav.encuadrar(b);
      recordar(b);
    },
    preset: (p: PresetVista) => {
      const seguia = sigueIgual();
      nav.preset(p);
      if (seguia) recordar(auto!.caja);
    },
  };

  const nombres = [elementos ? "Elemento" : "Vista", "Medir", "Corte", "Información"];
  const panel = crearPestanas(porId("pestanas"), porId("secciones"), nombres);
  const lateral = porId("panel");
  const abrirPestana = (i: number) => {
    raiz.classList.remove("sin-panel");
    botones.panel.setAttribute("aria-pressed", "true");
    panel.ir(i);
  };

  let midiendo = false;
  const mediciones: Mediciones = new Mediciones(esc, porId("rotulos"), () => pintarMedir());
  medidas = mediciones;
  const avisosMedida = (): string[] => {
    if (mod instanceof Nube) return mod.cargando ? ["Puede haber más puntos por cargar."] : [];
    const tol = toleranciaMm(m);
    return tol === null ? [] : [`En superficies curvas la medición puede diferir hasta ${formatoEsCL(tol, tol % 1 ? 2 : 0)} mm (triangulación).`];
  };
  let tablaMedir: ReturnType<typeof crearMediciones> | null = null;
  function pintarMedir(): void {
    tablaMedir ??= crearMediciones(panel.secciones[1], mediciones, () => {
      void copiarAlPortapapeles(mediciones.texto()).then((ok) => tablaMedir!.mensaje(ok ? "Copiado." : "No se pudo copiar."));
    });
    tablaMedir.pintar(avisosMedida());
    estados.medidas(mediciones.lista.length > 0);
  }
  const medir = (si: boolean) => {
    midiendo = si;
    botones.medir.setAttribute("aria-pressed", String(si));
    canvas.classList.toggle("midiendo", si);
    if (si) abrirPestana(1);
    else mediciones.cancelar();
  };

  const corte = new CajaCorte(esc, mod, m);
  const marcarCorte = () => {
    botones.cortar.toggleAttribute("data-activo", corte.activa);
    if (corte.activa) botones.cortar.setAttribute("aria-label", "Cortar, corte activo");
    else botones.cortar.removeAttribute("aria-label");
  };
  pintarCorte(
    panel.secciones[2],
    cajaInicial(m),
    (x) => {
      const motivo = corte.aplicar(x);
      marcarCorte();
      return motivo;
    },
    () => {
      corte.apagar();
      marcarCorte();
    },
);
  const ultimoPunto = pintarInformacion(panel.secciones[3], m, datos.version);

  const marco = porId("coordenadas");
  const elegirEn = (x: number, y: number) => {
    const t = tocar(esc, mod, x, y);
    if (t) {
      const texto = `X ${conUnidad(t.local[0], "m")} · Y ${conUnidad(t.local[1], "m")} · Z ${conUnidad(t.local[2], "m")}`;
      marco.textContent = `${texto} (locales)`;
      ultimoPunto(texto);
    }
    if (midiendo) {
      if (t) mediciones.agregar(t);
    } else if (elementos) seleccionar(t?.elemento ?? null);
  };

  // táctil antes que la navegación de ratón: detiene sus eventos para que CadNav no los vea
  let nav!: CadNav;
  instalarTactil(canvas, {
    orbitar: (dx, dy) => nav.orbitar(dx, dy),
    panear: (dx, dy) => nav.panear(dx, dy),
    zoom: (f, x, y) => nav.zoom(f, ndcDe(canvas, x, y)),
    tocar: elegirEn,
  });
  nav = crearNav(esc, mod, caja);
  let abajo: [number, number] | null = null;
  canvas.addEventListener("pointerdown", (e) => (abajo = e.button === 0 ? [e.clientX, e.clientY] : null));
  canvas.addEventListener("pointerup", (e) => {
    if (abajo && Math.hypot(e.clientX - abajo[0], e.clientY - abajo[1]) < ARRASTRE_MAX_PX) elegirEn(e.clientX, e.clientY);
    abajo = null;
  });
  let elegido: number | null = null;
  const enfocar = () => {
    const b = elegido === null || !(mod instanceof Ifc) ? null : mod.cajaDe(elegido);
    if (b) vista.encuadrar(b);
  };
  const vistaElementos = elementos && crearElementos(panel.secciones[0], elementos, (n) => seleccionar(n), enfocar);
  function seleccionar(n: number | null): void {
    elegido = n;
    botones.enfocar.disabled = n === null;
    if (mod instanceof Ifc) mod.destacar(n);
    void vistaElementos?.mostrar(n);
    if (n !== null) abrirPestana(0);
  }

  const boton = (id: string, texto: string, ic: NombreIcono, accion: () => void, clase = "") =>
    el("button", { type: "button", id: `btn-${id}`, class: clase, onclick: accion }, icono(ic), el("span", {}, texto));
  const botones = {
    encuadrar: boton("encuadrar", "Encuadrar", "zoom-ext", () => vista.encuadrar(caja)),
    vistas: boton("vistas", "Vistas", "vistas", () => abrirVistas(!grupoVistas.classList.contains("abierto")), "angosto"),
    planta: boton("planta", "Planta", "planta", () => elegirVista(() => vista.preset("1"))),
    frontal: boton("frontal", "Frontal", "frontal", () => elegirVista(() => vista.preset("2"))),
    lateral: boton("lateral", "Lateral", "lateral", () => elegirVista(() => vista.preset("3"))),
    iso: boton("iso", "Isométrica", "iso", () => elegirVista(() => vista.preset("0"))),
    paralela: boton("proyeccion", "Paralela", "paralela", () => elegirVista(() => nav.alternarProyeccion())),
    medir: boton("medir", "Medir", "medir", () => medir(!midiendo)),
    cortar: boton("cortar", "Cortar", "caja-seccion", () => abrirPestana(2)),
    enfocar: boton("enfocar", "Enfocar", "enfocar", enfocar, "ancho"),
    panel: boton("panel", "Panel", "dock-der", () => {
      const cerrado = raiz.classList.toggle("sin-panel");
      botones.panel.setAttribute("aria-pressed", String(!cerrado));
    }),
  };
  // las cinco vistas van en la barra; en pantallas angostas son un grupo que se abre sobre ella
  const { encuadrar, vistas, planta, frontal, lateral: deLado, iso, paralela, ...resto } = botones;
  const grupoVistas = el("div", { id: "vistas", role: "group", "aria-label": "Vistas" }, planta, frontal, deLado, iso, paralela);
  vistas.setAttribute("aria-controls", "vistas");
  function abrirVistas(si: boolean): void {
    grupoVistas.classList.toggle("abierto", si);
    vistas.setAttribute("aria-expanded", String(si));
  }
  function elegirVista(accion: () => void): void {
    accion();
    if (!grupoVistas.classList.contains("abierto")) return;
    abrirVistas(false);
    vistas.focus();
  }
  abrirVistas(false);
  document.addEventListener("pointerdown", (e) => {
    if (!grupoVistas.contains(e.target as Node) && !vistas.contains(e.target as Node)) abrirVistas(false);
  }, true); // fmt: skip
  document.addEventListener("keydown", (e) => {
    if (e.key !== "Escape" || !grupoVistas.classList.contains("abierto")) return;
    e.stopPropagation();
    abrirVistas(false);
    vistas.focus();
  }, true); // fmt: skip

  botones.enfocar.hidden = !elementos;
  botones.enfocar.disabled = true;
  botones.medir.setAttribute("aria-pressed", "false");
  botones.panel.setAttribute("aria-pressed", "true");
  botones.paralela.setAttribute("aria-pressed", "false");
  const fallas = m.ifc?.omitidos.filter((o) => o.codigo === "GEOMETRIA_FALLIDA").length ?? 0;
  if (fallas) {
    const texto = fallas === 1 ? "1 elemento no se pudo mostrar" : `${fallas} elementos no se pudieron mostrar`;
    porId("avisos").append(el("button", { type: "button", class: "aviso", onclick: () => (abrirPestana(3), porId("no-mostrados").focus()) }, texto));
  }
  reemplazar(porId("herramientas"), encuadrar, vistas, grupoVistas, ...Object.values(resto));

  canvas.addEventListener("keydown", (e) => {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    const k = e.key.toLowerCase();
    if (teclaDeNavegacion(nav, vista, caja, e)) e.preventDefault();
    else if (k === "m") medir(!midiendo);
    else if (k === "f") enfocar();
    else if (e.key === "Escape") {
      if (!mediciones.cancelar()) seleccionar(null);
    }
  });

  if (mod instanceof Nube) {
    const nube = mod;
    pintarVista(panel.secciones[0], {
      modo: nube.modoColor,
      modos: [...(["color", "intensidad"] as const).filter((x) => m.nube!.atributos.includes(x)), "altura"],
      tamano: nube.tamanoPunto,
      alturas: [m.caja_local_m.min[2], m.caja_local_m.max[2]],
      colorear: (x) => nube.colorear(x),
      dimensionar: (t) => nube.dimensionar(t),
    });
  }
  porId("georef-movil").addEventListener("click", () => abrirPestana(3));

  const ejes = crearEjes(porId("ejes"));
  esc.alRender = () => {
    mediciones.ubicar();
    ejes(esc.camara);
    botones.paralela.setAttribute("aria-pressed", String(nav.esOrtografica));
  };
  esc.alRedimensionar = () => (sigueIgual() ? vista.encuadrar(auto!.caja) : nav.aplicar());
  mod.alCambiar = () => {
    const cargando = mod.cargando;
    // con algo ya dibujado se puede navegar; «Cargando detalle…» aparece solo desde ahí
    if ((mod.hayDatos || !cargando) && !fallo) {
      estados.ocultar();
      visible = true;
    }
    detalle.textContent = cargando && visible && !fallo ? "Cargando detalle…" : "";
    raiz.dataset.cargando = String(cargando);
    if (!cargando) pintarMedir();
  };
  pintarMedir();
  lateral.hidden = false;
  // en pantallas angostas el panel parte cerrado, y recién entonces se encuadra
  if (matchMedia("(max-width: 40rem)").matches) {
    raiz.classList.add("sin-panel");
    botones.panel.setAttribute("aria-pressed", "false");
  }
  esc.redimensionar();
  nav.preset("0");
  vista.encuadrar(caja);
  // solo en pruebas: acceso de lectura para medir puntos conocidos y contar cuadros
  if (import.meta.env.MODE === "test") Object.assign(window, { __visorDatos: { esc, mod, nav, m, mediciones, fuente } });
}

void iniciar();
