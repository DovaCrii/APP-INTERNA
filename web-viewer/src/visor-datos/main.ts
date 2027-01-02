// Página del visor de datos (ficha T8): abre un paquete publicado y arma barra, escena, panel y línea de marco.
import "../scene/escena"; // fija Z-up antes de crear cualquier objeto three.js
import "./fuentes";
import "./visor-datos.css";
import { Box3 } from "three";
import type { CadNav } from "../nav/cadnav";
import type { Caja } from "../corte/caja";
import { aristasCaja } from "../corte/caja";
import type { BBox, PresetVista } from "../nav/vistas";
import { Escena } from "../scene/escena";
import { el, reemplazar } from "../ui/dom";
import { conUnidad, formatoEsCL } from "../ui/formato";
import { copiarAlPortapapeles } from "../ui/portapapeles";
import { montarArmazon } from "./armazon";
import { Calidad } from "./calidad";
import { ARRASTRE_MAX_PX, GPU_AVISO_MS, GPU_ESPERA_MS, MAXIMO_ARCHIVOS, MAXIMO_ARCHIVOS_TELEFONO, MAXIMO_IFC, MINIATURA_ESPERA_MS } from "./config";
import { cajaInicial, CajaCorte, marcoLocal } from "./corte";
import { instalarDiagnostico } from "./diagnostico";
import { crearEjes } from "./ejes";
import { Elementos, type IndiceElementos } from "./elementos";
import { cajaComun, centroEnArchivo, Conjunto, direccionJuntos, IndiceConjunto, ladoExcesivo, leerConjunto, repartirLimite, unirCajas, type CajaM, type DatosArchivo, type DatosConjunto, type Terna, evaluarRechazo, nombreConjunto, textosSeparados, type EstadoRechazo } from "./conjunto";
import { crearArchivos, type FilaPanel, type PanelArchivos } from "./panel-archivos";
import { crearEstados, type Estado } from "./estados";
import { crearGrupo } from "./grupo";
import { icono, type NombreIcono } from "./iconos";
import { montarFondo } from "./fondo";
import { crearGuia, type PasoGuia } from "./guia";
import { ErrorDatos, Fuente, resolverBase, type Falla } from "./fuente";
import { Ifc } from "./ifc";
import { leerManifiesto, type Manifiesto } from "./manifiesto";
import { crearNotas, type Notas } from "./notas";
import { condiciones, type Terna as TernaLocal } from "./notas-geo";
import { crearPines } from "./pines";
import { montarMarcaAgua } from "./marca-agua";
import { ENTRE_ARCHIVOS, Mediciones } from "./medida";
import { capturar, crearMiniatura, guardarPrimera } from "./miniatura";
import type { Modelo } from "./modelo";
import { crearNav, mirarDeApertura, ndcDe, teclaDeNavegacion, tocar, type Zona } from "./navegar";
import { abrirNube, centroMm, Nube } from "./nube";
import { controlesNube, controlesVista, crearElementos, pintarAyuda, pintarCorte, pintarInformacion, pintarVista, toleranciaMm } from "./panel";
import { crearResultados, type FilaResultado } from "./resultados";
import { crearRiel } from "./riel";
import { instalarTactil } from "./tactil";
import { montarMenuUsuario } from "./usuario";

const porId = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const raiz = porId("visor");
montarArmazon(raiz);
const datos = raiz.dataset;
montarMarcaAgua(raiz.querySelector("main")!, datos.marcaAgua);
const canvas = porId<HTMLCanvasElement>("lienzo");
/** Lo que se puede ver junto (E66): lo entrega la página ya filtrado por permiso. */
const conj = leerConjunto(document.getElementById("visor-conjunto")?.textContent);
const juntos = !!conj && conj.archivos.length > 1;
/** Notas (ADR 0057): «Nota» en la lista de secciones, fuera de los índices de las demás. */
const SEC_NOTAS = 7;

const mismaPagina = (url: string | undefined): string | null => {
  if (!url) return null;
  const u = new URL(url, location.href);
  return u.origin === location.origin ? u.href : null;
};

const volver = porId<HTMLAnchorElement>("volver");
const destinoVolver = mismaPagina(datos.volver);
// con poco ancho queda solo «‹»
const carpeta = datos.ruta || datos.carpeta;
// SOFOS Viewer manda su propio primer tramo (ADR 0050, enmienda 2)
const inicioRuta = datos.raiz || "Levantamiento Digital";
const ruta = carpeta ? `${inicioRuta} / ${carpeta}` : inicioRuta;
reemplazar(volver, "‹", el("span", { class: "ancho ruta" }, ` ${ruta}`));
volver.setAttribute("aria-label", `Volver a ${ruta}`);
volver.href = destinoVolver ?? "#";
if (!destinoVolver) volver.addEventListener("click", (e) => (e.preventDefault(), history.back()));
// el logo solo se pide si es de este mismo origen; sin él queda el nombre
const logo = mismaPagina(datos.logo);
const simbolo = mismaPagina(datos.simbolo);
if (logo && simbolo) {
  // una sola imagen: en teléfono el navegador toma el símbolo en vez del logo horizontal
  porId("marca").before(el("picture", {}, el("source", { media: "(max-width: 40rem)", srcset: simbolo }), el("img", { id: "logo", src: logo, alt: "" })));
  porId("marca").classList.add("con-logo");
}

// nombre y versión se ven desde el comienzo, también cargando y con error
const nombrar = (nombre: string) => {
  const titulo = porId("nombre");
  titulo.textContent = titulo.title = nombre;
};
nombrar(datos.nombre ?? "Archivo");
const version = datos.version || "sin dato";
porId("version").replaceChildren(version, ...(datos.publicado ? [el("span", { class: "fecha" }, ` · ${datos.publicado}`)] : []));
porId("seg-cantidad").hidden = true; // hasta saber si son puntos o elementos

/** Tipo y FIXTURE: primero los de la página, después manda el manifiesto. */
function pintarTipo(tipo: string | undefined, fixture: boolean): void {
  porId("tipo").textContent = tipo || "sin dato";
  porId("seg-tipo").classList.toggle("nube", !!tipo?.startsWith("Nube"));
  porId("seg-tipo").classList.toggle("modelo", !!tipo?.startsWith("Modelo"));
  porId("fixture").hidden = !fixture;
}
pintarTipo(datos.tipo, datos.fixture === "true");
// con sistema declarado, la advertencia lo nombra; EPSG y datum siguen pendientes (C-15)
const sistema = datos.sistema || conj?.sistema;
if (sistema) {
  // se recorta el bloque del sistema; la advertencia, nunca
  porId("georef").classList.add("con-sistema");
  reemplazar(porId("georef"), icono("aviso"), el("span", { class: "georef-nombre", title: sistema }, `Sistema declarado: ${sistema}`), " · EPSG y datum: pendientes");
  reemplazar(porId("georef-movil"), icono("aviso"), "Sistema declarado · EPSG y datum: pendientes");
  porId("epsg").hidden = porId("datum").hidden = true;
}
porId("tira").textContent = [datos.tipo, `Versión ${version}`].filter(Boolean).join(" · ");

porId("usuario").textContent = datos.usuario ?? "";
// «Más» está desde el comienzo: cerrar sesión no depende de que el archivo cargue
const menuUsuario = montarMenuUsuario(document.querySelector<HTMLTemplateElement>("#plantilla-usuario"), porId("usuario"));
porId("herramientas").append(...menuUsuario);

let fallo = false;
let conError: Exclude<Estado, "abriendo"> | null = null; // aviso de error a la vista
let medidas: Mediciones | null = null;
let visible = false; // ya se mostraron datos
let nombreArchivo = datos.nombre ?? "el archivo";
/** Contexto WebGL: nulo si está; «perdida» mientras se espera; «sin-recuperar» pasado el plazo. */
let gpu: "perdida" | "sin-recuperar" | null = null;
let perdidasGpu = 0;
/** La escena armada ajusta sus herramientas cuando se pierde o vuelve el contexto. */
let alGpu: () => void = () => {};
const avisoGpu = el("p", { role: "status", class: "aviso-gpu" });
const detalle = el("p", { role: "status", class: "detalle" });
const avisoEnlace = el("p", { role: "status", class: "aviso-enlace" });
porId("avisos").append(avisoGpu, detalle, avisoEnlace);
if (datos.ultima === "false") porId("avisos").append(el("p", { role: "status", class: "aviso version-nueva" }, icono("aviso"), el("a", { href: location.pathname }, "Hay una versión más nueva")));

// el enlace fija la versión que se está viendo; no otorga acceso
if (datos.version || juntos) {
  porId("seg-enlace").hidden = false;
  let borrar = 0;
  porId("copiar-enlace").addEventListener("click", () => {
    const enlace = new URL(location.href);
    enlace.hash = "";
    // en la vista conjunta la dirección ya lleva cada archivo con su versión
    if (datos.version) enlace.searchParams.set("version", datos.version);
    clearTimeout(borrar);
    void copiarAlPortapapeles(enlace.href).then((ok) => {
      clearTimeout(borrar);
      avisoEnlace.textContent = ok ? "Enlace copiado." : "No se pudo copiar el enlace.";
      // el rechazo se queda a la vista: la persona tiene que saber que no tiene el enlace
      if (ok) borrar = window.setTimeout(() => (avisoEnlace.textContent = ""), 3500);
    });
  });
}
// «Responder» junto a «Copiar enlace»; en teléfono, dentro de «Más». El servidor la manda solo a quien puede.
const destinoResponder = mismaPagina(datos.responder);
if (destinoResponder) {
  const responder = el("a", { id: "responder", href: destinoResponder }, "Responder");
  const enTelefono = matchMedia("(max-width: 40rem)");
  const ubicar = () => {
    if (enTelefono.matches && menuUsuario.length) menuUsuario[1].prepend(responder);
    else {
      porId("seg-enlace").hidden = false;
      porId("seg-enlace").prepend(responder);
    }
  };
  enTelefono.addEventListener("change", ubicar);
  ubicar();
}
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
  // prioridad: error que bloquea, GPU, conexión parcial
  if (!(parcial && gpu)) estados.error(e, parcial);
}

/** Lo que va sobre la escena cuando no hay un error que bloquea: GPU, conexión parcial, apertura o nada. */
function pintarEstado(): void {
  if (raiz.classList.contains("bloqueado")) return;
  if (gpu === "perdida") estados.interrumpido();
  else if (gpu) estados.error("gpu", false);
  else if (conError) estados.error(conError, true);
  else if (!visible) estados.abriendo(nombreArchivo);
  else estados.ocultar();
}

/** Pérdida de GPU: el plazo corre solo con la pestaña visible; si vuelve, aunque sea tarde, se sigue donde estaba. */
function vigilarGpu(esc: Escena): void {
  let resta = 0;
  let desde = 0;
  let plazo = 0;
  let aviso = 0;
  const contar = () => {
    if (gpu !== "perdida" || plazo || document.visibilityState === "hidden") return;
    desde = performance.now();
    plazo = window.setTimeout(() => {
      plazo = 0;
      gpu = "sin-recuperar";
      pintarEstado();
    }, resta);
  };
  const pausar = () => {
    if (!plazo) return;
    clearTimeout(plazo);
    plazo = 0;
    resta -= performance.now() - desde;
  };
  document.addEventListener("visibilitychange", () => (document.visibilityState === "hidden" ? pausar() : contar()));
  canvas.addEventListener("webglcontextlost", () => {
    pausar();
    gpu = "perdida";
    perdidasGpu++;
    resta = GPU_ESPERA_MS;
    clearTimeout(aviso);
    avisoGpu.textContent = "";
    alGpu();
    pintarEstado();
    contar();
  });
  canvas.addEventListener("webglcontextrestored", () => {
    pausar();
    gpu = null;
    // three rehace su estado; como se dibuja a pedido, hay que pedir el cuadro
    esc.pedirRender();
    pintarEstado();
    alGpu();
    avisoGpu.textContent = "Vista 3D recuperada.";
    aviso = window.setTimeout(() => (avisoGpu.textContent = ""), GPU_AVISO_MS);
  });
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
  pintarEstado();
}

/** Con el manifiesto: tipo, cantidad y FIXTURE definitivos. */
function pintarCabecera(m: Manifiesto): void {
  const nube = m.tipo === "NUBE";
  const tipo = `${nube ? "Nube" : "Modelo"} ${m.origen.formato}`;
  pintarTipo(tipo, m.es_fixture);
  const [plural, singular] = nube ? ["puntos", "punto"] : ["elementos", "elemento"];
  const n = nube ? m.nube?.puntos_publicados_adim : m.ifc?.elementos_publicados_adim;
  const cantidad = formatoEsCL(n, 0); // ausente: «sin dato», nunca 0
  const rotulo = nube ? "PUNTOS" : "ELEMENTOS"; // los del archivo, no los que caben en memoria
  porId("cantidad-rotulo").textContent = rotulo;
  porId("cantidad").textContent = cantidad;
  porId("seg-cantidad").hidden = false;
  const conUnidades = typeof n === "number" ? `${cantidad} ${n === 1 ? singular : plural}` : `${plural[0].toUpperCase()}${plural.slice(1)}: ${cantidad}`;
  porId("tira").textContent = `${tipo} · Versión ${version} · ${conUnidades}`;
}

interface VistaConjunta {
  conjunto: Conjunto;
  indice: IndiceConjunto | null;
  /** Origen de la escena: centro de la caja del archivo de referencia (mm). */
  centro: Terna;
  /** Caja conjunta en el marco del archivo de referencia (m). */
  caja: CajaM;
  datos: DatosConjunto;
  maximo: number;
  /** En el orden de `conjunto.capas`. */
  archivos: DatosArchivo[];
  /** El que fija el origen: el primero que se abrió. */
  referencia: DatosArchivo;
  /** Los que el teléfono no carga por su tope. */
  fuera: DatosArchivo[];
  fuentes: Fuente[];
  separadas: string[];
  /** Los que la página pidió y no se pudieron abrir. */
  sinAbrir: DatosArchivo[];
  /** Fallas de lectura de una capa; antes de armar quedan anotadas en `pendientes`. */
  alFallar: (id: number, falla: Falla) => void;
  alRecuperar: (id: number) => void;
  pendientes: Map<number, Falla>;
}

/** Título, pestaña y tira del teléfono: dicen cuántos de los pedidos se ven. */
function nombrarConjunto(abiertos: number, pedidos: number): void {
  const nombre = nombreConjunto(abiertos, pedidos);
  document.title = `${nombre} · SOFOS Viewer`;
  nombreArchivo = nombre;
  nombrar(nombre);
  porId("tira").textContent = `Conjunto · ${nombre}`;
}

/** Varios archivos: el primero que abre fija el origen; una capa que falla no tapa a las otras. */
async function iniciarConjunto(d: DatosConjunto): Promise<void> {
  // aparte: la sesión puede vencer entre una espera y otra
  const vencida = () => conError === "sesion";
  const nombre = `${d.archivos.length} archivos`;
  nombrarConjunto(d.archivos.length, d.archivos.length);
  pintarTipo("Conjunto", false);
  porId("seg-version").hidden = true;
  estados.abriendo(nombre);
  let esc: Escena;
  try {
    esc = new Escena(canvas);
  } catch {
    return mostrarError("sin-webgl");
  }
  vigilarGpu(esc);
  const maximo = matchMedia("(max-width: 40rem)").matches ? MAXIMO_ARCHIVOS_TELEFONO : MAXIMO_ARCHIVOS;
  const { dentro, fuera } = repartirLimite(d.archivos, maximo);
  const vj = {
    datos: d,
    fuera,
    maximo,
    pendientes: new Map<number, Falla>(),
  } as VistaConjunta;
  vj.alFallar = (id, falla) => vj.pendientes.set(id, falla);
  vj.alRecuperar = (id) => vj.pendientes.delete(id);
  const leidos = await Promise.all(
    dentro.map(async (a) => {
      const base = resolverBase(a.base, "", location.href, false);
      if (!base) return { a, falla: "no-disponible" as Falla };
      const fuente = new Fuente(
        base,
        (e) => {
          console.error("Datos del paquete:", e.message);
          // la sesión vencida es de la página entera
          if (e.falla === "sesion") mostrarError("sesion");
          else vj.alFallar(a.id, e.falla);
        },
        () => vj.alRecuperar(a.id),
      );
      try {
        const m = leerManifiesto(await fuente.json("paquete.json"));
        fuente.declarar(m.archivos);
        const elementos = m.tipo === "IFC" ? await Elementos.abrir(fuente, m.ifc!.bloque_adim) : null;
        return { a, fuente, m, elementos };
      } catch (e) {
        if (!(e instanceof ErrorDatos)) console.error(e);
        return { a, falla: e instanceof ErrorDatos ? e.falla : ("lectura" as Falla) };
      }
    }),
  );
  if (vencida()) return;
  const buenos = leidos.flatMap((x) => (x.m ? [x] : []));
  if (!buenos.length) return mostrarError(leidos[0]?.falla ?? "no-disponible");
  vj.conjunto = new Conjunto(esc);
  vj.archivos = [];
  vj.fuentes = [];
  const indice = new IndiceConjunto();
  // la referencia es el primero que de verdad se abre: el origen, el corte y las coordenadas salen de ella
  let referencia: Manifiesto | null = null;
  for (const { a, fuente, m, elementos } of buenos) {
    const base = referencia ?? m;
    const centro = centroEnArchivo(base, m);
    const comun = { m, nombre: a.nombre, visible: true };
    try {
      if (ladoExcesivo(unirCajas([...vj.conjunto.capas.map((x) => cajaComun(base, x.m)), cajaComun(base, m)]))) return mostrarError("sistema");
      if (m.tipo === "NUBE") vj.conjunto.agregar({ ...comun, tipo: "NUBE", modelo: await abrirNube(esc, fuente!, m, centro) });
      else {
        const modelo = new Ifc(esc, fuente!, m, centro);
        indice.agregar(vj.conjunto.capas.length, a.nombre, elementos!);
        vj.conjunto.agregar({ ...comun, tipo: "IFC", modelo });
      }
      if (!referencia) {
        referencia = vj.conjunto.referencia = m;
        vj.referencia = a;
      }
      vj.archivos.push(a);
      vj.fuentes.push(fuente!);
    } catch (e) {
      console.error(e);
      leidos.push({ a, falla: "lectura" });
    }
  }
  if (vencida() || !referencia) return mostrarError(vencida() ? "sesion" : "lectura");
  const cajas = vj.conjunto.capas.map((x) => cajaComun(referencia!, x.m));
  vj.caja = unirCajas(cajas);
  vj.centro = centroEnArchivo(referencia, referencia);
  vj.separadas = textosSeparados(vj.archivos.map((a) => a.nombre), cajas);
  porId("fixture").hidden = !vj.conjunto.capas.some((x) => x.m.es_fixture);
  nombrarConjunto(vj.archivos.length, d.archivos.length);
  vj.indice = indice.lista.length ? indice : null;
  vj.sinAbrir = leidos.flatMap((x) => (x.falla ? [x.a] : []));
  try {
    await armar(esc, vj.fuentes[0], referencia, vj.conjunto, vj.indice, vj);
  } catch (e) {
    if (!(e instanceof ErrorDatos)) alFallar(new ErrorDatos("lectura", String(e)));
  }
}

async function iniciar(): Promise<void> {
  if (juntos) return iniciarConjunto(conj!);
  const base = resolverBase(datos.base, location.search, location.href, import.meta.env.DEV);
  if (!base) return mostrarError("no-disponible");
  estados.abriendo(datos.nombre ?? "el archivo");
  let esc: Escena;
  try {
    esc = new Escena(canvas);
  } catch {
    return mostrarError("sin-webgl");
  }
  vigilarGpu(esc);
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
  document.title = `${nombre} · SOFOS Viewer`;
  nombrar(nombre);
  pintarCabecera(m);
  if (fallo) return;
  nombreArchivo = nombre;
  pintarEstado();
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

async function armar(esc: Escena, fuente: Fuente, m: Manifiesto, mod: Modelo, elementos: IndiceElementos | null, vj: VistaConjunta | null = null): Promise<void> {
  // con un archivo, origen y caja son los suyos; en conjunto, los del archivo de referencia y la caja de todos
  const centroEscena = vj?.centro ?? centroMm(m);
  const cajaLocal = vj?.caja ?? m.caja_local_m;
  const conjunto = vj?.conjunto ?? null;
  /** Lo que dibuja puntos: la nube o el conjunto que tenga alguna. */
  const nubes = mod instanceof Nube ? mod : conjunto?.capas.some((x) => x.tipo === "NUBE") ? conjunto : null;
  // secciones del panel: en conjunto la primera es «Archivos» y los elementos van aparte
  const SEC_ELEMENTOS = vj ? 6 : 0; // el 2 es el diálogo del corte (`#sec-2`)
  const SEC_ARCHIVOS = vj ? 0 : 5;
  const caja: BBox = {
    min: cajaLocal.min.map((v, i) => v * 1000 - centroEscena[i]) as BBox["min"],
    max: cajaLocal.max.map((v, i) => v * 1000 - centroEscena[i]) as BBox["max"],
  };
  // encuadre automático: mientras la persona no mueva la cámara, se rehace al cambiar el tamaño de la escena
  let auto: { caja: BBox; pos: CadNav["pos"]; target: CadNav["target"] } | null = null;
  const sigueIgual = () => auto !== null && nav.pos.distanceTo(auto.pos) < 1e-3 && nav.target.distanceTo(auto.target) < 1e-3;
  const recordar = (b: BBox) => (auto = { caja: b, pos: nav.pos.clone(), target: nav.target.clone() });
  /** Cambia de vista o de proyección; si la cámara seguía encuadrada, vuelve a encuadrar. */
  const reencuadrando = (cambiar: () => void) => {
    const seguia = sigueIgual();
    cambiar();
    if (seguia) nav.encuadrar(auto!.caja);
  };
  const vista = {
    encuadrar: (b: BBox) => nav.encuadrar(b),
    preset: (p: PresetVista) => reencuadrando(() => nav.preset(p)),
  };

  const lateral = porId("panel");
  const telefono = matchMedia("(max-width: 40rem)");
  const ancho = matchMedia("(min-width: 90rem)");
  let seccion = 0;
  let abierto = true;
  // con un archivo, la página trae la dirección de sus notas; en «ver juntos» la sección explica que no hay
  const urlNotas = vj ? null : mismaPagina(datos.notas);
  let notas: Notas | null = null;
  /** Dónde se hizo clic sobre el elemento elegido: la nota de elemento lo guarda. */
  let ultimoToque: { numero: number; local: TernaLocal } | null = null;
  const panel = crearRiel(
    porId("riel"),
    porId("panel-titulo"),
    porId("secciones"),
    [
      ...(vj
        ? [{ clave: 0, nombre: "Archivos", icono: "archivos" as const }, ...(elementos ? [{ clave: SEC_ELEMENTOS, nombre: "Elementos", icono: "elementos" as const }] : [])]
        : [{ clave: 0, nombre: elementos ? "Elementos" : "Nube", icono: elementos ? ("elementos" as const) : ("nube" as const) }, ...(conj ? [{ clave: SEC_ARCHIVOS, nombre: "Archivos", icono: "archivos" as const }] : [])]),
      ...(urlNotas || vj ? [{ clave: SEC_NOTAS, nombre: "Notas", icono: "nota" as const }] : []),
      { clave: 1, nombre: "Resultados", icono: "resultados" },
      { clave: 3, nombre: "Datos", icono: "datos" },
      { clave: 4, nombre: "Ayuda", icono: "ayuda" },
    ],
    (i) => verPanel(!(abierto && seccion === i), i),
  );
  /** Abre o cierra el panel; si la cámara seguía encuadrada, vuelve a encuadrar en lo que queda libre. */
  function verPanel(si: boolean, i = seccion): void {
    const cambia = si !== abierto;
    // en teléfono el panel cambia el alto de la escena y el cambio de tamaño ya reencuadra
    const seguia = cambia && !telefono.matches && sigueIgual();
    abierto = si;
    seccion = i;
    raiz.classList.toggle("sin-panel", !si);
    botones.panel.setAttribute("aria-pressed", String(si));
    panel.mostrar(i, si);
    if (seguia) nav.encuadrar(auto!.caja);
  }
  const abrirPestana = (i: number) => verPanel(true, i);
  porId("panel-cerrar").addEventListener("click", () => {
    verPanel(false);
    canvas.focus();
  });

  let herramienta: "elegir" | "medir" | "cortar" = "elegir";
  let elegido: number | null = null;
  const mediciones: Mediciones = new Mediciones(esc, porId("rotulos"), () => pintar());
  medidas = mediciones;
  const avisosMedida = (): string[] => {
    const deNube = nubes ? [...(nubes.cargando ? ["Puede haber más puntos por cargar."] : []), ...(nubes.factorDetalle > 1 ? ["Detalle reducido: acérquese para medir."] : [])] : [];
    if (mod instanceof Nube) return deNube;
    const tols = (conjunto ? conjunto.capas.filter((x) => x.tipo === "IFC").map((x) => toleranciaMm(x.m)) : [toleranciaMm(m)]).filter((x): x is number => x !== null);
    const tol = tols.length ? Math.max(...tols) : null;
    return tol === null ? deNube : [...deNube, `En superficies curvas la medición puede diferir hasta ${formatoEsCL(tol, tol % 1 ? 2 : 0)} mm (triangulación).`];
  };

  /** Condiciones en el instante de la toma: quedan en la medida, no en lo que se mire después. */
  const condicionesAlMedir = () =>
    condiciones({
      cargando: mod.cargando || !!nubes?.cargando,
      detalleReducido: !!nubes && nubes.factorDetalle > 1,
      triangulada: mod instanceof Ifc,
    });

  // corte: la caja definida se conserva aunque se oculte desde Resultados
  const corte = new CajaCorte(esc, mod, m, centroEscena);
  let cajaCorte: Caja | null = null;
  let valoresAbiertos = false;
  const dialogoCorte = porId("sec-2");
  const marcarCorte = () => {
    botones.cortar.toggleAttribute("data-activo", corte.activa);
    if (corte.activa) botones.cortar.setAttribute("aria-label", "Cortar, corte activo");
    else botones.cortar.removeAttribute("aria-label");
  };
  const aplicarCorte = (x: Caja): string | null => {
    const motivo = corte.aplicar(x);
    if (!motivo) cajaCorte = x;
    marcarCorte();
    formCorte.anotar(corte.activa);
    pintar();
    return motivo;
  };
  const quitarCorte = () => {
    cajaCorte = null;
    corte.apagar();
    // sin corte no queda la herramienta en la mano
    if (herramienta === "cortar") {
      herramienta = "elegir";
      valoresAbiertos = false;
    }
    marcarCorte();
    formCorte.anotar(false);
    pintar();
  };
  const formCorte = pintarCorte(dialogoCorte, cajaInicial({ caja_local_m: cajaLocal }), aplicarCorte, quitarCorte, () => {
    valoresAbiertos = false;
    pintar();
    botones.cortar.focus();
  });

  /** Cambia de herramienta; pedir la activa la deja en «Elegir». */
  function usar(h: typeof herramienta): void {
    if (h === "medir" && gpu) return;
    notas?.cancelarMarcado(false);
    const nueva = h === herramienta ? "elegir" : h;
    if (nueva !== "medir") mediciones.cancelar();
    else reciente = null;
    herramienta = nueva;
    ayudaNavegar = false;
    valoresAbiertos = nueva === "cortar";
    if (nueva === "cortar" && !cajaCorte) aplicarCorte(cajaInicial({ caja_local_m: cajaLocal }));
    canvas.classList.toggle("midiendo", nueva === "medir");
    pintar();
    if (nueva === "medir") canvas.focus();
  }
  /** Esc: primero el punto pendiente, después la herramienta y al final la selección. */
  const escapar = () => {
    if (notas?.cancelarMarcado()) return;
    if (mediciones.cancelar()) return;
    if (herramienta !== "elegir") {
      usar("elegir");
      canvas.focus();
    } else seleccionar(null);
  };
  const guia = crearGuia(porId("guia"), () => {
    escapar();
    canvas.focus();
  });
  for (const n of [porId("guia"), dialogoCorte])
    n.addEventListener("keydown", (e) => {
      if (e.key === "Escape") escapar();
    });
  let ayudaNavegar = true;
  /** Teléfono o puntero táctil: la guía habla de dedos. */
  const deDedos = matchMedia("(max-width: 40rem), (pointer: coarse)");
  deDedos.addEventListener("change", () => pintar());
  /** Última medida hecha con la herramienta en mano: la guía la muestra. */
  let reciente: string | null = null;
  const copiarUna = el("button", { type: "button" }, "Copiar");
  copiarUna.addEventListener("click", () => {
    const x = mediciones.lista.find((y) => y.cod === reciente);
    if (x) void copiarAlPortapapeles(`${formatoEsCL(x.L3d_m)} m`).then((ok) => (copiarUna.textContent = ok ? "Copiado" : "No se pudo copiar"));
  });
  const accion = (texto: string, al: () => void) => el("button", { type: "button", onclick: al }, texto);
  const btnValores = accion("Valores", () => {
    valoresAbiertos = !valoresAbiertos;
    pintar();
    if (valoresAbiertos) dialogoCorte.querySelector("input")!.focus();
  });
  const accionesCorte = [btnValores, accion("Restablecer", () => formCorte.restablecer()), accion("Apagar corte", () => formCorte.apagar())];

  function pasoActual(): PasoGuia | null {
    if (notas?.marcando) return { texto: ["Nota: toque un punto"], acciones: [salirNota], escape: true };
    const avisos = avisosMedida().map((a) => el("span", { class: "aviso" }, ` ${a}`));
    if (herramienta === "medir") {
      const base = { herramienta: "Medir" as const, escape: true };
      if (mediciones.pendiente) return { ...base, paso: "2/2", texto: ["Haga clic en el segundo punto", ...avisos] };
      const x = mediciones.lista.find((y) => y.cod === reciente);
      if (!x) return { ...base, paso: "1/2", texto: ["Haga clic en el primer punto", ...avisos] };
      copiarUna.textContent = "Copiar";
      const entre = x.entre ? [el("span", { class: "aviso" }, ` ${ENTRE_ARCHIVOS}.`)] : [];
      return { ...base, texto: [`${x.cod} · `, el("strong", { class: "res-guia" }, `${formatoEsCL(x.L3d_m)} m`), ". Elija otro punto o termine con Esc", ...entre, ...avisos], acciones: [copiarUna] };
    }
    if (herramienta === "cortar") return { herramienta: "Cortar", texto: ["Ingrese los límites de la caja"], acciones: accionesCorte, escape: true };
    if (ayudaNavegar) return { texto: [deDedos.matches ? "Un dedo para girar · dos dedos para acercar y desplazar" : "Arrastre para girar · rueda para acercar · Mayús + arrastre para desplazar"] };
    if (elementos && elegido === null) return { herramienta: "Elegir", texto: ["Haga clic en un elemento"] };
    return null;
  }

  const salirNota = el("button", { type: "button", onclick: () => void notas?.cancelarMarcado() }, "Salir");
  let resultados: ReturnType<typeof crearResultados> | null = null;
  /** Barra, guía, diálogo del corte y Resultados salen del mismo estado. */
  function pintar(): void {
    botones.elegir.setAttribute("aria-pressed", String(herramienta === "elegir"));
    botones.medir.setAttribute("aria-pressed", String(herramienta === "medir"));
    botones.cortar.setAttribute("aria-pressed", String(herramienta === "cortar"));
    dialogoCorte.hidden = !(herramienta === "cortar" && valoresAbiertos);
    btnValores.setAttribute("aria-expanded", String(!dialogoCorte.hidden));
    guia.pintar(pasoActual());
    guia.leer("");
    resultados ??= crearResultados(panel.seccion(1), {
      medir: () => usar("medir"),
      copiar: () => void copiarAlPortapapeles(mediciones.texto()).then((ok) => resultados!.mensaje(ok ? "Copiado." : "No se pudo copiar.")),
      borrarMedidas: () => mediciones.borrar(),
    });
    const filas: FilaResultado[] = mediciones.lista.map((x, i) => ({
      codigo: x.cod,
      valor: `${formatoEsCL(x.L3d_m)} m`,
      detalle: [par("Horizontal", x.Lh_m, "ΔZ", x.dZ_m), par("ΔX", x.dE_m, "ΔY", x.dN_m), ...(x.entre ? [el("p", { class: "aviso" }, ENTRE_ARCHIVOS)] : [])],
      visible: x.visible,
      // una medida entre archivos no es de ninguna versión: no admite nota
      ...(notas?.puedeCrear && !x.entre ? { crearNota: () => notas!.nuevaMedida(x) } : {}),
      alternar: () => mediciones.alternar(i),
      enfocar: () => vista.encuadrar(mediciones.cajaDe(i)),
      borrar: () => mediciones.borrarUna(i),
    }));
    if (cajaCorte) {
      const cajaDeCorte = cajaCorte;
      filas.push({
        codigo: "C1",
        valor: "Caja de corte",
        visible: corte.activa,
        alternar: () => {
          if (corte.activa) corte.apagar();
          else corte.aplicar(cajaDeCorte);
          marcarCorte();
          formCorte.anotar(corte.activa);
          pintar();
        },
        enfocar: () => {
          const g = new Box3().setFromPoints(aristasCaja(cajaDeCorte, marcoLocal(m, centroEscena)));
          vista.encuadrar({ min: g.min.toArray(), max: g.max.toArray() });
        },
        borrar: () => formCorte.apagar(),
      });
    }
    resultados.pintar(filas, avisosMedida(), mediciones.lista.length > 0, herramienta === "medir", gpu === null);
    panel.contar(1, filas.length);
    estados.medidas(mediciones.lista.length > 0);
  }
  const par = (a: string, x: number, b: string, y: number) =>
    el("p", { class: "par" }, el("span", {}, `${a} ${formatoEsCL(x)}`), el("span", {}, `${b} ${formatoEsCL(y)}`));

  // datos de cada archivo; en conjunto, uno bajo otro con su nombre
  let puntoDe: Array<(t: string) => void> = [];
  if (conjunto) {
    const bloques = conjunto.capas.map((x, k) => {
      const cuerpo = el("div", {});
      puntoDe.push(pintarInformacion(cuerpo, x.m, String(vj!.archivos[k].version), sistema));
      return el("details", { class: "datos-archivo", open: k === 0 }, el("summary", {}, x.nombre), cuerpo);
    });
    panel.seccion(3).replaceChildren(...bloques);
  } else puntoDe = [pintarInformacion(panel.seccion(3), m, datos.version, sistema)];
  pintarAyuda(panel.seccion(4));
  const destinoMiniatura = vj ? null : mismaPagina(datos.miniatura);
  // con la vista completa: el modelo está encuadrado junto a los paneles y el recorte sigue la zona libre
  const tomarMiniatura = () => (gpu || fallo || !mod.hayDatos || mod.cargando ? null : capturar(esc, fondo, zonas()));
  if (destinoMiniatura) panel.seccion(3).prepend(crearMiniatura(destinoMiniatura, tomarMiniatura));
  // la versión sin imagen guarda la primera al terminar de cargar (D1); quién puede lo decide el servidor
  let faltaMiniatura = destinoMiniatura !== null && datos.miniaturaFalta === "true";
  let esperaMiniatura = 0;
  const primeraMiniatura = () => {
    clearTimeout(esperaMiniatura);
    if (!faltaMiniatura || mod.cargando || !mod.hayDatos) return;
    esperaMiniatura = window.setTimeout(() => {
      const url = tomarMiniatura();
      if (url === null) return;
      faltaMiniatura = false;
      guardarPrimera(destinoMiniatura!, url);
    }, MINIATURA_ESPERA_MS);
  };

  const marco = porId("coordenadas");
  /** El pin bajo el puntero; al medir o marcar un punto, ninguno. */
  const pinEn = (x: number, y: number, dedo = false) => (herramienta === "medir" || notas?.marcando ? null : pines.en(x, y, dedo));
  const abrirNota = (id: string) => {
    abrirPestana(SEC_NOTAS);
    notas!.elegir(id);
  };
  const elegirEn = (x: number, y: number, dedo = false) => {
    if (gpu) return;
    const pin = pinEn(x, y, dedo);
    if (pin) return abrirNota(pin.id);
    const t = tocar(esc, mod, x, y);
    if (t) {
      // en conjunto, las coordenadas van en el marco del archivo de referencia, como el corte
      const valores = (t.comun ?? t.local).map((v) => conUnidad(v, "m"));
      const texto = `X ${valores[0]} · Y ${valores[1]} · Z ${valores[2]}`;
      // en monoespaciada solo los valores
      reemplazar(marco, ...["X", "Y", "Z"].flatMap((eje, i) => [`${i ? " · " : ""}${eje} `, el("span", { class: "mono" }, valores[i])]), ...(vj ? [" (locales de ", el("span", { class: "coord-ref", title: vj.referencia.nombre }, vj.referencia.nombre), ")"] : [" (locales)"]));
      puntoDe[t.capa ?? 0]?.(texto);
    }
    if (notas?.marcando) {
      if (t) notas.recibirPunto(t);
      return;
    }
    if (herramienta === "medir") {
      if (!t) return;
      const completa = mediciones.pendiente;
      mediciones.agregar(t, condicionesAlMedir());
      if (completa) {
        reciente = mediciones.lista[mediciones.lista.length - 1].cod;
        pintar();
      }
    } else if (elementos) {
      const n = t?.elemento ?? null;
      ultimoToque = t && n !== null ? { numero: n, local: t.local } : null;
      seleccionar(n === null || !vj ? n : vj.indice!.numeroDe(t!.capa!, n));
    }
  };

  // táctil antes que la navegación de ratón: detiene sus eventos para que CadNav no los vea
  let nav!: CadNav;
  // los gestos no llegan a los oyentes del ratón: el primero también cierra el aviso de navegación
  instalarTactil(canvas, {
    orbitar: (dx, dy) => (nav.orbitar(dx, dy), finAyuda()),
    panear: (dx, dy) => (nav.panear(dx, dy), finAyuda()),
    zoom: (f, x, y) => (nav.zoom(f, ndcDe(canvas, x, y)), finAyuda()),
    tocar: (x, y) => elegirEn(x, y, true),
  });
  /** Zonas de la escena libres de docks (NDC). En teléfono los docks no la tapan: se usa entera. */
  let zonas: () => Zona[] = () => [];
  nav = crearNav(esc, mod, caja, () => zonas());
  const fondo = montarFondo(esc, caja, centroEscena, () => nav.target);
  const encuadrar_ = nav.encuadrar;
  nav.encuadrar = (b) => {
    encuadrar_(b);
    recordar(b);
  };
  const alternar = nav.alternarProyeccion.bind(nav);
  nav.alternarProyeccion = () => reencuadrando(alternar);
  let abajo: [number, number] | null = null;
  canvas.addEventListener("pointerdown", (e) => (abajo = e.button === 0 ? [e.clientX, e.clientY] : null));
  // el aviso de navegación se va al primer movimiento
  const finAyuda = () => {
    if (!ayudaNavegar) return;
    ayudaNavegar = false;
    pintar();
  };
  canvas.addEventListener("wheel", finAyuda, { passive: true });
  canvas.addEventListener("pointermove", (e) => e.buttons && finAyuda());
  // lectura en vivo de la medida a medias: un punto por cuadro como máximo
  let puntero: [number, number] | null = null;
  canvas.addEventListener("pointermove", (e) => {
    if (herramienta !== "medir" || !mediciones.pendiente || e.buttons || gpu) return;
    const programado = puntero !== null;
    puntero = [e.clientX, e.clientY];
    if (!programado)
      requestAnimationFrame(() => {
        const p = puntero!;
        puntero = null;
        const largo = mediciones.apuntar(tocar(esc, mod, ...p));
        guia.leer(largo === null ? "" : `${formatoEsCL(largo)} m`);
      });
  });
  const senalarPin = (pin: { nombre: string } | null) => {
    canvas.style.cursor = pin ? "pointer" : "";
    if (pin) canvas.title = pin.nombre;
    else canvas.removeAttribute("title");
  };
  canvas.addEventListener("pointermove", (e) => senalarPin(e.buttons || e.pointerType !== "mouse" ? null : pinEn(e.clientX, e.clientY)));
  canvas.addEventListener("pointerleave", () => senalarPin(null));
  canvas.addEventListener("pointerup", (e) => {
    if (abajo && Math.hypot(e.clientX - abajo[0], e.clientY - abajo[1]) < ARRASTRE_MAX_PX) elegirEn(e.clientX, e.clientY);
    abajo = null;
  });
  const cajaElemento = (n: number): BBox | null => {
    if (!vj) return mod instanceof Ifc ? mod.cajaDe(n) : null;
    const o = vj.indice?.de(n);
    const capa = o && conjunto!.capas[o.capa];
    return capa?.tipo === "IFC" ? capa.modelo.cajaDe(o!.numero) : null;
  };
  const enfocar = () => {
    const b = elegido === null ? null : cajaElemento(elegido);
    if (b) vista.encuadrar(b);
  };
  // la ficha flota sobre la escena; en teléfono va en la sección, bajo el buscador
  const cajaFicha = porId("ficha");
  const ficha = el("div", { class: "ficha-cuerpo" });
  const vistaElementos =
    elementos &&
    crearElementos(panel.seccion(SEC_ELEMENTOS), ficha, elementos, (n) => seleccionar(n), enfocar, {
      disponible: () => !!notas?.puedeCrear,
      motivo: (x) => notas!.motivoElemento(x),
      crear: (x) => notas!.nuevaElemento(x, ultimoToque?.numero === x.numero ? ultimoToque.local : null),
    });
  function seleccionar(n: number | null): void {
    elegido = n;
    if (mod instanceof Ifc) mod.destacar(n);
    else if (conjunto) {
      // los números se repiten entre archivos: se destaca solo en el suyo
      const o = n === null ? undefined : vj!.indice?.de(n);
      conjunto.capas.forEach((x, k) => x.tipo === "IFC" && x.modelo.destacar(o?.capa === k ? o.numero : null));
    }
    void vistaElementos?.mostrar(n);
    cajaFicha.hidden = telefono.matches || n === null;
    pintar();
    if (n !== null && telefono.matches) abrirPestana(SEC_ELEMENTOS);
  }
  porId("ficha-cerrar").addEventListener("click", () => {
    seleccionar(null);
    canvas.focus();
  });

  const boton = (id: string, texto: string, ic: NombreIcono, accion: () => void, clase = "") =>
    el("button", { type: "button", id: `btn-${id}`, class: clase, onclick: accion }, icono(ic), el("span", {}, texto));
  const botones = {
    elegir: boton("elegir", "Elegir", "elegir", () => herramienta !== "elegir" && usar("elegir"), "ancho"),
    medir: boton("medir", "Medir", "medir", () => usar("medir")),
    cortar: boton("cortar", "Cortar", "caja", () => usar("cortar")),
    encuadrar: boton("encuadrar", "Encuadrar", "encuadrar", () => vista.encuadrar(caja)),
    vistas: boton("vistas", "Vistas", "vistas", () => desplegableVistas.alternar(), "angosto"),
    planta: boton("planta", "Planta", "planta", () => elegirVista(() => vista.preset("1"))),
    frontal: boton("frontal", "Frontal", "frontal", () => elegirVista(() => vista.preset("2"))),
    lateral: boton("lateral", "Lateral", "lateral", () => elegirVista(() => vista.preset("3"))),
    iso: boton("iso", "Iso", "isometrica", () => elegirVista(() => vista.preset("0"))),
    paralela: boton("proyeccion", "Paralela", "paralela", () => elegirVista(() => nav.alternarProyeccion())),
    panel: boton("panel", "Panel", "dock-der", () => verPanel(!abierto), "solo-telefono"),
  };
  const { elegir, medir: btnMedir, cortar, encuadrar, vistas, planta, frontal, lateral: deLado, iso, paralela } = botones;
  const grupoVistas = el("div", { id: "vistas", role: "group", "aria-label": "Vistas" }, planta, frontal, deLado, iso);
  const extra = el("div", { id: "vistas-extra", role: "group", "aria-label": "Proyección" });
  const separador = el("span", { class: "sep ancho", "aria-hidden": "true" });
  const desplegableVistas = crearGrupo(vistas, grupoVistas);
  function elegirVista(accion: () => void): void {
    accion();
    desplegableVistas.cerrar();
  }
  const herramientas = porId("herramientas");
  herramientas.classList.add("lista");
  /** Teléfono: riel dentro de la hoja, ficha bajo el buscador, Paralela entre las vistas y la barra de siempre. */
  const acomodar = () => {
    desplegableVistas.cerrar();
    const tel = telefono.matches;
    if (tel) lateral.prepend(porId("riel"));
    else raiz.insertBefore(porId("riel"), lateral);
    if (elementos) (tel ? panel.seccion(SEC_ELEMENTOS) : cajaFicha).append(ficha);
    cajaFicha.hidden = tel || elegido === null;
    (tel ? grupoVistas : extra).append(paralela);
    // a la vista «Iso»; el nombre accesible sigue siendo «Isométrica» y contiene lo que se lee
    reemplazar(iso.querySelector("span")!, "Iso", el("span", { class: tel ? "" : "no-visible" }, "métrica"));
    reemplazar(
      herramientas,
      ...(tel ? [encuadrar, vistas, grupoVistas, btnMedir, cortar, elegir] : [elegir, btnMedir, cortar, separador, encuadrar, vistas, grupoVistas, extra]),
      botones.panel,
      ...menuUsuario,
    );
  };
  telefono.addEventListener("change", acomodar);
  acomodar();

  botones.paralela.setAttribute("aria-pressed", "false");
  const fallas = (conjunto ? conjunto.capas.map((x) => x.m) : [m]).reduce((n, x) => n + (x.ifc?.omitidos.filter((o) => o.codigo === "GEOMETRIA_FALLIDA").length ?? 0), 0);
  if (fallas) {
    const texto = fallas === 1 ? "1 elemento no se pudo mostrar" : `${fallas} elementos no se pudieron mostrar`;
    porId("avisos").append(el("button", { type: "button", class: "aviso", onclick: () => (abrirPestana(3), porId("no-mostrados").focus()) }, icono("aviso"), `${texto} · Ver detalle`));
  }
  canvas.addEventListener("keydown", (e) => {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    const k = e.key.toLowerCase();
    if (teclaDeNavegacion(nav, vista, caja, e)) e.preventDefault();
    else if (k === "m") usar("medir");
    else if (k === "c") usar("cortar");
    else if (k === "f") enfocar();
    else if (e.key === "Escape") escapar();
  });

  const hitos: { primerDato?: number; cargaCompleta?: number } = {};
  let anotarPuntos = () => {};
  if (mod instanceof Nube) {
    const nube = mod;
    const anotar = pintarVista(panel.seccion(0), {
      modo: nube.modoColor,
      modos: [...(["color", "intensidad"] as const).filter((x) => m.nube!.atributos.includes(x)), "altura"],
      tamano: nube.tamanoPunto,
      alturas: [m.caja_local_m.min[2], m.caja_local_m.max[2]],
      relieve: nube.relieve,
      relieveDisponible: nube.relieveDisponible,
      rejilla: fondo ?? undefined,
      realzar: (r) => {
        nube.realzar(r);
        // el aviso del nivel «reposo» solo habla del relieve
        if (calidad.nivel === "reposo") {
          if (r === "no") avisoCalidad.remove();
          else porId("avisos").append(avisoCalidad);
        }
      },
      colorear: (x) => nube.colorear(x),
      dimensionar: (t) => nube.dimensionar(t),
    });
    anotarPuntos = () => anotar(nube.puntosCargados, m.nube!.puntos_publicados_adim);
  }
  porId("georef-movil").addEventListener("click", () => abrirPestana(3));

  // aviso de memoria: uno solo, con varios archivos o con uno
  const avisoMemoria = el("p", { role: "status", class: "aviso aviso-memoria" });
  function avisarMemoria(texto: string | null): void {
    if (!texto) return avisoMemoria.remove();
    if (avisoMemoria.textContent !== texto) reemplazar(avisoMemoria, icono("aviso"), texto);
    if (!avisoMemoria.isConnected) porId("avisos").append(avisoMemoria);
  }
  /** Con un solo archivo nadie más mira los rechazos de la caché: un modelo puede quedar sin elementos. */
  let rechazo: EstadoRechazo = { confirmar: false, aviso: null };
  let vistaMemoria = "";
  function vigilarMemoria(uno: Nube | Ifc): void {
    const cam = esc.camara;
    const vista = [...cam.matrixWorld.elements, ...cam.projectionMatrix.elements, canvas.clientWidth, canvas.clientHeight].join();
    const cambio = vista !== vistaMemoria;
    vistaMemoria = vista;
    const rechaza = uno.rechazadas > 0;
    const r = evaluarRechazo(rechazo, { cambio, cargando: uno.cargando, nube: rechaza && uno instanceof Nube, ifc: rechaza && uno instanceof Ifc });
    rechazo = r.estado;
    if (r.pedir) uno.actualizar();
    avisarMemoria(rechazo.aviso === "ifc" ? "El modelo puede verse incompleto: falta memoria en este equipo." : rechazo.aviso === "nube" ? "No cabe todo el detalle en memoria. Acérquese." : null);
  }

  // panel «Archivos» (E66): en conjunto, las capas; con un archivo, lo que se puede agregar
  let refrescarArchivos = () => {};
  if (conj) montarArchivos(conj);
  function montarArchivos(entregado: DatosConjunto): void {
    const d = vj?.datos ?? entregado;
    const maximo = vj?.maximo ?? (telefono.matches ? MAXIMO_ARCHIVOS_TELEFONO : MAXIMO_ARCHIVOS);
    const fuera = vj?.fuera ?? [];
    const cargados = vj?.archivos ?? d.archivos;
    const juntosEn = mismaPagina(d.juntos);
    let panelArchivos: PanelArchivos;
    const irA = (url: string | null) => {
      if (!url) return;
      if (!mediciones.lista.length) return location.assign(url);
      abrirPestana(SEC_ARCHIVOS);
      panelArchivos.confirmar(() => location.assign(url), () => copiarAlPortapapeles(mediciones.texto()));
    };
    const quitar = (id: number) => {
      const resto = d.archivos.filter((a) => a.id !== id);
      const solo = resto.length === 1 ? mismaPagina(resto[0].abrir) : null;
      irA(solo ?? (juntosEn && direccionJuntos(juntosEn, resto)));
    };
    const fallaDe = new Map<number, Falla>();
    const falladas = new Map<number, HTMLElement>();
    const alternar = (k: number) => {
      conjunto!.mostrar(k, !conjunto!.capas[k].visible);
      if (elegido !== null && vj!.indice?.de(elegido)?.capa === k) seleccionar(null);
      refrescarArchivos();
    };
    const extra = (k: number): Node | null => {
      const capa = conjunto!.capas[k];
      if (capa.tipo !== "NUBE") return null;
      const nube = capa.modelo as Nube;
      const { caja_local_m: cl, nube: det } = capa.m;
      return el(
        "details",
        {},
        el("summary", {}, "Color y tamaño"),
        ...controlesNube(
          {
            modo: nube.modoColor,
            modos: [...(["color", "intensidad"] as const).filter((x) => det!.atributos.includes(x)), "altura"],
            tamano: nube.tamanoPunto,
            alturas: [cl.min[2], cl.max[2]],
            colorear: (x) => {
              nube.colorear(x);
              refrescarArchivos();
            },
            dimensionar: (t) => nube.dimensionar(t),
          },
          `modo-${k}`,
        ),
      );
    };
    const tipoDe = (x: Manifiesto) => `${x.tipo === "NUBE" ? "Nube" : "Modelo"} ${x.origen.formato}`;
    const filas: FilaPanel[] = cargados.map((a, k) => ({
      nombre: a.nombre,
      version: a.version,
      tipo: [tipoDe(vj ? conjunto!.capas[k].m : m), ...(vj && a.id === vj.referencia.id ? ["Referencia de coordenadas"] : []), ...(vj && a.ultima === false ? ["Hay una versión más nueva"] : [])].join(" · "),
      ...(vj
        ? {
            responder: mismaPagina(a.responder) ?? undefined,
            alternar: () => alternar(k),
            encuadrar: () => {
              const b = cajaComun(m, conjunto!.capas[k].m);
              vista.encuadrar({ min: b.min.map((v, i) => v * 1000 - centroEscena[i]) as BBox["min"], max: b.max.map((v, i) => v * 1000 - centroEscena[i]) as BBox["max"] });
            },
            quitar: () => quitar(a.id),
            extra: extra(k),
          }
        : {}),
    }));
    const aLaVista = el("p", { class: "puntos-vista" });
    panelArchivos = crearArchivos(panel.seccion(SEC_ARCHIVOS), {
      filas,
      datos: d,
      sistema: vj ? d.sistema : undefined,
      fuera: fuera.map((a) => ({ nombre: a.nombre, abrir: a.abrir })),
      notaFuera: `En este dispositivo se muestran hasta ${maximo} archivos, con ${MAXIMO_IFC} modelos.`,
      lleno: d.archivos.length >= maximo ? `Máximo ${maximo} archivos. Quite uno para agregar otro.` : null,
      impedimento: (a) => {
        const modelos = d.archivos.filter((x) => x.tipo === "IFC").length;
        return a.tipo === "IFC" && modelos >= MAXIMO_IFC ? `Máximo ${MAXIMO_IFC} modelos.` : null;
      },
      agregar: (a) => irA(juntosEn && direccionJuntos(juntosEn, [...d.archivos, a])),
      comunes:
        vj && nubes
          ? [
              ...controlesVista({ relieve: conjunto!.relieve, relieveDisponible: conjunto!.relieveDisponible, rejilla: fondo ?? undefined, realzar: (r) => conjunto!.realzar(r) }).filter((x): x is Node => x !== null),
              aLaVista,
            ]
          : [],
    });
    if (!vj) {
      panelArchivos.filas[0].estado("");
      return;
    }

    const avisoCapa = (id: number, texto: string, reintentar?: () => void) => {
      falladas.get(id)?.remove();
      const p = el("p", { role: "status", class: "aviso aviso-capa" }, icono("aviso"), texto, reintentar ? el("button", { type: "button", onclick: reintentar }, "Reintentar") : null);
      falladas.set(id, p);
      porId("avisos").append(p);
    };
    for (const t of vj.separadas) {
      const p = el("p", { role: "status", class: "aviso aviso-separado" }, icono("aviso"), t);
      p.append(el("button", { type: "button", "aria-label": "Cerrar aviso", title: "Cerrar aviso", onclick: () => (p.remove(), canvas.focus()) }, icono("cerrar")));
      porId("avisos").append(p);
    }
    for (const a of vj.sinAbrir) avisoCapa(a.id, `${a.nombre}: no se pudo cargar.`, () => irA(location.href));

    const MOTIVO: Record<Exclude<Falla, "sesion" | "conexion">, string> = {
      "no-disponible": "ya no está disponible. Se ocultó.",
      verificacion: "no pasó la verificación. Se ocultó; avise a quien lo publicó.",
      lectura: "no se pudo leer. Se ocultó.",
    };
    vj.alFallar = (id, falla) => {
      const k = vj.archivos.findIndex((a) => a.id === id);
      if (k < 0 || falla === "sesion") return;
      const a = vj.archivos[k];
      // un corte no tapa un error que no se arregla reintentando
      if (falla === "conexion") {
        if (fallaDe.has(id) && fallaDe.get(id) !== "conexion") return;
        fallaDe.set(id, falla);
        avisoCapa(id, `${a.nombre}: se perdió la conexión.`, () => {
          vj.alRecuperar(id);
          vj.fuentes[k].reintentar();
          const modelo = conjunto!.capas[k].modelo as Nube | Ifc;
          modelo.tiles.resetFailedTiles();
          conjunto!.actualizar();
        });
      } else {
        fallaDe.set(id, falla);
        avisoCapa(id, `${a.nombre}: ${MOTIVO[falla]}`);
        conjunto!.mostrar(k, false);
        panelArchivos.filas[k].anular();
        nombrarConjunto(vj.archivos.filter((x) => (fallaDe.get(x.id) ?? "conexion") === "conexion").length, entregado.archivos.length);
        if (elegido !== null && vj.indice?.de(elegido)?.capa === k) seleccionar(null);
        if (conjunto!.capas.every((x) => !x.visible) && vj.archivos.every((x) => fallaDe.has(x.id))) mostrarError(falla);
      }
      refrescarArchivos();
    };
    vj.alRecuperar = (id) => {
      if (fallaDe.get(id) !== "conexion") return;
      fallaDe.delete(id);
      falladas.get(id)?.remove();
      refrescarArchivos();
    };

    refrescarArchivos = () => {
      conjunto!.capas.forEach((x, k) => {
        const falla = fallaDe.get(vj.archivos[k].id);
        const fila = panelArchivos.filas[k];
        if (falla) fila.estado(falla === "conexion" ? "Sin conexión." : "No disponible.", {});
        else fila.estado(!x.visible ? "Oculto" : x.modelo.cargando ? "Cargando…" : "Cargado");
        fila.visible(x.visible);
      });
      const porAltura = conjunto!.capas.filter((x) => x.visible && x.tipo === "NUBE" && (x.modelo as Nube).modoColor === "altura").length;
      panelArchivos.avisos(porAltura > 1 ? ["Cada nube usa su propia escala de altura."] : []);
      const memoria = conjunto!.avisoMemoria;
      // «Oculte otro archivo» solo si queda alguno que ocultar; si no, el texto de un archivo
      const varios = conjunto!.capas.filter((x) => x.visible).length > 1;
      avisarMemoria(
        memoria === "ifc"
          ? `El modelo puede verse incompleto: falta memoria${varios ? ". Oculte otro archivo." : " en este equipo."}`
          : memoria === "nube"
            ? `No cabe todo el detalle en memoria. ${varios ? "Oculte un archivo o acérquese." : "Acérquese."}`
            : null,
      );
      const total = conjunto!.capas.reduce((n, x) => n + (x.m.nube?.puntos_publicados_adim ?? 0), 0);
      aLaVista.textContent = `Puntos a la vista: ${formatoEsCL(conjunto!.puntosCargados, 0)} de ${formatoEsCL(total, 0)}`;
    };
    for (const [id, falla] of vj.pendientes) vj.alFallar(id, falla);
    refrescarArchivos();
  }

  // calidad adaptable: aviso con la vuelta a la completa; solo está en la página mientras la calidad esté reducida
  const textoCalidad = el("span", {});
  const avisoCalidad = el(
    "p",
    { role: "status", class: "aviso aviso-calidad" },
    icono("aviso"),
    textoCalidad,
    el("button", { type: "button", onclick: () => calidad.completa() }, "Usar calidad completa"),
  );
  const calidad: Calidad = new Calidad(nubes ? "NUBE" : "IFC", esc.renderer.getPixelRatio(), (a, reducida) => {
    textoCalidad.textContent = calidad.nivel === "reposo" ? "Relieve solo al detenerse, para mover mejor la vista. " : "Calidad reducida para mover mejor la vista. ";
    if (reducida) porId("avisos").append(avisoCalidad);
    else avisoCalidad.remove();
    if (nubes) {
      nubes.relieveSoloQuieto = a.soloQuieto;
      // cambiar el tope recalcula el detalle: solo si de verdad cambia
      if (nubes.topePuntos !== a.tope) nubes.fijarTope(a.tope);
    }
    if (esc.renderer.getPixelRatio() !== a.densidad) {
      esc.renderer.setPixelRatio(a.densidad);
      esc.redimensionar();
    }
    mod.actualizar();
  }, () => nubes !== null && nubes.relieve !== "no");
  let camaraDibujada = "";
  if (new URLSearchParams(location.search).get("diagnostico") === "1")
    instalarDiagnostico(panel.seccion(3), {
      esc,
      mod,
      nube: nubes,
      calidad,
      encuadrar: () => vista.encuadrar(caja),
      girar: (dx) => nav.orbitar(dx, 0),
      hayGpu: () => gpu === null,
      perdidasGpu: () => perdidasGpu,
      reintentos: () => fuente.reintentosRango,
      hitos,
    });

  const pines = crearPines(porId("pines"), esc, abrirNota); // con teclado, el botón del pin
  let creaba = false;
  if (vj) panel.seccion(SEC_NOTAS).replaceChildren(el("p", {}, "Abra un archivo solo para ver o crear notas."));
  else if (urlNotas) {
    notas = crearNotas({
      sec: panel.seccion(SEC_NOTAS),
      url: urlNotas,
      origenLocalM: m.origen_local_m,
      centroMm: centroEscena,
      elementos: elementos?.lista ?? null,
      camaraActual: () => ({ posicion: nav.pos.toArray(), mira: nav.target.toArray(), paralela: nav.esOrtografica }),
      aplicarCamara: (p, objetivo, paralela) => nav.aplicarVista(p, objetivo, paralela),
      enfocarElemento: (n) => {
        const b = cajaElemento(n);
        if (b) vista.encuadrar(b);
      },
      resaltar: (n) => void (mod instanceof Ifc && mod.destacar(n ?? elegido)),
      pines: (lista, sel) => pines.pintar(lista, sel),
      contar: (n) => panel.contar(SEC_NOTAS, n),
      abrirPanel: () => verPanel(true, SEC_NOTAS),
      plegarPanel: () => {
        // bajo 64rem el panel tapa la escena
        if (!matchMedia("(max-width: 63.99rem)").matches) return;
        verPanel(false);
        canvas.focus();
      },
      cambio: () => {
        pintar();
        // la ficha abierta gana o pierde «Crear nota» cuando llega la lista
        if (creaba !== notas!.puedeCrear) {
          creaba = notas!.puedeCrear;
          if (elegido !== null) void vistaElementos?.mostrar(elegido);
        }
      },
    });
    panel.seccion(SEC_NOTAS).addEventListener("keydown", (e) => {
      if (e.key === "Escape") notas!.cancelarMarcado();
    });
    void notas.cargar();
  }

  const ejes = crearEjes(porId("ejes"));
  esc.alRender = () => {
    pines.ubicar();
    const vistaCamara = [...esc.camara.matrixWorld.elements, ...esc.camara.projectionMatrix.elements].join();
    const movio = vistaCamara !== camaraDibujada && camaraDibujada !== "" && document.visibilityState !== "hidden";
    camaraDibujada = vistaCamara;
    calidad.cuadro(performance.now(), esc.cuadros, movio);
    mediciones.ubicar();
    ejes(esc.camara);
    botones.paralela.setAttribute("aria-pressed", String(nav.esOrtografica));
  };
  esc.alRedimensionar = () => (sigueIgual() ? vista.encuadrar(auto!.caja) : nav.aplicar());
  mod.alCambiar = () => {
    const cargando = mod.cargando;
    // con algo ya dibujado se puede navegar; «Cargando detalle…» aparece solo desde ahí
    if ((mod.hayDatos || !cargando) && !fallo) {
      if (!gpu) estados.ocultar();
      visible = true;
    }
    detalle.textContent = cargando && visible && !fallo ? "Cargando detalle…" : "";
    raiz.dataset.cargando = String(cargando);
    anotarPuntos();
    refrescarArchivos();
    if (!vj) vigilarMemoria(mod as Nube | Ifc);
    if (mod.hayDatos) hitos.primerDato ??= performance.now();
    if (!cargando) hitos.cargaCompleta ??= performance.now();
    if (!cargando) pintar();
    primeraMiniatura();
  };
  alGpu = () => {
    // la medida a medias se cancela; las terminadas quedan. Al volver, Medir queda apagado
    botones.medir.disabled = gpu !== null;
    mediciones.cancelar();
    if (herramienta === "medir") usar("elegir");
    pintar();
    // la segunda pérdida baja un nivel, aunque antes se haya pedido la calidad completa
    if (!gpu && perdidasGpu === 2) calidad.bajar();
  };
  if (gpu) alGpu();
  pintar();
  lateral.hidden = false;
  // el panel parte abierto solo en pantallas anchas; al cambiar de ancho vuelve a su estado de partida
  verPanel(ancho.matches);
  ancho.addEventListener("change", () => verPanel(ancho.matches));
  zonas = () => {
    if (telefono.matches) return [];
    const r = canvas.getBoundingClientRect();
    const de = (n: Element) => n.getBoundingClientRect();
    const izquierda = de(porId("riel")).right;
    // entre 641 y 1023 px el panel se superpone y no resta escena
    const conPanel = abierto && matchMedia("(min-width: 64rem)").matches;
    const x0 = (conPanel ? de(lateral).right : izquierda) + 12 - r.left;
    const x1 = r.width - 12;
    const y0 = 12;
    const y1 = de(herramientas).top - r.top - 60; // sobre la barra va la guía
    const esquina = [grupoVistas, extra].map(de).filter((b) => b.width && b.height);
    const zona = (xa: number, xb: number, ya: number, yb: number): Zona[] =>
      xb - xa < 100 || yb - ya < 100 ? [] : [{ x: [(2 * xa) / r.width - 1, (2 * xb) / r.width - 1], y: [1 - (2 * yb) / r.height, 1 - (2 * ya) / r.height] }];
    if (!esquina.length) return zona(x0, x1, y0, y1);
    // la esquina de las vistas se evita por el lado o por abajo
    const cx = Math.min(...esquina.map((b) => b.left)) - r.left - 8;
    const cy = Math.max(...esquina.map((b) => b.bottom)) - r.top + 8;
    return [...zona(x0, Math.min(x1, cx), y0, y1), ...zona(x0, x1, Math.max(y0, cy), y1)];
  };
  esc.redimensionar();
  nav.preset("0");
  mirarDeApertura(nav);
  vista.encuadrar(caja);
  // solo en pruebas: acceso de lectura para medir puntos conocidos y contar cuadros
  if (import.meta.env.MODE === "test") Object.assign(window, { __visorDatos: { esc, mod, nav, m, mediciones, fuente, calidad, fondo, zonas } });
}

void iniciar();
