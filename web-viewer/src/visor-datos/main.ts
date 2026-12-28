// Página del visor de datos (ficha T8): abre un paquete publicado y arma barra, escena, panel y línea de marco.
import "../scene/escena"; // fija Z-up antes de crear cualquier objeto three.js
import "../ui/fuentes";
import "./visor-datos.css";
import type { CadNav } from "../nav/cadnav";
import type { BBox } from "../nav/vistas";
import { Escena } from "../scene/escena";
import { el, reemplazar } from "../ui/dom";
import { conUnidad, formatoEsCL } from "../ui/formato";
import { icono, type NombreIcono } from "../ui/iconos";
import { copiarAlPortapapeles } from "../ui/portapapeles";
import { ARRASTRE_MAX_PX } from "./config";
import { cajaInicial, CajaCorte } from "./corte";
import { Elementos } from "./elementos";
import { crearEstados } from "./estados";
import { ErrorDatos, Fuente, resolverBase } from "./fuente";
import { Ifc } from "./ifc";
import { leerManifiesto, type Manifiesto } from "./manifiesto";
import { Mediciones } from "./medida";
import type { Modelo } from "./modelo";
import { crearNav, ndcDe, teclaDeNavegacion, tocar } from "./navegar";
import { abrirNube, centroMm, Nube } from "./nube";
import { crearElementos, crearPestanas, pintarCorte, pintarInformacion, pintarMediciones, pintarVista, toleranciaMm } from "./panel";
import { instalarTactil } from "./tactil";

const porId = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const raiz = porId("visor");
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

let modelo: Modelo | null = null;
let fallo = false;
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
  },
  () => modelo instanceof Ifc,
);

function alFallar(e: ErrorDatos): void {
  fallo = true;
  console.error("Datos del paquete:", e.message);
  estados.mostrar(e.falla);
  if (e.falla !== "conexion") canvas.classList.add("sin-datos"); // no se muestran datos parciales
}

async function iniciar(): Promise<void> {
  const base = resolverBase(datos.base, location.search, location.href, import.meta.env.DEV);
  if (!base) return estados.mostrar("no-disponible");
  estados.mostrar("abriendo", datos.nombre ?? "el archivo");
  let esc: Escena;
  try {
    esc = new Escena(canvas);
  } catch {
    return estados.mostrar("sin-webgl");
  }
  const fuente = new Fuente(base, alFallar);
  let m: Manifiesto;
  try {
    m = leerManifiesto(await fuente.json("paquete.json"));
  } catch (e) {
    if (!(e instanceof ErrorDatos)) alFallar(new ErrorDatos("lectura", String(e)));
    return;
  }
  fuente.declarar(m.archivos);
  const nombre = datos.nombre ?? m.origen.nombre;
  document.title = `${nombre} · Visor J.E.J.`;
  porId("nombre").textContent = nombre;
  porId("tipo").textContent = `${m.tipo === "NUBE" ? "Nube" : "Modelo"} ${m.origen.formato}`;
  porId("fixture").hidden = !m.es_fixture;
  if (fallo) return;
  estados.mostrar("abriendo", nombre);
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
  modelo = mod;
  const c = centroMm(m);
  const caja: BBox = {
    min: m.caja_local_m.min.map((v, i) => v * 1000 - c[i]) as BBox["min"],
    max: m.caja_local_m.max.map((v, i) => v * 1000 - c[i]) as BBox["max"],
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
  let mensajeCopia = "";
  const mediciones: Mediciones = new Mediciones(esc, porId("rotulos"), () => pintarMedir());
  const avisosMedida = (): string[] => {
    if (mod instanceof Nube) return mod.cargando ? ["Puede haber más puntos por cargar."] : [];
    const tol = toleranciaMm(m);
    return tol === null ? [] : [`En superficies curvas la medición puede diferir hasta ${formatoEsCL(tol, tol % 1 ? 2 : 0)} mm (triangulación).`];
  };
  function pintarMedir(): void {
    pintarMediciones(panel.secciones[1], mediciones, avisosMedida(), () => {
      void copiarAlPortapapeles(mediciones.texto()).then((ok) => {
        mensajeCopia = ok ? "Copiado." : "No se pudo copiar.";
        pintarMedir();
        mensajeCopia = "";
      });
    }, mensajeCopia); // fmt: skip
  }
  const medir = (si: boolean) => {
    midiendo = si;
    botones.medir.setAttribute("aria-pressed", String(si));
    canvas.classList.toggle("midiendo", si);
    if (si) abrirPestana(1);
    else mediciones.cancelar();
  };

  const corte = new CajaCorte(esc, mod, m);
  pintarCorte(panel.secciones[2], cajaInicial(m), (x) => corte.aplicar(x), () => corte.apagar());
  pintarInformacion(panel.secciones[3], m);

  const marco = porId("coordenadas");
  const elegirEn = (x: number, y: number) => {
    const t = tocar(esc, mod, x, y);
    if (t) marco.textContent = `X ${conUnidad(t.local[0], "m")} · Y ${conUnidad(t.local[1], "m")} · Z ${conUnidad(t.local[2], "m")} (locales)`;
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
    if (b) nav.encuadrar(b);
  };
  const vistaElementos = elementos && crearElementos(panel.secciones[0], elementos, (n) => seleccionar(n), enfocar);
  function seleccionar(n: number | null): void {
    elegido = n;
    if (mod instanceof Ifc) mod.destacar(n);
    void vistaElementos?.mostrar(n);
    if (n !== null) abrirPestana(0);
  }

  const boton = (id: string, texto: string, ic: NombreIcono, accion: () => void, clase = "") => {
    const b = el("button", { type: "button", id: `btn-${id}`, class: clase, onclick: accion }, icono(ic), el("span", {}, texto));
    return b;
  };
  const botones = {
    encuadrar: boton("encuadrar", "Encuadrar", "zoom-ext", () => nav.encuadrar(caja)),
    planta: boton("planta", "Planta", "planta", () => nav.preset("1"), "ancho"),
    frontal: boton("frontal", "Frontal", "frontal", () => nav.preset("2"), "ancho"),
    lateral: boton("lateral", "Lateral", "lateral", () => nav.preset("3"), "ancho"),
    iso: boton("iso", "Isométrica", "iso", () => nav.preset("0"), "ancho"),
    proyeccion: boton("proyeccion", "Perspectiva/Paralela", "perspectiva", () => nav.alternarProyeccion(), "ancho"),
    medir: boton("medir", "Medir", "medir", () => medir(!midiendo)),
    cortar: boton("cortar", "Cortar", "caja-seccion", () => abrirPestana(2)),
    enfocar: boton("enfocar", "Enfocar", "enfocar", enfocar),
    panel: boton("panel", "Panel", "dock-der", () => {
      const cerrado = raiz.classList.toggle("sin-panel");
      botones.panel.setAttribute("aria-pressed", String(!cerrado));
    }),
  };
  botones.enfocar.hidden = !elementos;
  botones.medir.setAttribute("aria-pressed", "false");
  botones.panel.setAttribute("aria-pressed", "true");
  const detalle = el("p", { role: "status", class: "detalle" });
  const fallas = m.ifc?.omitidos.filter((o) => o.codigo !== "HUECO" && o.codigo !== "ESPACIO").length ?? 0;
  const enlaceFallas = fallas
    ? el("button", { type: "button", class: "aviso", onclick: () => (abrirPestana(3), porId("no-mostrados").focus()) }, `${fallas} elementos no se pudieron mostrar`)
    : null;
  reemplazar(porId("herramientas"), ...Object.values(botones), detalle, enlaceFallas);

  canvas.addEventListener("keydown", (e) => {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    const k = e.key.toLowerCase();
    if (teclaDeNavegacion(nav, caja, e)) e.preventDefault();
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

  esc.alRender = () => mediciones.ubicar();
  mod.alCambiar = () => {
    const cargando = mod.cargando;
    if (!cargando && !fallo) estados.ocultar();
    detalle.textContent = cargando ? "Cargando detalle…" : "";
    raiz.dataset.cargando = String(cargando);
    if (mediciones.lista.length === 0 && !mediciones.pendiente && !panel.secciones[1].hasChildNodes()) pintarMedir();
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
  nav.encuadrar(caja);
  // solo en pruebas: acceso de lectura para medir puntos conocidos y contar cuadros
  if (import.meta.env.MODE === "test") Object.assign(window, { __visorDatos: { esc, mod, nav, m, mediciones } });
}

void iniciar();
