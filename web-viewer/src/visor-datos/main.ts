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
import { ARRASTRE_MAX_PX, GPU_AVISO_MS, GPU_ESPERA_MS, MINIATURA_ESPERA_MS } from "./config";
import { cajaInicial, CajaCorte, marcoLocal } from "./corte";
import { instalarDiagnostico } from "./diagnostico";
import { crearEjes } from "./ejes";
import { Elementos } from "./elementos";
import { crearEstados, type Estado } from "./estados";
import { crearGrupo } from "./grupo";
import { icono, type NombreIcono } from "./iconos";
import { montarFondo } from "./fondo";
import { crearGuia, type PasoGuia } from "./guia";
import { ErrorDatos, Fuente, resolverBase } from "./fuente";
import { Ifc } from "./ifc";
import { leerManifiesto, type Manifiesto } from "./manifiesto";
import { montarMarcaAgua } from "./marca-agua";
import { Mediciones } from "./medida";
import { capturar, crearMiniatura, guardarPrimera } from "./miniatura";
import type { Modelo } from "./modelo";
import { crearNav, mirarDeApertura, ndcDe, teclaDeNavegacion, tocar, type Zona } from "./navegar";
import { abrirNube, centroMm, Nube } from "./nube";
import { crearElementos, pintarAyuda, pintarCorte, pintarInformacion, pintarVista, toleranciaMm } from "./panel";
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
if (datos.version) {
  porId("seg-enlace").hidden = false;
  let borrar = 0;
  porId("copiar-enlace").addEventListener("click", () => {
    const enlace = new URL(location.href);
    enlace.hash = "";
    enlace.searchParams.set("version", datos.version!);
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
  const rotulo = nube ? "PUNTOS" : "ELEMENTOS MOSTRADOS";
  porId("cantidad-rotulo").textContent = rotulo;
  porId("cantidad").textContent = cantidad;
  porId("seg-cantidad").hidden = false;
  const conUnidades = typeof n === "number" ? `${cantidad} ${n === 1 ? singular : plural}` : `${plural[0].toUpperCase()}${plural.slice(1)}: ${cantidad}`;
  porId("tira").textContent = `${tipo} · Versión ${version} · ${conUnidades}`;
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
  const panel = crearRiel(
    porId("riel"),
    porId("panel-titulo"),
    porId("secciones"),
    [
      { clave: 0, nombre: elementos ? "Elementos" : "Nube", icono: elementos ? "elementos" : "nube" },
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
    if (mod instanceof Nube)
      return [...(mod.cargando ? ["Puede haber más puntos por cargar."] : []), ...(mod.factorDetalle > 1 ? ["Detalle reducido: acérquese para medir."] : [])];
    const tol = toleranciaMm(m);
    return tol === null ? [] : [`En superficies curvas la medición puede diferir hasta ${formatoEsCL(tol, tol % 1 ? 2 : 0)} mm (triangulación).`];
  };

  // corte: la caja definida se conserva aunque se oculte desde Resultados
  const corte = new CajaCorte(esc, mod, m);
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
  const formCorte = pintarCorte(dialogoCorte, cajaInicial(m), aplicarCorte, quitarCorte, () => {
    valoresAbiertos = false;
    pintar();
    botones.cortar.focus();
  });

  /** Cambia de herramienta; pedir la activa la deja en «Elegir». */
  function usar(h: typeof herramienta): void {
    if (h === "medir" && gpu) return;
    const nueva = h === herramienta ? "elegir" : h;
    if (nueva !== "medir") mediciones.cancelar();
    else reciente = null;
    herramienta = nueva;
    ayudaNavegar = false;
    valoresAbiertos = nueva === "cortar";
    if (nueva === "cortar" && !cajaCorte) aplicarCorte(cajaInicial(m));
    canvas.classList.toggle("midiendo", nueva === "medir");
    pintar();
    if (nueva === "medir") canvas.focus();
  }
  /** Esc: primero el punto pendiente, después la herramienta y al final la selección. */
  const escapar = () => {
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
    const avisos = avisosMedida().map((a) => el("span", { class: "aviso" }, ` ${a}`));
    if (herramienta === "medir") {
      const base = { herramienta: "Medir" as const, escape: true };
      if (mediciones.pendiente) return { ...base, paso: "2/2", texto: ["Haga clic en el segundo punto", ...avisos] };
      const x = mediciones.lista.find((y) => y.cod === reciente);
      if (!x) return { ...base, paso: "1/2", texto: ["Haga clic en el primer punto", ...avisos] };
      copiarUna.textContent = "Copiar";
      return { ...base, texto: [`${x.cod} · `, el("strong", { class: "res-guia" }, `${formatoEsCL(x.L3d_m)} m`), ". Elija otro punto o termine con Esc", ...avisos], acciones: [copiarUna] };
    }
    if (herramienta === "cortar") return { herramienta: "Cortar", texto: ["Ingrese los límites de la caja"], acciones: accionesCorte, escape: true };
    if (ayudaNavegar) return { texto: [deDedos.matches ? "Un dedo para girar · dos dedos para acercar y desplazar" : "Arrastre para girar · rueda para acercar · Mayús + arrastre para desplazar"] };
    if (elementos && elegido === null) return { herramienta: "Elegir", texto: ["Haga clic en un elemento"] };
    return null;
  }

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
      detalle: [par("Horizontal", x.Lh_m, "ΔZ", x.dZ_m), par("ΔX", x.dE_m, "ΔY", x.dN_m)],
      visible: x.visible,
      alternar: () => mediciones.alternar(i),
      enfocar: () => vista.encuadrar(mediciones.cajaDe(i)),
      borrar: () => mediciones.borrarUna(i),
    }));
    if (cajaCorte) {
      const c = cajaCorte;
      filas.push({
        codigo: "C1",
        valor: "Caja de corte",
        visible: corte.activa,
        alternar: () => {
          if (corte.activa) corte.apagar();
          else corte.aplicar(c);
          marcarCorte();
          formCorte.anotar(corte.activa);
          pintar();
        },
        enfocar: () => {
          const g = new Box3().setFromPoints(aristasCaja(c, marcoLocal(m)));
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

  const ultimoPunto = pintarInformacion(panel.seccion(3), m, datos.version);
  pintarAyuda(panel.seccion(4));
  const destinoMiniatura = mismaPagina(datos.miniatura);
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
  const elegirEn = (x: number, y: number) => {
    if (gpu) return;
    const t = tocar(esc, mod, x, y);
    if (t) {
      const valores = t.local.map((v) => conUnidad(v, "m"));
      const texto = `X ${valores[0]} · Y ${valores[1]} · Z ${valores[2]}`;
      // en monoespaciada solo los valores
      reemplazar(marco, ...["X", "Y", "Z"].flatMap((eje, i) => [`${i ? " · " : ""}${eje} `, el("span", { class: "mono" }, valores[i])]), " (locales)");
      ultimoPunto(texto);
    }
    if (herramienta === "medir") {
      if (!t) return;
      const completa = mediciones.pendiente;
      mediciones.agregar(t);
      if (completa) {
        reciente = mediciones.lista[mediciones.lista.length - 1].cod;
        pintar();
      }
    } else if (elementos) seleccionar(t?.elemento ?? null);
  };

  // táctil antes que la navegación de ratón: detiene sus eventos para que CadNav no los vea
  let nav!: CadNav;
  // los gestos no llegan a los oyentes del ratón: el primero también cierra el aviso de navegación
  instalarTactil(canvas, {
    orbitar: (dx, dy) => (nav.orbitar(dx, dy), finAyuda()),
    panear: (dx, dy) => (nav.panear(dx, dy), finAyuda()),
    zoom: (f, x, y) => (nav.zoom(f, ndcDe(canvas, x, y)), finAyuda()),
    tocar: elegirEn,
  });
  /** Zonas de la escena libres de docks (NDC). En teléfono los docks no la tapan: se usa entera. */
  let zonas: () => Zona[] = () => [];
  nav = crearNav(esc, mod, caja, () => zonas());
  const fondo = montarFondo(esc, caja, c, () => nav.target);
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
  canvas.addEventListener("pointerup", (e) => {
    if (abajo && Math.hypot(e.clientX - abajo[0], e.clientY - abajo[1]) < ARRASTRE_MAX_PX) elegirEn(e.clientX, e.clientY);
    abajo = null;
  });
  const enfocar = () => {
    const b = elegido === null || !(mod instanceof Ifc) ? null : mod.cajaDe(elegido);
    if (b) vista.encuadrar(b);
  };
  // la ficha flota sobre la escena; en teléfono va en la sección, bajo el buscador
  const cajaFicha = porId("ficha");
  const ficha = el("div", { class: "ficha-cuerpo" });
  const vistaElementos = elementos && crearElementos(panel.seccion(0), ficha, elementos, (n) => seleccionar(n), enfocar);
  function seleccionar(n: number | null): void {
    elegido = n;
    if (mod instanceof Ifc) mod.destacar(n);
    void vistaElementos?.mostrar(n);
    cajaFicha.hidden = telefono.matches || n === null;
    pintar();
    if (n !== null && telefono.matches) abrirPestana(0);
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
    (tel ? panel.seccion(0) : cajaFicha).append(...(elementos ? [ficha] : []));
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
  const fallas = m.ifc?.omitidos.filter((o) => o.codigo === "GEOMETRIA_FALLIDA").length ?? 0;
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

  // calidad adaptable: aviso con la vuelta a la completa; solo está en la página mientras la calidad esté reducida
  const textoCalidad = el("span", {});
  const avisoCalidad = el(
    "p",
    { role: "status", class: "aviso aviso-calidad" },
    icono("aviso"),
    textoCalidad,
    el("button", { type: "button", onclick: () => calidad.completa() }, "Usar calidad completa"),
  );
  const calidad: Calidad = new Calidad(mod instanceof Nube ? "NUBE" : "IFC", esc.renderer.getPixelRatio(), (a, reducida) => {
    textoCalidad.textContent = calidad.nivel === "reposo" ? "Relieve solo al detenerse, para mover mejor la vista. " : "Calidad reducida para mover mejor la vista. ";
    if (reducida) porId("avisos").append(avisoCalidad);
    else avisoCalidad.remove();
    if (mod instanceof Nube) {
      mod.relieveSoloQuieto = a.soloQuieto;
      // cambiar el tope recalcula el detalle: solo si de verdad cambia
      if (mod.topePuntos !== a.tope) mod.fijarTope(a.tope);
    }
    if (esc.renderer.getPixelRatio() !== a.densidad) {
      esc.renderer.setPixelRatio(a.densidad);
      esc.redimensionar();
    }
    mod.actualizar();
  }, () => mod instanceof Nube && mod.relieve !== "no");
  let camaraDibujada = "";
  if (new URLSearchParams(location.search).get("diagnostico") === "1")
    instalarDiagnostico(panel.seccion(3), {
      esc,
      mod,
      nube: mod instanceof Nube ? mod : null,
      calidad,
      encuadrar: () => vista.encuadrar(caja),
      girar: (dx) => nav.orbitar(dx, 0),
      hayGpu: () => gpu === null,
      perdidasGpu: () => perdidasGpu,
      reintentos: () => fuente.reintentosRango,
      hitos,
    });

  const ejes = crearEjes(porId("ejes"));
  esc.alRender = () => {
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
