// Aplicación del visor reconstruido: une escena, carga, picking, navegación, medición, capas, caché y boceto,
// y las funciones v2 (pestañas, estructura, coloreo, caja de sección, medición múltiple, comparación C1, vistas, versiones, presentación).
import * as THREE from "three";
import { Escena } from "../scene/escena";
import { CadNav } from "../nav/cadnav";
import { ViewCube } from "../nav/viewcube";
import { bboxDe, type BBox, type V3 } from "../nav/vistas";
import { cargarModelo, liberar, peticionesGlb, type ElementoModelo, type ModeloCargado, type SceneConfig } from "../models/glb";
import { construirResalte, pickear } from "../models/picking";
import { CacheLru } from "./cache";
import { medir, type Medicion } from "../medir/medicion";
import { formatoTecnico, rotuloCorto, rotuloMedicion } from "../medir/multiple";
import { aplicarEntrada, parsearEntrada, parsearNumero } from "../sketch/entrada-numerica";
import { aplicarRestriccion, intersectarPlano, type PlanoTrabajo, type Restriccion } from "../sketch/restricciones";
import { buscarSnap, type ModoSnap } from "../sketch/snap";
import { Boceto } from "../sketch/boceto";
import type { Marco, Vec3 } from "../geo-core/geo";
import { MarcoEscena } from "../geo-core/marco-escena";
import { cargarPaquete, contextoGeo, ejesDe, ETIQUETA_ESTADO, FRASE_NO_VALIDADA, filasCajetin, filasPermisos, itemsSelector, lineasVinculo, marcoDeVista, mensajeBajada, mensajeCarga, modoCoordenadas, PAQUETE_SIN_MARCOS, sistemaDe, textoBarraCoord, TEXTO_COPIA, textoMarco, ayudaEntrada, conIdsEnteros, faltaArroba, type ContextoGeo, type ModoCoord, type Paquete } from "./marcos";
import type { EstadoGeorref } from "./permisos";
import { comparabilidad, marcoDeLado, type Comparabilidad } from "../comparar/marcos";
import { colorToken } from "../ui/tokens";
import { el, reemplazar } from "../ui/dom";
import { Pestanas } from "../ui/pestanas";
import { PanelEstructura } from "../estructura/panel";
import { PanelTabla } from "../tabla/panel";
import { atributosDisponibles, enOtrasCoordenadas, clasificar, type Clasificacion, type DefAtributo } from "../color/coloreo";
import { aplicarColoreo, hayColoreo, quitarColoreo } from "../color/aplicar";
import { PanelLeyenda, type VMComparacion } from "../leyenda/panel";
import { categoriasPorElemento, type Categoria, elementosDe, ladoDeModelo, representa, TOKEN, validarComparacion, type ComparacionC1, type ResultadoValidacion } from "../comparar/c1";
import { aristasCaja, cajaDeBBox, CLAVES_CAJA, dentroDeCaja, planosDeCaja, validarCaja, type Caja } from "../corte/caja";
import { PanelCorte } from "../corte/panel";
import { itemVersion, type ItemVersion } from "../ui/versiones";
import { PanelVistas } from "../ui/panel-vistas";
import { Shell } from "../ui/shell/shell";
import { Cinta, TEXTO_RESULTADOS_VACIO, type EstadoBoton } from "../ui/shell/cinta";
import { Docks, type RegionDock } from "../ui/shell/docks";
import { adjuntarTooltip, mostrar as mostrarTooltip } from "../ui/tooltip";
import { truncarMedio } from "../ui/truncar";
import { comando, comandoDeTecla, lineasAyuda, normalizarTecla, requiereModelo, textoTooltip } from "../ui/shell/comandos";
import { icono } from "../ui/iconos";
import { abrirMenu } from "../ui/shell/menu";
import { PANELES } from "../ui/shell/paneles";
import { insignia, mensajeEstado, sinDato } from "../ui/estado";
import { contenidoPropiedades } from "../ui/propiedades";
import { copiarAlPortapapeles } from "../ui/portapapeles";
import { CATALOGO, PanelMensajes, RegistroMensajes } from "../ui/mensajes";
import { formatoEsCL, SIN_DATO, textoCopia } from "../ui/formato";
import { agregarVista, borrarVista, leerVistas, MINIATURA_ALTO, MINIATURA_ANCHO, type Almacen, type VistaUsuario } from "../ui/vistas-usuario";

/** R-12 (7d): el título del modelo se reduce a «FX-L1 v1» con la cabecera por debajo de este ancho (antes 56 rem, el umbral de Preferencias). */
const UMBRAL_TITULO_REM = 72;

const BASE = "/datos";
type Modo = "nav" | "medir" | "boceto";

const $ = <T extends HTMLElement>(id: string): T => document.getElementById(id) as T;
const fmt = (v: number, d = 3) => formatoEsCL(v, d);
const fmt2 = (v: number | null) => formatoEsCL(v, 2);

/** Falla de carga con el recurso y el motivo (D-6): «HTTP 404» + «scene-config-v1.json». */
class ErrorCarga extends Error {
  constructor(
    readonly motivo: string,
    readonly recurso: string,
  ) {
    super(`${motivo} · ${recurso}`);
  }
}

async function obtenerJson(url: string): Promise<any> {
  const recurso = url.split("/").pop() ?? url;
  let r: Response;
  try {
    r = await fetch(url);
  } catch (e) {
    throw new ErrorCarga(e instanceof Error ? e.message : "sin conexión", recurso);
  }
  if (!r.ok) throw new ErrorCarga(`HTTP ${r.status}`, recurso);
  try {
    return await r.json();
  } catch {
    throw new ErrorCarga("JSON no válido", recurso);
  }
}

export interface Parametros {
  linea: string;
  version: number;
  vista: string | null;
  pieza: string | null;
  georef: "fx" | "validada";
}

interface EstadoCmp {
  estado: "inactiva" | "activa" | "error" | "no-evaluada";
  /** Cómo se evaluó (vínculo o mismo CRS); vacío si es el mismo marco. */
  nota?: string;
  errores: string[];
  c: ComparacionC1 | null;
  verSinCambio: boolean;
  fila: string | null;
}

function almacenLocal(): Almacen | null {
  try {
    return typeof localStorage === "undefined" ? null : localStorage;
  } catch {
    return null;
  }
}

export class App {
  esc: Escena;
  nav: CadNav;
  cube: ViewCube;
  cache = new CacheLru<ModeloCargado>(3, (m) => liberar(m));
  modelo: ModeloCargado | null = null;
  cfg: SceneConfig | null = null;
  georef: any = null;
  // marcos de levantamiento (E24b): paquete, contexto del modelo cargado y coordenadas en que se muestran
  private paquete: Paquete = PAQUETE_SIN_MARCOS;
  private ctxGeo: ContextoGeo = contextoGeo({}, PAQUETE_SIN_MARCOS);
  private vista: MarcoEscena | null = null;
  private marcoElegido: string | null = null;
  private estadoPrevio: EstadoGeorref | null = null;
  private marcoPorVersion = new Map<number, string | null>();
  seleccion: string[] = [];
  modo: Modo = "nav";
  xray = false;
  panelesOcultos = false;
  presentacion = false;
  private panelesAntesDePresentar = false;
  versiones: number[] = [];
  itemsVersion: ItemVersion[] = [];
  // medición (múltiple: M1..Mn)
  medPuntos: Vec3[] = [];
  mediciones: Medicion[] = [];
  medActual: Medicion | null = null;
  medMensaje = "";
  // boceto
  boceto: Boceto | null = null;
  herramienta: "Ruta" | "Nota" = "Ruta";
  snapModo: ModoSnap = "Auto";
  plano: PlanoTrabajo = "A";
  restriccion: Restriccion = "ninguna";
  pendientePct: number | null = null;
  /** FIXTURE (C-11, ficha 7c): 110 mm es un valor de ejemplo del boceto, no un dato de ingeniería ni de un proyecto; sin fuente citada. */
  diametro = 110;
  ignorarFondo = false;
  cursorBoceto: Vec3 | null = null;
  cursorSnap = "";
  mensajeBoceto = "";
  // coloreo por atributo
  atributos: DefAtributo[] = [];
  atributoColor: string | null = null;
  clasif: Clasificacion | null = null;
  // comparación C1
  cmp: EstadoCmp = { estado: "inactiva", errores: [], c: null, verSinCambio: false, fila: null };
  // caja de sección
  corteActivo = false;
  corteCaja: Caja | null = null;
  cortePlanos: THREE.Plane[] = [];
  private corteTexto: Partial<Record<keyof Caja, string>> = {};
  private corteMensaje = "";
  // vistas del usuario
  vistasUsuario: VistaUsuario[] = [];
  private vistasAviso = "";
  private vistasMensaje = "";

  private ovResalte = new THREE.Group();
  private ovMedir = new THREE.Group();
  private ovBoceto = new THREE.Group();
  private ovCorte = new THREE.Group();
  private cursorEstado: Vec3 | null = null;
  private cargaId = 0;
  private cols: Record<string, THREE.Color>;
  private docks!: Docks;
  private estructura: PanelEstructura;
  private tabla!: PanelTabla;
  private leyenda: PanelLeyenda;
  private panelCorte: PanelCorte;
  shell!: Shell;
  private cinta!: Cinta;
  /** Comandos del registro aún sin implementación: no se dibujan (D6). Vacío desde T10 (la Tabla ya existe). */
  private readonly noImplementados = new Set<string>();
  private panelVistas: PanelVistas;
  /** Mensajes de la sesión (D-12): solo memoria. */
  readonly mensajes = new RegistroMensajes();
  private panelMensajes!: PanelMensajes;
  private contCorte = document.getElementById("corte") as HTMLElement;

  constructor(private params: Parametros) {
    const canvas = $<HTMLCanvasElement>("lienzo");
    this.cols = Object.fromEntries(
      ["escena-resalte", "escena-medicion", "escena-boceto-activo", "escena-boceto-ruta", "escena-nota", "escena-cursor-linea", "escena-snap-vertice", "escena-snap-eje", "escena-snap-cara", "escena-snap-plano", "escena-corte"].map((k) => [k, colorToken(k)]),
    );
    this.esc = new Escena(canvas);
    this.esc.overlay.add(this.ovResalte, this.ovMedir, this.ovBoceto, this.ovCorte);
    this.esc.alRender = () => this.posicionarRotulos();
    this.nav = new CadNav(this.esc, canvas);
    this.nav.hooks = {
      puntoBajoCursor: (ndc) => this.impactoEnNdc(ndc)?.punto ?? null,
      piezaBajoCursor: (ndc) => {
        const h = this.impactoEnNdc(ndc);
        return h ? this.bboxDeIds(h.ids) : null;
      },
      bboxModelo: () => this.modelo?.bbox ?? null,
      bboxSeleccion: () => (this.seleccion.length ? this.bboxDeIds(this.seleccion) : null),
      cambio: () => this.alCambiarCamara(),
    };
    this.cube = new ViewCube($("viewcube"), this.nav, this.esc);
    this.esc.alRedimensionar = () => this.nav.aplicar();

    reemplazar($("resultados"), mensajeEstado("info", TEXTO_RESULTADOS_VACIO, { id: "resultados-vacio" }));
    this.docks = new Docks({
      listas: { izq: $("tabs-izq"), der: $("tabs-der"), inf: $("tabs-inf") },
      cuerpos: { izq: $("panel-izq"), der: $("panel-der"), inf: $("dock-inf-cuerpo") },
      menus: { izq: $("menu-izq"), der: $("menu-der"), inf: $("menu-inf") },
      paneles: PANELES,
      iniciales: { izq: "capas", der: "propiedades", inf: "tabla" },
      anchoActual: (r) => this.shell.layout[r].ancho,
      fijarAncho: (r, px) => {
        this.shell.fijarAncho(r, px);
        this.esc.redimensionar();
      },
      alCambiar: () => {
        this.pintarDocksTitulo();
        this.sincronizarLeidos();
        this.pintarRieles();
      },
      alMover: (movidos) => this.shell.fijarPaneles(movidos),
      desborda: { inf: () => this.desbordaCabInfCompactando() },
    });
    this.panelMensajes = new PanelMensajes($("mensajes"), this.mensajes, (t) => this.copiarTexto(t), (t, e) => this.docks.etiquetar("mensajes", t, e), $("mensajes-vivo"));
    this.mensajes.alCambiar(() => this.sincronizarLeidos());
    // elegir una pestaña del dock inferior plegado lo abre (también la ya seleccionada)
    $("tabs-inf").addEventListener("click", () => {
      if (!this.shell.visibles().inf) this.alternarDock("inf");
    });
    this.tabla = new PanelTabla($("tabla"), (id) => this.seleccionar(this.expandirGrupo(id)));
    this.estructura = new PanelEstructura($("estructura"), (id) => this.seleccionar(this.expandirGrupo(id)));
    this.leyenda = new PanelLeyenda($("leyenda"), {
      alElegirAtributo: (k) => this.colorearPor(k),
      alComparar: () => void this.alternarComparacion(),
      alElegirFila: (id) => this.elegirFilaCmp(id),
      alVerSinCambio: (v) => {
        this.cmp.verSinCambio = v;
        this.pintarLeyenda();
      },
      alVerLado: (l) => this.verLado(l),
    });
    this.panelCorte = new PanelCorte(this.contCorte, {
      alAplicar: (t) => this.aplicarCorteTexto(t),
      alAjustar: () => this.ajustarCorteASeleccion(),
      alRestablecer: () => this.restablecerCorte(),
      alApagar: () => {
        this.apagarCorte();
        this.pintarCorte();
      },
    });
    this.panelVistas = new PanelVistas($("vistas"), {
      alVistaModelo: (k) => this.aplicarVistaPorClave(k),
      alGuardar: (n) => this.guardarVistaUsuario(n),
      alAplicar: (id) => this.aplicarVistaUsuario(id),
      alBorrar: (id) => this.borrarVistaUsuario(id),
      alVersion: (n) => void this.cargarVersion(n),
    });
    $("lienzo-contenedor").appendChild(el("div", { id: "aviso-presentacion", role: "status", hidden: true }, "Modo presentación · Esc para salir"));

    this.cinta = new Cinta($("cinta-tabs"), $("cinta-banda"), $("barra-cad"), { estado: (id) => this.estadoComando(id), ejecutar: (id) => this.ejecutar(id) }, () => this.esc.canvas.focus());
    this.shell = new Shell($("app"), almacenLocal(), () => this.alCambiarShell());
    if (this.shell.layoutInvalido) this.mensajes.registrar(CATALOGO.layoutInvalido());
    this.docks.aplicar(this.shell.layout.paneles); // D-16: los paneles movidos en la sesión anterior vuelven a su sitio
    this.nav.aplicar();
    this.conectarEventos(canvas);
    this.iniciarLineaComandos();
    this.pintarDocksTitulo();
    this.pintarDockInfCab();
    this.pintarRieles();
    this.pintarBarraEstado();
    this.pintarLeyenda();
  }

  // ------------------------------------------------------------------ carga
  async iniciar(): Promise<void> {
    try {
      await this.iniciarSinCaptura();
    } catch (e) {
      this.mostrarErrorCarga(e, this.params.version);
    }
  }

  private async iniciarSinCaptura(): Promise<void> {
    const v = await obtenerJson(`${BASE}/versiones.json`);
    this.versiones = v.versiones;
    const cfgs = await Promise.all(
      this.versiones.map(async (n) => {
        try {
          const r = await fetch(`${BASE}/scene-config-v${n}.json`);
          return r.ok ? await r.json() : null;
        } catch {
          return null;
        }
      }),
    );
    this.itemsVersion = this.versiones.map((n, i) => itemVersion(n, cfgs[i]));
    this.paquete = await cargarPaquete(BASE, (u) => fetch(u));
    await this.cargarMarcosPorVersion(cfgs);
    await this.cargarVersion(this.params.version, true);
    if (!this.modelo) return; // la carga falló: el estado de error ya se mostró
    if (this.params.vista) this.aplicarVistaPorClave(this.params.vista);
    if (this.params.pieza && this.modelo?.porId.has(this.params.pieza)) this.seleccionar(this.expandirGrupo(this.params.pieza));
  }

  /** Marco (o, sin marcos, id de georreferencia) de cada versión, para la guardia de la comparación C1. */
  private async cargarMarcosPorVersion(cfgs: (SceneConfig | null)[]): Promise<void> {
    const porArchivo = new Map<string, Promise<any>>();
    const leer = (archivo: string) => porArchivo.get(archivo) ?? porArchivo.set(archivo, obtenerJson(`${BASE}/${archivo}`).catch(() => null)).get(archivo)!;
    await Promise.all(
      this.versiones.map(async (n, i) => {
        const archivo = this.params.georef === "validada" ? "georef-validada.json" : cfgs[i]?.georeference;
        const geo = archivo ? await leer(archivo) : null;
        this.marcoPorVersion.set(n, geo ? marcoDeLado(geo, this.paquete) : null);
      }),
    );
  }

  private progreso(frac: number): void {
    $("carga").hidden = frac >= 1;
    $("carga-barra").style.width = `${Math.round(frac * 100)}%`;
    $("carga").setAttribute("aria-valuenow", String(Math.round(frac * 100)));
    $("carga-texto").textContent = `cargando modelo… ${Math.round(frac * 100)} %`;
  }

  async cargarVersion(n: number, primera = false): Promise<void> {
    const id = ++this.cargaId;
    const clave = `${this.params.linea}:v${n}`;
    try {
      let m = this.cache.get(clave);
      const cfg: SceneConfig = await obtenerJson(`${BASE}/scene-config-v${n}.json`);
      const georef = await obtenerJson(`${BASE}/${this.params.georef === "validada" ? "georef-validada.json" : cfg.georeference}`);
      if (id !== this.cargaId) return; // llegó otra carga más reciente
      this.georef = georef;
      if (!m) {
        this.progreso(0);
        m = await cargarModelo(BASE, cfg, this.marcoGeo(), (f) => this.progreso(f));
        this.cache.set(clave, m);
      } else {
        $("carga").hidden = true;
      }
      if (id !== this.cargaId) return;
      this.ocultarErrorCarga();
      this.montar(m, cfg, primera);
    } catch (e) {
      if (id !== this.cargaId) return;
      this.mostrarErrorCarga(e, n);
    }
  }

  private errorCarga = false;

  /** Estado de error centrado en el lienzo (D-6): ícono + «Error», título, detalle «línea vN · motivo · recurso», «Reintentar» y «Ver mensajes»; se registra en Mensajes. */
  private mostrarErrorCarga(e: unknown, n: number): void {
    const motivo = e instanceof ErrorCarga ? e.motivo : e instanceof Error ? e.message : String(e);
    const recurso = e instanceof ErrorCarga ? e.recurso : "";
    const detalle = [motivo, recurso].filter(Boolean).join(" · ");
    this.errorCarga = true;
    this.pintarPropiedades(); // R-11: sin modelo, Propiedades dice «Sin modelo cargado.»
    $("carga").hidden = true;
    const reintentar = el("button", { type: "button", id: "carga-reintentar" }, "Reintentar");
    reintentar.addEventListener("click", () => {
      this.ocultarErrorCarga();
      void this.iniciar();
    });
    const ver = el("button", { type: "button", id: "carga-ver-mensajes" }, "Ver mensajes");
    ver.addEventListener("click", () => this.abrirPanel("mensajes"));
    const caja = $("carga-error");
    reemplazar(
      caja,
      el(
        "div",
        { class: "carga-tarjeta", role: "alert" },
        insignia("error"),
        el("p", { class: "carga-titulo" }, "No se pudo cargar el modelo"),
        el("p", { class: "carga-detalle", id: "carga-detalle" }, `${this.params.linea} v${n} · ${detalle}`),
        el("div", { class: "fila" }, reintentar, ver),
      ),
    );
    caja.hidden = false;
    // el role=alert ya anuncia el error: no se repite en la región aria-live de Mensajes
    this.mensajes.registrar({ ...CATALOGO.cargaError(this.params.linea, n, detalle), anunciar: false });
    this.pintarBarraEstado();
  }

  private ocultarErrorCarga(): void {
    this.errorCarga = false;
    const caja = $("carga-error");
    caja.hidden = true;
    caja.replaceChildren();
  }

  private marcoGeo(): Marco {
    const o = this.georef.origen;
    return { e0_m: o.e_m, n0_m: o.n_m, h0_m: o.el_m, rotacion_deg: this.georef.rotacion_deg, factor_escala: this.georef.factor_escala };
  }

  private montar(m: ModeloCargado, cfg: SceneConfig, primera: boolean): void {
    if (this.modelo) {
      // el modelo saliente queda en el caché: se devuelve a su estado base (sin coloreo ni planos de corte)
      quitarColoreo(this.modelo);
      this.asignarPlanos(this.modelo, null);
      for (const c of this.modelo.capas.values()) this.esc.raiz.remove(c.mesh);
    }
    this.modelo = m;
    this.cfg = cfg;
    this.prepararMarco(m);
    this.params.version = cfg.version;
    for (const c of m.capas.values()) this.esc.raiz.add(c.mesh);
    this.corteActivo = false;
    this.corteCaja = null;
    this.cortePlanos = [];
    this.corteMensaje = "";
    this.vaciarGrupo(this.ovCorte);
    this.corteTexto = this.textoDeCaja(cajaDeBBox(m.bbox, this.vista!));
    this.aplicarXray();
    this.estructura.mostrar(m.elementos, cfg.capas);
    this.tabla.mostrar(m.elementos);
    this.seleccionar([]);
    this.limpiarMedicion();
    this.boceto = new Boceto(`jej.boceto.${cfg.linea}`);
    this.redibujarBoceto();
    const lectura = leerVistas(almacenLocal(), cfg.linea);
    this.vistasUsuario = lectura.vistas;
    this.vistasAviso = lectura.aviso;
    this.vistasMensaje = "";
    this.atributos = this.atributosEnVista(m.elementos);
    if (this.atributoColor && !this.atributos.some((a) => a.clave === this.atributoColor)) this.atributoColor = null;
    this.pintarTitulo();
    this.pintarVersiones();
    this.pintarCapas();
    this.pintarCorte();
    this.pintarVistas();
    this.pintarBoceto();
    this.pintarMedicion();
    this.pintarBarraEstado();
    this.aplicarColorActual();
    if (primera) this.nav.encuadrar(m.bbox);
    this.mensajes.registrar(CATALOGO.cargaOk(cfg.linea, cfg.version, m.elementos.length));
    this.registrarMensajesGeo();
    this.actualizarUrl();
    this.esc.pedirRender();
  }

  // ------------------------------------------------------------------ marcos (E24b)
  private prepararMarco(m: ModeloCargado): void {
    this.ctxGeo = contextoGeo(this.georef ?? {}, this.paquete);
    const marco = marcoDeVista(this.ctxGeo, m.marco.marco);
    const vista = marco ? new MarcoEscena(marco, m.marco.centroMm) : m.marco;
    // si cambian las coordenadas mostradas, lo que estaba pendiente de copia ya no corresponde
    if (this.vista && JSON.stringify(this.vista.marco) !== JSON.stringify(vista.marco)) {
      this.cursorEstado = null;
      this.coordCopia = null;
      this.segmentos.copiar?.setAttribute("aria-disabled", "true");
    }
    this.vista = vista;
    ($("entrada-num") as HTMLInputElement).placeholder = `Boceto (D): ${ayudaEntrada(this.modoCoord())}`;
    this.marcoElegido = this.ctxGeo.marco?.id ?? null;
    this.cerrarPopoverGeo(false);
  }

  private registrarMensajesGeo(): void {
    const { estado, avisos, errores } = this.ctxGeo;
    for (const t of errores) this.mensajes.registrar(CATALOGO.georefError(t));
    for (const t of avisos) this.mensajes.registrar(CATALOGO.georef(t));
    const bajada = this.estadoPrevio ? mensajeBajada(this.estadoPrevio, estado) : null;
    if (bajada) this.mensajes.registrar(CATALOGO.georef(bajada));
    this.estadoPrevio = estado;
    const carga = mensajeCarga(estado);
    if (carga) this.mensajes.registrar(CATALOGO.georef(carga));
  }

  private modoCoord(): ModoCoord {
    return modoCoordenadas(this.ctxGeo.estado);
  }

  /** (E, N, EL) del marco del modelo → coordenadas que se muestran. Lo guardado y lo interno siguen en el modelo. */
  private aVista(u: Vec3): Vec3 {
    const v = this.vista;
    return !v || !this.modelo || v === this.modelo.marco ? u : v.worldAProyectado(this.modelo.marco.proyectadoAWorld(u));
  }

  private deVista(u: Vec3): Vec3 {
    const v = this.vista;
    return !v || !this.modelo || v === this.modelo.marco ? u : this.modelo.marco.worldAProyectado(v.proyectadoAWorld(u));
  }

  private vistaMedicion() {
    return { modo: this.modoCoord(), aVista: (p: Vec3) => this.aVista(p) };
  }

  private elementoEnVista(e: ElementoModelo): ElementoModelo {
    return !this.modelo || this.vista === this.modelo.marco ? e : enOtrasCoordenadas(e, (p) => this.aVista(p));
  }

  private atributosEnVista(elementos: readonly ElementoModelo[]): DefAtributo[] {
    const modo = this.modoCoord();
    return atributosDisponibles(elementos).map((a) => {
      if (a.clave !== "cota_eje_m" || modo === "validado") return a;
      return { ...a, etiqueta: modo === "local" ? "Cota z local del eje (punto medio) o del punto" : "Cota EL del eje (punto medio) o del punto (sin validar)" };
    });
  }

  // ------------------------------------------------------------------ utilidades
  private rayo(ndc: THREE.Vector2): THREE.Raycaster {
    const rc = new THREE.Raycaster();
    rc.setFromCamera(ndc, this.esc.camara);
    return rc;
  }

  private ndcDe(cx: number, cy: number): THREE.Vector2 {
    const r = this.esc.canvas.getBoundingClientRect();
    return new THREE.Vector2(((cx - r.left) / r.width) * 2 - 1, -(((cy - r.top) / r.height) * 2 - 1));
  }

  /** Con la caja de sección activa, el picking ignora lo que queda fuera del corte (D7). */
  private filtroCorte(): ((p: THREE.Vector3) => boolean) | null {
    const planos = this.cortePlanos;
    return planos.length ? (p) => dentroDeCaja(planos, p) : null;
  }

  private impactoEnNdc(ndc: THREE.Vector2) {
    return this.modelo ? pickear(this.modelo, this.rayo(ndc), new Set(), this.filtroCorte()) : null;
  }

  private expandirGrupo(id: string): string[] {
    const el = this.modelo?.porId.get(id);
    const grupo = el?.grupo ? (this.modelo!.grupos.get(el.grupo) ?? []) : [];
    return [id, ...grupo.filter((x) => x !== id)]; // la pieza pedida primero
  }

  bboxDeIds(ids: readonly string[]): BBox | null {
    if (!this.modelo) return null;
    const set = new Set(ids);
    const pts: V3[] = [];
    for (const c of this.modelo.capas.values()) {
      const pos = c.mesh.geometry.getAttribute("position");
      const idx = c.mesh.geometry.getIndex()!;
      for (const r of c.rangos) {
        if (!set.has(r.jej_id)) continue;
        for (let t = r.ini * 3; t < (r.ini + r.n) * 3; t++) {
          const i = idx.getX(t);
          pts.push([pos.getX(i), pos.getY(i), pos.getZ(i)]);
        }
      }
    }
    return pts.length ? bboxDe(pts) : null;
  }

  private aProyectado(w: THREE.Vector3): Vec3 {
    return this.modelo!.marco.worldAProyectado([w.x, w.y, w.z]);
  }

  private aWorld(u: Vec3): THREE.Vector3 {
    return new THREE.Vector3(...this.modelo!.marco.proyectadoAWorld(u));
  }

  /** world → píxeles de cliente (para pruebas y para comparar con el ratón). */
  aPantalla(u: Vec3): { x: number; y: number } {
    const v = this.aWorld(u).project(this.esc.camara);
    const r = this.esc.canvas.getBoundingClientRect();
    return { x: r.left + (v.x * 0.5 + 0.5) * r.width, y: r.top + (-v.y * 0.5 + 0.5) * r.height };
  }

  private vaciarGrupo(g: THREE.Group): void {
    for (const o of [...g.children]) {
      g.remove(o);
      const m = o as THREE.Mesh;
      m.geometry?.dispose();
      (m.material as THREE.Material | undefined)?.dispose?.();
    }
  }

  // ------------------------------------------------------------------ eventos
  private conectarEventos(canvas: HTMLCanvasElement): void {
    let bajada: { x: number; y: number; t: number; boton: number } | null = null;
    canvas.addEventListener("pointerdown", (e) => {
      bajada = { x: e.clientX, y: e.clientY, t: performance.now(), boton: e.button };
    });
    canvas.addEventListener("pointerup", (e) => {
      if (!bajada || bajada.boton !== 0 || e.shiftKey || e.ctrlKey) return;
      if (Math.hypot(e.clientX - bajada.x, e.clientY - bajada.y) <= 4) this.alClic(e);
      bajada = null;
    });
    let pendiente = false;
    canvas.addEventListener("pointermove", (e) => {
      if (pendiente) return;
      pendiente = true;
      requestAnimationFrame(() => {
        pendiente = false;
        this.alMoverCursor(e);
      });
    });
    window.addEventListener("keydown", (e) => this.alTecla(e));
  }

  private barraPendiente = false;

  /** La cámara también cambia dentro del ResizeObserver del lienzo: la barra (observada) se repinta en el frame siguiente. */
  private alCambiarCamara(): void {
    this.cube?.actualizar();
    if (this.barraPendiente) return;
    this.barraPendiente = true;
    requestAnimationFrame(() => {
      this.barraPendiente = false;
      this.pintarBarraEstado();
    });
  }

  private alMoverCursor(e: PointerEvent): void {
    if (!this.modelo) return;
    // La barra de estado muestra el punto con snap (vértice > eje > cara), como un CAD: sobre un vértice es exacto.
    const s = this.snapEn(e);
    this.cursorEstado = s ? this.aProyectado(s.punto) : null;
    this.pintarBarraEstado();
    if (this.modo === "boceto") this.previsualizarBoceto(e);
  }

  private alClic(e: PointerEvent): void {
    if (!this.modelo) return;
    if (this.modo === "nav") {
      const h = this.impactoEnNdc(this.ndcDe(e.clientX, e.clientY));
      this.seleccionar(h ? h.ids : []);
    } else if (this.modo === "medir") {
      this.clicMedir(e);
    } else {
      this.clicBoceto(e);
    }
  }

  private alTecla(e: KeyboardEvent): void {
    const t = e.target as HTMLElement;
    const enCampo = t && ["INPUT", "SELECT", "TEXTAREA"].includes(t.tagName);
    if (enCampo) {
      if (e.key === "Escape") (t as HTMLInputElement).blur();
      return;
    }
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    // D5 (v3 T12): los atajos de una tecla solo valen con el foco en el lienzo, para no dispararse al escribir o al operar un control.
    // Escape es la excepción: siempre cancela (y saca de la presentación) aunque el foco esté en otra región.
    if (e.key !== "Escape" && t !== this.esc.canvas) return;
    // El registro único de comandos decide qué tecla vale en cada modo (y en presentación); aquí solo se despacha.
    const c = comandoDeTecla(normalizarTecla(e.key), this.modo, this.presentacion);
    if (!c) return;
    if (c.requiereModelo && !this.modelo) return; // R-10 (7e): atajo de un comando no disponible: no hace nada
    if (c.modos?.length === 1 && c.modos[0] === "boceto" && !this.boceto) return;
    this.ejecutar(c.id);
    e.preventDefault();
  }

  /** Ejecuta un comando del registro (cinta, teclado y ayuda llaman a este único punto). */
  ejecutar(id: string): void {
    const b = this.boceto;
    const boceto = (fn: () => void) => {
      if (this.modo !== "boceto" || !b) return;
      fn();
      this.redibujarBoceto();
      this.pintarBoceto();
      this.pintarBarraCad(); // D-14: herramienta y plano se ven solo en la cinta
    };
    switch (id) {
      case "zoom-ext": this.zoomExtension(); break;
      case "enfocar": this.enfocarSeleccion(); break;
      case "vista-planta": this.nav.preset("1"); break;
      case "vista-frontal": this.nav.preset("2"); break;
      case "vista-lateral": this.nav.preset("3"); break;
      case "vista-iso": this.nav.preset("0"); break;
      case "proyeccion": this.nav.alternarProyeccion(); this.pintarBarraCad(); break;
      case "medir": this.fijarModo(this.modo === "medir" ? "nav" : "medir"); break;
      case "boceto": this.fijarModo(this.modo === "boceto" ? "nav" : "boceto"); break;
      case "xray": this.xray = !this.xray; this.aplicarXray(); this.pintarBarraCad(); this.pintarBarraEstado(); break;
      case "modo-lienzo": this.alternarPaneles(); break;
      case "presentacion": this.alternarPresentacion(); break;
      case "ayuda": this.alternarAyuda(); break;
      case "dock-izq": this.alternarDock("izq"); break;
      case "dock-der": this.alternarDock("der"); break;
      case "dock-inf": this.alternarDock("inf"); break;
      case "restablecer-diseno": this.docks.restablecer(); this.shell.restablecer(); /* primero los docks (guardan al mover), luego el shell borra lo guardado */ this.panelesOcultos = false; delete $("app").dataset.paneles; this.esc.redimensionar(); this.pintarBarraEstado(); this.pintarBarraCad(); break;
      case "esc":
        if (this.modo === "boceto") {
          boceto(() => b!.cancelar());
        } else {
          if (this.presentacion) this.alternarPresentacion();
          else if (this.modo === "medir") this.limpiarMedicion();
          else this.seleccionar([]);
          this.cerrarAyuda();
        }
        break;
      case "plano-a": case "plano-h": case "plano-v": boceto(() => (this.plano = id.slice(-1).toUpperCase() as PlanoTrabajo)); break;
      case "rest-e": case "rest-n": case "rest-z": {
        const r = id.slice(-1).toUpperCase() as Restriccion;
        boceto(() => (this.restriccion = this.restriccion === r ? "ninguna" : r));
        break;
      }
      case "rest-orto": boceto(() => (this.restriccion = this.restriccion === "orto" ? "ninguna" : "orto")); break;
      case "rest-perp": boceto(() => (this.restriccion = this.restriccion === "perp" ? "ninguna" : "perp")); break;
      case "bo-entrada": ($("entrada-num") as HTMLInputElement | null)?.focus(); break;
      case "bo-deshacer": boceto(() => b!.retroceder()); break;
      case "bo-cerrar": boceto(() => b!.cerrar()); break;
      case "bo-exportar": if (this.modo === "boceto") this.descargarBoceto(); break;
      case "bo-limpiar": boceto(() => b!.limpiar()); break;
      case "herr-ruta": case "herr-nota": boceto(() => (this.herramienta = id === "herr-ruta" ? "Ruta" : "Nota")); break;
      case "snap-ciclo": boceto(() => (this.snapModo = ({ Auto: "Eje", Eje: "Superficie", Superficie: "Auto" } as Record<string, ModoSnap>)[this.snapModo] ?? "Auto")); break;
      case "abrir-arbol": this.abrirPanel("estructura"); break;
      case "abrir-capas": this.abrirPanel("capas"); break;
      case "abrir-vistas": this.abrirPanel("vistas"); break;
      case "abrir-propiedades": this.abrirPanel("propiedades"); break;
      case "abrir-leyenda": this.abrirPanel("leyenda"); break;
      case "abrir-tabla": this.abrirPanel("tabla"); break;
      case "guardar-vista": this.abrirPanel("vistas"); document.getElementById("vista-nombre")?.focus(); break;
      case "corte-alternar":
        if (this.corteActivo) this.apagarCorte();
        else if (this.modelo) this.activarCorte(cajaDeBBox(this.modelo.bbox, this.vista!));
        this.pintarCorte();
        break;
      case "corte-ajustar": this.ajustarCorteASeleccion(); break;
      case "corte-restablecer": this.restablecerCorte(); break;
      case "corte-editar": this.abrirPanel("corte"); document.getElementById("corte-e_min_m")?.focus(); break;
      case "med-copiar": void this.copiarMediciones(); break;
      case "med-borrar": this.limpiarMedicion(); break;
      case "comparar": void this.alternarComparacion(); break;
      case "cmp-ver-a": this.verLado("A"); break;
      case "cmp-ver-b": this.verLado("B"); break;
      default: break;
    }
  }

  /** Pestañas de los rieles (D-3): se reconstruyen solo si cambia el conjunto; un clic abre el panel (en «uno» intercambia docks; en «hojas» abre la hoja). */
  private pintarRieles(): void {
    if (!this.shell || !this.docks) return;
    for (const r of ["izq", "der"] as const) {
      const riel = $(`riel-${r}`);
      const items = this.docks.tabs[r].etiquetas();
      const firma = items.map((i) => `${i.id}:${i.etiqueta}`).join("|");
      if (riel.dataset.firma !== firma) {
        riel.dataset.firma = firma;
        reemplazar(
          riel,
          ...items.map((i) => {
            const b = el("button", { type: "button", class: "riel-tab", "data-riel-tab": i.id }, i.etiqueta);
            b.addEventListener("click", () => this.abrirPanel(i.id));
            return b;
          }),
        );
      }
      const actual = this.docks.tabs[r].actual;
      for (const b of riel.querySelectorAll<HTMLElement>("button.riel-tab")) {
        if (b.dataset.rielTab === actual) b.setAttribute("aria-current", "true");
        else b.removeAttribute("aria-current");
      }
      this.ajustarRiel(riel);
      if (!this.rielesObservados && typeof ResizeObserver !== "undefined") {
        const ro = new ResizeObserver(() => {
          for (const x of ["izq", "der"] as const) this.ajustarRiel($(`riel-${x}`));
        });
        ro.observe($("riel-izq"));
        ro.observe($("riel-der"));
        // el zoom del navegador o el cambio del tamaño de letra cambian el alto de las pestañas sin cambiar el del riel: también al redimensionar la ventana
        window.addEventListener("resize", () => {
          for (const x of ["izq", "der"] as const) this.ajustarRiel($(`riel-${x}`));
        });
        this.rielesObservados = true;
      }
    }
  }

  private rielesObservados = false;

  /** C-6: si las pestañas verticales no caben en el alto del riel (con >= 8 px entre ellas), las últimas (salvo la activa) pasan al menú «⋯» del riel. */
  private ajustarRiel(riel: HTMLElement): void {
    riel.querySelector("button.riel-mas")?.remove(); // el «⋯» solo existe mientras hay pestañas que no caben
    const tabs = [...riel.querySelectorAll<HTMLElement>("button.riel-tab")];
    for (const b of tabs) b.hidden = false;
    if (riel.hidden || riel.clientHeight === 0) return;
    // R-2 (7d): se mide el rect del TEXTO (Range), no solo el del botón: debe quedar dentro de su botón y del riel (menos su relleno) y a >= 8 px del texto vecino;
    // el último elemento visible (botón o «⋯») también debe terminar dentro del riel. scrollHeight no cuenta el relleno inferior de una columna flex.
    const rectTexto = (b: HTMLElement): DOMRect | null => {
      if (!(b.textContent || "").trim()) return null;
      const rg = document.createRange();
      rg.selectNodeContents(b);
      return rg.getBoundingClientRect();
    };
    const cabe = () => {
      const rr = riel.getBoundingClientRect();
      const cs = getComputedStyle(riel);
      const tope = rr.top + (parseFloat(cs.paddingTop) || 0) - 0.5;
      const fondo = rr.bottom - (parseFloat(cs.paddingBottom) || 0) + 0.5;
      const visibles = [...riel.querySelectorAll<HTMLElement>("button")].filter((b) => !b.hidden);
      let prev: DOMRect | null = null;
      for (const b of visibles) {
        const bx = b.getBoundingClientRect();
        if (bx.top < tope || bx.bottom > fondo) return false;
        const t = rectTexto(b);
        if (!t) continue;
        if (t.top < bx.top - 0.5 || t.bottom > bx.bottom + 0.5 || t.top < tope || t.bottom > fondo) return false;
        if (prev && t.top - prev.bottom < 7.99) return false;
        prev = t;
      }
      return true;
    };
    if (cabe()) return;
    const r = riel.id === "riel-izq" ? "izq" : "der";
    const mas = el("button", { type: "button", class: "riel-tab riel-mas", "aria-label": "Más paneles", "aria-haspopup": "menu", "aria-expanded": "false" }, icono("mas"));
    mas.addEventListener("click", () => {
      const ocultos = this.docks.tabs[r].etiquetas().filter((i) => riel.querySelector<HTMLElement>(`button[data-riel-tab="${i.id}"]`)?.hidden);
      abrirMenu(mas, `Más paneles ${r === "izq" ? "izquierdos" : "derechos"}`, ocultos.map((i) => ({ etiqueta: i.etiqueta, accion: () => this.abrirPanel(i.id) })), `menu-riel-${r}`);
    });
    riel.append(mas);
    const actualId = riel.querySelector<HTMLElement>("button.riel-tab[aria-current='true']");
    // primero las que no son la activa, de atrás hacia delante; solo si ni así cabe (raíz muy grande) se oculta también la activa y queda solo el «⋯»
    const orden = [...tabs].reverse().sort((a, b) => Number(a.getAttribute("aria-current") === "true") - Number(b.getAttribute("aria-current") === "true"));
    for (const b of orden) {
      if (cabe()) break;
      b.hidden = true;
    }
    // si la pestaña activa quedó dentro del «⋯», este lleva la barra de activo (3 px) y la nombra
    if (actualId?.hidden) {
      mas.setAttribute("aria-label", `Más paneles (activo: ${actualId.textContent})`);
      mas.setAttribute("aria-current", "true");
    }
  }

  /** Los errores y advertencias dejan de ser «sin leer» cuando la pestaña Mensajes está a la vista. */
  private sincronizarLeidos(): void {
    if (!this.shell || !this.docks) return;
    if (this.panelActivoDe("mensajes") === "mensajes" && this.shell.visibles().inf) this.mensajes.marcarLeidos();
  }

  /** Copia texto y lo registra en Mensajes (éxito o fallo); devuelve si se copió. */
  private async copiarTexto(t: string): Promise<boolean> {
    const ok = await copiarAlPortapapeles(t);
    this.mensajes.registrar(ok ? CATALOGO.copiado() : CATALOGO.copiaError());
    return ok;
  }

  /** Abre un dock lateral (saliendo del modo lienzo si hace falta) y elige su pestaña, dejando el foco en ella. */
  private abrirPanel(id: string): void {
    const region = this.docks.ubicacion(id);
    if (!region) return;
    if (this.panelesOcultos && region !== "inf") this.alternarPaneles();
    this.shell.alternarDock(region, true);
    this.esc.redimensionar();
    this.docks.seleccionar(id, true);
  }

  /** Selecciona un panel en su dock sin abrir el dock ni mover el foco (p. ej. al cambiar de modo). */
  private mostrarPanel(id: string): void {
    this.docks.seleccionar(id);
  }

  private panelActivoDe(id: string): string {
    const r = this.docks.ubicacion(id);
    return r ? this.docks.tabs[r].actual : "";
  }

  // ------------------------------------------------------------------ acciones
  zoomExtension(): void {
    if (this.modelo) this.nav.encuadrar(this.modelo.bbox);
  }

  enfocarSeleccion(): void {
    const b = this.seleccion.length ? this.bboxDeIds(this.seleccion) : null;
    if (b) this.nav.encuadrar(b);
  }

  fijarModo(m: Modo): void {
    const antes = this.modo;
    this.modo = m;
    if (m !== "medir") this.limpiarMedicion();
    if (m !== "boceto") {
      this.boceto?.cancelar();
      this.cursorBoceto = null;
    }
    // el panel derecho sigue al modo: medir → Medición, boceto → Boceto; al salir vuelve a Propiedades
    if (m === "medir") this.mostrarPanel("medicion");
    else if (m === "boceto") this.mostrarPanel("boceto");
    else if (antes !== "nav" && this.panelActivoDe("propiedades") === (antes === "medir" ? "medicion" : "boceto")) this.mostrarPanel("propiedades");
    if (m === "boceto") this.cinta.seleccionar("boceto"); // D activa su pestaña de la cinta
    this.pintarLineaComandos();
    this.redibujarBoceto();
    this.pintarBarraCad();
    this.pintarMedicion();
    this.pintarBoceto();
    this.pintarBarraEstado();
  }

  alternarPaneles(): void {
    this.panelesOcultos = !this.panelesOcultos;
    this.shell.fijarLienzo(this.panelesOcultos);
    if (this.panelesOcultos) document.getElementById("app")!.dataset.paneles = "ocultos";
    else delete document.getElementById("app")!.dataset.paneles;
    this.pintarBarraEstado();
    this.esc.redimensionar();
    this.pintarBarraCad();
  }

  /** Modo presentación: oculta paneles, cabecera y cinta; la barra de estado (insignia de georreferencia) sigue visible. Esc sale. */
  alternarPresentacion(): void {
    const app = $("app");
    this.presentacion = !this.presentacion;
    if (this.presentacion) {
      if (this.modo !== "nav") this.fijarModo("nav");
      this.cerrarAyuda();
      app.dataset.presentacion = "true";
    } else {
      delete app.dataset.presentacion;
    }
    this.shell.fijarPresentacion(this.presentacion);
    $("aviso-presentacion").hidden = !this.presentacion;
    this.pintarBarraEstado();
    this.pintarBarraCad();
    this.esc.redimensionar();
    this.esc.canvas.focus();
  }

  /** Se invoca cada vez que el shell cambia la disposición: refresca los botones de dock del título. */
  private alCambiarShell(): void {
    if (this.shell && this.cinta) this.cinta.plegar(this.shell.lienzo);
    this.sincronizarLeidos();
    this.pintarRieles();
    this.pintarDocksTitulo();
    this.pintarDockInfCab();
  }

  /** Abre o pliega un dock; si está activo el modo lienzo, primero lo deja. */
  alternarDock(region: "izq" | "der" | "inf"): void {
    if (this.panelesOcultos && region !== "inf") this.alternarPaneles();
    this.shell.alternarDock(region);
    this.esc.redimensionar();
  }

  /** Botón del dock inferior que lo abre o pliega (junto a las pestañas y al «⋯»); el listener, el nombre accesible, el tooltip y el observador se añaden una vez y después solo se actualiza su estado. */
  private pintarDockInfCab(): void {
    if (!this.shell) return;
    const abierto = this.shell.visibles().inf;
    const b = $("dock-inf-alternar");
    if (!b.dataset.listo) {
      b.dataset.listo = "1";
      b.setAttribute("aria-label", "Panel inferior"); // fijo: con la cabecera compacta el texto visible se oculta
      adjuntarTooltip(b, "Panel inferior");
      b.addEventListener("click", () => this.ejecutar("dock-inf"));
      this.observarCabInf();
    }
    b.setAttribute("aria-expanded", String(abierto));
    reemplazar(b, icono(abierto ? "abajo" : "arriba"), el("span", { class: "alternar-texto" }, "Panel inferior"));
  }

  /** 7f T1b: true si algún hijo visible de la cabecera del dock inferior queda fuera de su caja útil o con el contenido cortado, o si `#entrada-num` mide menos de 4 rem. */
  private desbordaCabInf(): boolean {
    const cab = document.getElementById("dock-inf-cab");
    if (!cab) return false;
    const limite = cab.getBoundingClientRect().right - (parseFloat(getComputedStyle(cab).paddingRight) || 0) + 0.5;
    const rem = parseFloat(getComputedStyle(document.documentElement).fontSize) || 16;
    const campo = document.getElementById("entrada-num");
    if (campo && campo.getClientRects().length > 0 && campo.getBoundingClientRect().width < 4 * rem) return true; // el campo Comando conserva >= 4 rem (prevalece sobre la holgura geométrica)
    return [...cab.children].some((h) => {
      const e = h as HTMLElement;
      if (e.getClientRects().length === 0) return false;
      return e.getBoundingClientRect().right > limite || e.scrollWidth > e.clientWidth + 1;
    });
  }

  /** Predicado que usa `Pestanas.ajustar` (que parte con todas las pestañas visibles): el primer paso, compactar «Panel inferior», se decide antes de ocultar pestañas. */
  private desbordaCabInfCompactando(): boolean {
    const cab = document.getElementById("dock-inf-cab");
    if (cab) {
      // con todas las pestañas visibles empieza una pasada de `ajustar`: se decide de nuevo (nunca queda una compactación vieja)
      if (!document.querySelector("#tabs-inf button.pestana[hidden]")) cab.removeAttribute("data-compacto");
      if (!cab.hasAttribute("data-compacto") && this.desbordaCabInf()) cab.dataset.compacto = "";
    }
    return this.desbordaCabInf();
  }

  /**
   * Degradación de la cabecera del dock inferior (orden normativo): 1) «Panel inferior» pasa a solo ícono (`data-compacto`); 2) las pestañas no activas
   * pasan al «⋯» desde el final (las de error, las últimas); 3) la pestaña activa y el campo Comando no se degradan.
   * Límite: por debajo de «activa + Comando + ⋯ + ícono» no se garantiza nada.
   */
  private ajustarCabInf(): void {
    const cab = document.getElementById("dock-inf-cab");
    if (!cab || !this.docks) return;
    cab.removeAttribute("data-compacto");
    this.docks.tabs.inf.ajustar(); // parte con todas las pestañas visibles; el predicado compacta primero y luego pide ocultar
  }

  /** Observa la cabecera; recalcula solo si cambia el ancho, la raíz tipográfica, las etiquetas o la pestaña activa (evita bucles) y difiere a un frame (sin «ResizeObserver loop»). */
  private observarCabInf(): void {
    if (typeof ResizeObserver === "undefined") return;
    let clave = "";
    let pendiente = false;
    const evaluar = () => {
      pendiente = false;
      const cab = document.getElementById("dock-inf-cab");
      if (!cab || !this.docks) return;
      const k = `${cab.clientWidth}|${getComputedStyle(document.documentElement).fontSize}|${this.docks.tabs.inf.etiquetas().map((x) => x.etiqueta).join("/")}|${this.docks.tabs.inf.actual}`;
      if (k === clave) return;
      clave = k;
      this.ajustarCabInf();
    };
    const ro = new ResizeObserver(() => {
      if (pendiente) return;
      pendiente = true;
      requestAnimationFrame(evaluar);
    });
    for (const id of ["dock-inf-cab", "tabs-inf", "dock-inf-alternar"]) ro.observe($(id));
    pendiente = true;
    requestAnimationFrame(evaluar);
  }

  /** Botones del título que abren o pliegan los docks (alternables: aria-pressed); se crean una vez y solo se actualiza su estado. */
  private pintarDocksTitulo(): void {
    if (!this.shell) return;
    const v = this.shell.visibles();
    const estado = { "dock-izq": v.izq, "dock-inf": v.inf, "dock-der": v.der };
    const cont = $("titulo-docks");
    if (!cont.children.length) {
      reemplazar(
        cont,
        ...(["dock-izq", "dock-inf", "dock-der"] as const).map((id) => {
          const c = comando(id);
          const b = el("button", { type: "button", "data-cmd": id, "aria-label": c.etiqueta, class: "btn-icono" }, icono(c.icono));
          b.addEventListener("click", () => this.ejecutar(id));
          return b;
        }),
      );
    }
    for (const b of cont.querySelectorAll<HTMLButtonElement>("button")) b.setAttribute("aria-pressed", String(estado[b.dataset.cmd as keyof typeof estado]));
  }
  private alternarAyuda(): void {
    const a = $("ayuda");
    a.hidden = !a.hidden;
    if (a.hidden) return;
    const l = lineasAyuda();
    const teclas = (xs: Array<{ tecla: string; texto: string }>) => xs.flatMap((x, i) => [i ? " · " : "", el("b", {}, x.tecla), ` ${x.texto}`]);
    const cerrar = el("button", { type: "button", id: "cerrar-ayuda" }, "Cerrar");
    cerrar.addEventListener("click", () => this.cerrarAyuda());
    reemplazar(
      a,
      el("h2", {}, "Ayuda: atajos del visor"),
      el("p", {}, "Los atajos de una tecla funcionan con el foco en el lienzo (clic en él o Tab hasta «Escena 3D»); Esc cancela desde cualquier lugar."),
      el("p", {}, "Rueda: zoom hacia el cursor · Botón central: desplazar · Shift+central: orbitar · Izquierdo: orbitar · Shift/Ctrl+izquierdo o derecho: desplazar · Doble clic en pieza: enfocar · Doble clic central: zoom extensión."),
      el("p", {}, ...teclas(l.general)),
      el("p", {}, "En modo boceto: ", ...teclas(l.boceto)),
      el("p", {}, "Entrada numérica: ", el("code", {}, "3.5"), " largo · ", el("code", {}, "-1%"), " pendiente · ", el("code", {}, "EL 99.9"), " cota · ", el("code", {}, this.modoCoord() === "local" ? "dx dy dz" : "dE dN dZ"), " incremento · ", el("code", {}, this.modoCoord() === "local" ? "@x y z" : "E N EL"), " absoluto."),
      el("p", {}, "Paneles: en cada panel, las flechas ←/→ cambian de pestaña. Estructura: ↑/↓ recorren el árbol, →/← abren y cierran, Enter selecciona."),
      cerrar,
    );
  }
  private cerrarAyuda(): void {
    $("ayuda").hidden = true;
  }

  aplicarXray(): void {
    if (!this.modelo || !this.cfg) return;
    const cfgCapas = new Map(this.cfg.capas.map((c) => [c.k, c]));
    for (const [capa, c] of this.modelo.capas) {
      const mat = c.mesh.material as THREE.MeshStandardMaterial;
      const base = cfgCapas.get(capa)?.opacidad ?? 1;
      mat.opacity = this.xray ? Math.min(base, 0.3) : base;
      mat.transparent = this.xray || base < 1;
      mat.depthWrite = !this.xray;
      mat.needsUpdate = true;
    }
    this.esc.pedirRender();
  }

  aplicarVistaPorClave(k: string): void {
    const v = this.cfg?.vistas.find((x) => x.k === k);
    if (!v || !this.modelo) return;
    const m = this.modelo.marco;
    this.nav.aplicarVista(m.proyectadoAWorld(v.pos) as unknown as V3, m.proyectadoAWorld(v.mira) as unknown as V3, v.proyeccion === "ortografica");
    this.pintarBarraCad();
    this.actualizarUrl(k);
  }

  seleccionar(ids: string[]): void {
    this.seleccion = ids;
    this.reconstruirResalte();
    this.pintarPropiedades();
    this.panelCorte.fijarAjuste(this.estadoComando("corte-ajustar").motivo);
    this.pintarBarraCad(); // la cinta lee el estado de los comandos (p. ej. «Ajustar a selección» según haya selección)
    this.estructura.sincronizar(ids);
    this.tabla.sincronizar(ids);
    this.pintarBarraEstado();
    this.sincronizarFilaCmp();
    this.esc.pedirRender();
    this.actualizarUrl();
  }

  private reconstruirResalte(): void {
    for (const m of [...this.ovResalte.children]) {
      this.ovResalte.remove(m);
      (m as THREE.Mesh).geometry.dispose();
      ((m as THREE.Mesh).material as THREE.Material).dispose();
    }
    if (this.modelo && this.seleccion.length) for (const m of construirResalte(this.modelo, this.seleccion, this.cortePlanos.length ? this.cortePlanos : null)) this.ovResalte.add(m);
  }

  private actualizarUrl(vista?: string): void {
    const q = new URLSearchParams(location.search);
    q.set("linea", this.params.linea);
    q.set("v", String(this.params.version));
    if (vista) q.set("vista", vista);
    if (this.seleccion.length) q.set("pieza", this.seleccion[0]);
    else q.delete("pieza");
    try {
      history.replaceState(null, "", `?${q.toString()}`);
    } catch {
      /* entorno sin history */
    }
  }

  // ------------------------------------------------------------------ coloreo por atributo y comparación
  /** Un solo mecanismo de color por vértice para coloreo y comparación: la comparación activa manda sobre el atributo. */
  private aplicarColorActual(): void {
    if (!this.modelo) return;
    const m = this.modelo;
    const cache = new Map<string, THREE.Color>();
    const tok = (n: string) => cache.get(n) ?? (cache.set(n, colorToken(n)), cache.get(n)!);
    if (this.cmp.estado === "activa" && this.cmp.c) {
      this.clasif = null;
      const lado = ladoDeModelo(this.cmp.c, m.routeSha256);
      const cat: Map<string, Categoria> = lado ? categoriasPorElemento(this.cmp.c, m.elementos) : new Map();
      aplicarColoreo(m, (id) => tok(cat.has(id) ? TOKEN[cat.get(id)!] : "cat-sin-dato"));
    } else if (this.atributoColor) {
      // la cota se muestra en las coordenadas permitidas; la pendiente sale siempre del marco del modelo
      const base = this.atributoColor === "cota_eje_m" ? m.elementos.map((e) => this.elementoEnVista(e)) : m.elementos;
      const k = clasificar(base, this.atributoColor, (e) => m.capas.get(e.capa)?.mesh.visible ?? true);
      this.clasif = k;
      aplicarColoreo(m, (id) => {
        const i = k.asignacion.get(id) ?? -1;
        return tok(i >= 0 ? `cat-${i + 1}` : "cat-sin-dato");
      });
    } else {
      this.clasif = null;
      quitarColoreo(m);
    }
    this.pintarLeyenda();
    this.esc.pedirRender();
  }

  colorearPor(clave: string | null): void {
    this.atributoColor = clave;
    if (clave && (this.cmp.estado === "activa" || this.cmp.estado === "no-evaluada")) this.cmp = { ...this.cmp, estado: "inactiva" };
    this.aplicarColorActual();
  }

  async alternarComparacion(): Promise<void> {
    if (this.cmp.estado === "activa" || this.cmp.estado === "no-evaluada") {
      this.cmp = { ...this.cmp, estado: "inactiva", fila: null };
      this.aplicarColorActual();
      return;
    }
    try {
      const r = await fetch(`${BASE}/comparacion-v1-v2.json`);
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      this.aplicarComparacionJson(await r.json());
    } catch (e) {
      const detalle = e instanceof Error ? e.message : String(e);
      this.cmp = { ...this.cmp, estado: "error", errores: [`no se pudo leer la comparación: ${detalle}`], c: null };
      this.mensajes.registrar(CATALOGO.comparacionError(detalle));
      this.aplicarColorActual();
    }
  }

  /** Valida y aplica una comparación; si el JSON no cumple, se rechaza completo (no se colorea nada). */
  aplicarComparacionJson(j: unknown): ResultadoValidacion {
    const v = validarComparacion(j);
    if (v.ok) {
      const g = this.guardia(v.c);
      if (!g.comparable) {
        const [a, b] = this.ladosDe(v.c).map((x) => x ?? SIN_DATO);
        this.cmp = { ...this.cmp, estado: "no-evaluada", errores: [], c: null, fila: null, nota: `Marco de A: ${a} · marco de B: ${b}` };
      }
      else {
        const nota = g.via === "VINCULO" ? `Evaluada con el vínculo ${g.vinculoId}` : g.preliminar ? "Preliminar (solo interno)" : "";
        this.cmp = { ...this.cmp, estado: "activa", errores: [], c: v.c, fila: null, nota };
      }
      this.atributoColor = null;
    } else {
      this.cmp = { ...this.cmp, estado: "error", errores: v.errores, c: null, fila: null };
    }
    this.aplicarColorActual();
    (document.getElementById("cmp-marcos") ?? document.getElementById("cmp-estado"))?.scrollIntoView({ block: "nearest" });
    return v;
  }

  /** Guardia de marcos de C1 (ADR 0032, R4): nunca compara por coordenadas en silencio. */
  private guardia(c: ComparacionC1): Comparabilidad {
    const [a, b] = this.ladosDe(c);
    return comparabilidad(a, b, this.paquete);
  }

  private ladosDe(c: ComparacionC1): (string | null)[] {
    return [c.entradas.a, c.entradas.b].map((e) => e.georeference_id ?? this.marcoPorVersion.get(Number(/^v(\d+)$/.exec(e.etiqueta)?.[1] ?? NaN)) ?? null);
  }

  private verLado(l: "A" | "B"): void {
    const c = this.cmp.c;
    if (!c) return;
    const etiqueta = (l === "A" ? c.entradas.a : c.entradas.b).etiqueta;
    const n = Number(/^v(\d+)$/.exec(etiqueta)?.[1] ?? NaN);
    if (Number.isFinite(n)) void this.cargarVersion(n);
  }

  private elegirFilaCmp(id: string): void {
    if (!this.modelo) return;
    const ids = elementosDe(id, this.modelo.elementos);
    if (!ids.length) return;
    this.seleccionar(this.expandirGrupo(ids[0]));
    this.cmp.fila = id;
    this.pintarLeyenda();
  }

  /** Mantiene en la tabla de comparación la fila del elemento seleccionado en 3D. */
  private sincronizarFilaCmp(): void {
    if (this.cmp.estado !== "activa" || !this.cmp.c || !this.modelo) return;
    const e = this.seleccion[0] ? this.modelo.porId.get(this.seleccion[0]) : null;
    const previa = this.cmp.fila;
    if (!e) this.cmp.fila = null;
    else if (!(previa && representa(e, previa))) this.cmp.fila = this.cmp.c.resultados.find((f) => representa(e, f.elemento_id))?.elemento_id ?? null;
    this.pintarLeyenda();
  }

  private vmComparacion(): VMComparacion {
    const c = this.cmp.c;
    const m = this.modelo;
    const lado = c && m ? ladoDeModelo(c, m.routeSha256) : null;
    return {
      estado: this.cmp.estado,
      nota: this.cmp.nota ?? "",
      errores: this.cmp.errores,
      c,
      lado,
      versionActual: this.params.version,
      filas: c && m ? c.resultados.map((f) => ({ fila: f, elementos3d: elementosDe(f.elemento_id, m.elementos), seleccionada: this.cmp.fila === f.elemento_id })) : [],
      verSinCambio: this.cmp.verSinCambio,
      coloreados: c && m && lado ? categoriasPorElemento(c, m.elementos).size : 0,
      totalElementos: m?.elementos.length ?? 0,
    };
  }

  pintarLeyenda(): void {
    this.leyenda?.render({ atributos: this.atributos, actual: this.atributoColor, clasif: this.clasif }, this.vmComparacion());
  }

  // ------------------------------------------------------------------ caja de sección
  private asignarPlanos(m: ModeloCargado, planos: THREE.Plane[] | null): void {
    for (const c of m.capas.values()) {
      const mat = c.mesh.material as THREE.Material;
      if ((mat.clippingPlanes?.length ?? 0) !== (planos?.length ?? 0)) mat.needsUpdate = true;
      mat.clippingPlanes = planos;
    }
  }

  private textoDeCaja(c: Caja): Partial<Record<keyof Caja, string>> {
    // R-6: se muestra con coma decimal, 3 decimales y sin separador de miles («299990,000»); al aplicar se parsea con la gramática de parsearEntrada
    return Object.fromEntries(CLAVES_CAJA.map((k) => [k, c[k].toFixed(3).replace(".", ",")]));
  }

  private activarCorte(caja: Caja): void {
    if (!this.modelo) return;
    this.corteCaja = caja;
    this.cortePlanos = planosDeCaja(caja, this.vista!);
    this.corteActivo = true;
    this.corteMensaje = "";
    this.corteTexto = this.textoDeCaja(caja);
    this.mensajes.registrar(CATALOGO.corteAplicado(this.cortePlanos.length));
    this.asignarPlanos(this.modelo, this.cortePlanos);
    this.vaciarGrupo(this.ovCorte);
    const pts = aristasCaja(caja, this.vista!);
    this.ovCorte.add(new THREE.LineSegments(new THREE.BufferGeometry().setFromPoints(pts), new THREE.LineBasicMaterial({ color: this.cols["escena-corte"], depthTest: false })));
    this.reconstruirResalte();
    this.esc.pedirRender();
  }

  /** Apaga el corte: 0 planos activos y el modelo vuelve a verse y a pickearse completo. */
  apagarCorte(): void {
    this.corteActivo = false;
    this.corteCaja = null;
    this.cortePlanos = [];
    if (this.modelo) this.asignarPlanos(this.modelo, null);
    this.vaciarGrupo(this.ovCorte);
    this.reconstruirResalte();
    this.esc.pedirRender();
  }

  aplicarCorteTexto(t: Record<keyof Caja, string>): string {
    this.corteTexto = t;
    const caja: Partial<Record<keyof Caja, number>> = {};
    let err: string | null = null;
    for (const k of CLAVES_CAJA) {
      if (t[k].trim() === "") {
        caja[k] = NaN;
        continue;
      }
      const r = parsearNumero(t[k]);
      if (r.ok) caja[k] = r.valor;
      else {
        caja[k] = NaN;
        err ??= `${k}: «${t[k].trim()}»: ${r.motivo}`;
      }
    }
    err ??= validarCaja(caja, ejesDe(this.modoCoord()));
    if (err) {
      this.apagarCorte();
      this.corteMensaje = `Caja rechazada: ${err}. El corte queda apagado (0 planos).`;
      this.pintarCorte();
      return this.corteMensaje;
    }
    this.activarCorte(caja as Caja);
    this.pintarCorte();
    return "";
  }

  ajustarCorteASeleccion(): void {
    const b = this.seleccion.length ? this.bboxDeIds(this.seleccion) : null;
    if (!b || !this.modelo) {
      this.corteMensaje = "Selecciona una pieza para ajustar la caja a la selección.";
      this.pintarCorte();
      return;
    }
    this.activarCorte(cajaDeBBox(b, this.vista!));
    this.pintarCorte();
  }

  restablecerCorte(): void {
    this.apagarCorte();
    this.corteMensaje = "";
    if (this.modelo) this.corteTexto = this.textoDeCaja(cajaDeBBox(this.modelo.bbox, this.vista!));
    this.pintarCorte();
  }

  private pintarCorte(): void {
    this.panelCorte.render({ activo: this.corteActivo, caja: this.corteTexto, mensaje: this.corteMensaje, planos: this.cortePlanos.length, ajustarMotivo: this.estadoComando("corte-ajustar").motivo, modo: this.modoCoord() });
  }

  // ------------------------------------------------------------------ medición múltiple
  private snapEn(e: MouseEvent, modo: ModoSnap = "Auto") {
    const r = this.esc.canvas.getBoundingClientRect();
    return buscarSnap({
      modelo: this.modelo!,
      camara: this.esc.camara,
      rayo: this.rayo(this.ndcDe(e.clientX, e.clientY)),
      px: { x: e.clientX - r.left, y: e.clientY - r.top },
      ancho: r.width,
      alto: r.height,
      modo,
      ignorarFondo: this.ignorarFondo,
      corte: this.cortePlanos,
    });
  }

  private clicMedir(e: PointerEvent): void {
    const s = this.snapEn(e);
    if (!s) return;
    this.medMensaje = "";
    this.medPuntos.push(this.aProyectado(s.punto));
    if (this.medPuntos.length === 2) {
      const m = medir(this.medPuntos[0], this.medPuntos[1]);
      this.mediciones.push(m);
      this.medActual = m;
      this.medPuntos = [];
    }
    this.dibujarMedicion();
    this.pintarMedicion();
  }

  limpiarMedicion(): void {
    this.medPuntos = [];
    this.mediciones = [];
    this.medActual = null;
    this.medMensaje = "";
    this.dibujarMedicion();
    this.pintarMedicion();
  }

  private borrarMedicion(i: number): void {
    this.mediciones.splice(i, 1);
    this.medActual = this.mediciones[this.mediciones.length - 1] ?? null;
    this.dibujarMedicion();
    this.pintarMedicion();
  }

  private dibujarMedicion(): void {
    this.vaciarGrupo(this.ovMedir);
    this.reconstruirRotulos();
    if (!this.modelo || (!this.mediciones.length && !this.medPuntos.length)) return this.esc.pedirRender();
    const color = this.cols["escena-medicion"];
    const extremos: Vec3[] = [];
    for (const m of this.mediciones) {
      this.ovMedir.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints([this.aWorld(m.a), this.aWorld(m.b)]), new THREE.LineBasicMaterial({ color, depthTest: false })));
      extremos.push(m.a, m.b);
    }
    extremos.push(...this.medPuntos);
    this.ovMedir.add(
      new THREE.Points(new THREE.BufferGeometry().setFromPoints(extremos.map((p) => this.aWorld(p))), new THREE.PointsMaterial({ color, size: 9, sizeAttenuation: false, depthTest: false })),
    );
    this.esc.pedirRender();
  }

  /** Rótulos «M1 · 10.000 m» sobre el lienzo (DOM, no interactivos); se reubican tras cada render. */
  private reconstruirRotulos(): void {
    reemplazar($("rotulos"), ...this.mediciones.map((m, i) => el("div", { class: "rotulo-med", "data-rotulo": i + 1 }, rotuloCorto(i, m))));
    this.posicionarRotulos();
  }

  private posicionarRotulos(): void {
    const cont = $("rotulos");
    if (!this.modelo || !cont.children.length) return;
    const r = this.esc.canvas.getBoundingClientRect();
    const rc = $("lienzo-contenedor").getBoundingClientRect();
    this.mediciones.forEach((m, i) => {
      const nodo = cont.children[i] as HTMLElement | undefined;
      if (!nodo) return;
      const mid = this.aWorld([(m.a[0] + m.b[0]) / 2, (m.a[1] + m.b[1]) / 2, (m.a[2] + m.b[2]) / 2]).project(this.esc.camara);
      const visible = mid.z >= -1 && mid.z <= 1;
      nodo.hidden = !visible;
      if (visible) nodo.style.transform = `translate(${r.left - rc.left + (mid.x * 0.5 + 0.5) * r.width}px, ${r.top - rc.top + (-mid.y * 0.5 + 0.5) * r.height}px) translate(-50%, -100%)`;
    });
  }

  private async copiarMediciones(): Promise<void> {
    const texto = formatoTecnico(this.mediciones, this.vistaMedicion());
    try {
      if (!navigator.clipboard) throw new Error("sin portapapeles");
      await navigator.clipboard.writeText(texto);
      this.medMensaje = `Copiadas ${this.mediciones.length} mediciones al portapapeles.`;
    } catch {
      this.medMensaje = "No se pudo copiar automáticamente: selecciona el texto de abajo y cópialo.";
    }
    this.pintarMedicion();
  }

  // ------------------------------------------------------------------ boceto
  private ultimoPunto(): Vec3 | null {
    const a = this.boceto?.activo;
    return a && a.puntos.length ? a.puntos[a.puntos.length - 1] : null;
  }

  private dirHoriz(p: readonly Vec3[]): [number, number] | undefined {
    if (p.length < 2) return undefined;
    return [p[p.length - 1][0] - p[p.length - 2][0], p[p.length - 1][1] - p[p.length - 2][1]];
  }

  private rayoProyectado(rc: THREE.Raycaster) {
    const o = rc.ray.origin;
    const d = rc.ray.direction;
    const a = this.aProyectado(o);
    const b = this.aProyectado(o.clone().addScaledVector(d, 1000));
    const v: Vec3 = [b[0] - a[0], b[1] - a[1], b[2] - a[2]];
    const l = Math.hypot(...v);
    return { origen: a, dir: [v[0] / l, v[1] / l, v[2] / l] as Vec3 };
  }

  /** Resuelve el punto del cursor para el boceto: snap > plano de trabajo, con restricciones y pendiente. */
  private resolverCursor(e: MouseEvent): { p: Vec3; pieza: string; snap: string } | null {
    if (!this.modelo) return null;
    const r = this.esc.canvas.getBoundingClientRect();
    const rc = this.rayo(this.ndcDe(e.clientX, e.clientY));
    const modo: ModoSnap = this.plano !== "A" && this.snapModo === "Auto" ? "Eje" : this.snapModo;
    const s = buscarSnap({
      modelo: this.modelo, camara: this.esc.camara, rayo: rc,
      px: { x: e.clientX - r.left, y: e.clientY - r.top }, ancho: r.width, alto: r.height,
      modo, ignorarFondo: this.ignorarFondo, corte: this.cortePlanos,
    }); // fmt: skip
    const prev = this.ultimoPunto();
    let p: Vec3;
    let pieza = "";
    let snap = "plano de trabajo";
    if (s) {
      p = this.aProyectado(s.punto);
      pieza = s.pieza;
      snap = s.tipo;
    } else {
      const dirCam = this.nav.target.clone().sub(this.nav.pos);
      const camH = this.rayoProyectado(rc).dir;
      void dirCam;
      const base = prev ?? this.aProyectado(this.nav.target);
      const q = intersectarPlano(this.rayoProyectado(rc), this.plano, base, this.dirHoriz(this.boceto?.activo?.puntos ?? []), [camH[0], camH[1]]);
      if (!q) return null;
      p = q;
    }
    if (prev) {
      p = aplicarRestriccion(this.restriccion, prev, p, this.dirHoriz(this.boceto?.activo?.puntos ?? []));
      if (this.pendientePct !== null) {
        const lh = Math.hypot(p[0] - prev[0], p[1] - prev[1]);
        p = [p[0], p[1], prev[2] + (lh * this.pendientePct) / 100];
      }
    }
    return { p, pieza, snap };
  }

  private previsualizarBoceto(e: MouseEvent): void {
    const r = this.resolverCursor(e);
    this.cursorBoceto = r?.p ?? null;
    this.cursorSnap = r?.snap ?? "";
    this.redibujarBoceto();
  }

  private clicBoceto(e: PointerEvent): void {
    const r = this.resolverCursor(e);
    if (!r || !this.boceto) return;
    if (this.herramienta === "Nota") {
      const texto = ($("nota-texto") as HTMLInputElement | null)?.value.trim() || "nota";
      this.boceto.agregarNota(r.p, texto, r.pieza);
    } else {
      this.boceto.agregarPunto(r.p, r.pieza, r.snap, this.diametro);
    }
    this.cursorBoceto = r.p;
    this.redibujarBoceto();
    this.pintarBoceto();
  }

  /** Aplica el texto de la entrada numérica como siguiente punto. */
  aplicarEntradaNumerica(texto: string): string {
    const b = this.boceto;
    if (!b || !this.modelo) return "sin modelo";
    const e = parsearEntrada(texto);
    if (e.tipo === "invalida") {
      this.mensajes.registrar(CATALOGO.entradaInvalida(texto, ayudaEntrada(this.modoCoord())));
      return `Entrada inválida: ${e.motivo}`;
    }
    if (faltaArroba(texto, e, this.modoCoord())) {
      this.mensajes.registrar(CATALOGO.entradaInvalida(texto, ayudaEntrada(this.modoCoord())));
      return "Entrada inválida: en coordenadas locales, un punto absoluto se escribe con @ (@x y z). Las coordenadas E N EL no se convierten.";
    }
    const prev = this.ultimoPunto();
    const cursor = this.cursorBoceto ?? prev;
    let p: Vec3 | null = null;
    if (!prev) {
      if (e.tipo === "absoluto") p = this.deVista(e.p);
      else return `El primer punto debe ser absoluto (${this.modoCoord() === "local" ? "@x y z" : ejesDe(this.modoCoord()).join(" ")}) o un clic`;
    } else if (cursor) {
      // punto absoluto, incremento y cota se leen en las coordenadas mostradas; largo y pendiente no cambian
      if (e.tipo === "largo" || e.tipo === "pendiente") p = aplicarEntrada(e, { prev, cursor });
      else {
        const q = aplicarEntrada(e, { prev: this.aVista(prev), cursor: this.aVista(cursor) });
        p = q ? this.deVista(q) : null;
      }
    }
    if (!p) return "No se puede aplicar: mueve el cursor para definir la dirección";
    b.agregarPunto(p, "", "plano de trabajo", this.diametro);
    this.cursorBoceto = p;
    this.redibujarBoceto();
    this.pintarBoceto();
    return "";
  }

  exportarBoceto(): Record<string, unknown> | null {
    if (!this.boceto || !this.cfg || !this.modelo) return null;
    const m = this.modelo.marco;
    const pos = m.worldAProyectado([this.esc.camara.position.x, this.esc.camara.position.y, this.esc.camara.position.z]);
    const mira = m.worldAProyectado([this.nav.target.x, this.nav.target.y, this.nav.target.z]);
    const modo = this.modoCoord();
    return this.boceto.exportar({
      linea: this.cfg.linea.toLowerCase(),
      modelo: `${this.cfg.linea.toLowerCase()}-v${this.cfg.version}`,
      camara: { pos: this.aVista(pos), mira: this.aVista(mira), marco: modo === "local" ? "LOCAL_M" : "PROYECTADO_ENEL_M" },
      coordenadas: modo === "local" ? "Local [x, y, z] en m" : modo === "sin-validar" ? "[E, N, EL] en m (sin validar)" : undefined,
      convertir: (p) => this.aVista(p),
      georeference_id: this.georef?.id ?? null,
      estado_georreferencia: this.ctxGeo.estado,
      modelo_version: this.cfg.version,
    });
  }

  private redibujarBoceto(): void {
    this.vaciarGrupo(this.ovBoceto);
    if (!this.modelo || !this.boceto) return this.esc.pedirRender();
    const c = this.cols;
    const linea = (pts: Vec3[], color: THREE.Color) => {
      if (pts.length < 2) return;
      this.ovBoceto.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts.map((p) => this.aWorld(p))), new THREE.LineBasicMaterial({ color, depthTest: false })));
    };
    const puntos = (pts: Vec3[], color: THREE.Color, size = 8) => {
      if (!pts.length) return;
      this.ovBoceto.add(new THREE.Points(new THREE.BufferGeometry().setFromPoints(pts.map((p) => this.aWorld(p))), new THREE.PointsMaterial({ color, size, sizeAttenuation: false, depthTest: false })));
    };
    for (const el of this.boceto.elementos) {
      if (el.tipo === "Ruta") linea(el.puntos, c["escena-boceto-ruta"]);
      puntos(el.puntos, el.tipo === "Nota" ? c["escena-nota"] : c["escena-boceto-ruta"]);
    }
    const a = this.boceto.activo;
    if (a) {
      linea(a.puntos, c["escena-boceto-activo"]);
      puntos(a.puntos, c["escena-boceto-activo"]);
      if (this.cursorBoceto && a.puntos.length) linea([a.puntos[a.puntos.length - 1], this.cursorBoceto], c["escena-cursor-linea"]);
    }
    if (this.modo === "boceto" && this.cursorBoceto) {
      const color = { "vértice": c["escena-snap-vertice"], eje: c["escena-snap-eje"], cara: c["escena-snap-cara"], "plano de trabajo": c["escena-snap-plano"] }[this.cursorSnap] ?? c["escena-snap-plano"];
      puntos([this.cursorBoceto], color, 11);
    }
    this.esc.pedirRender();
  }

  // ------------------------------------------------------------------ vistas del usuario
  private guardarVistaUsuario(nombre: string): void {
    if (!this.modelo || !this.cfg) return;
    const m = this.modelo.marco;
    const c = this.esc.camara.position;
    const r = agregarVista(almacenLocal(), this.cfg.linea, this.vistasUsuario, {
      nombre,
      pos_m: [...m.worldAProyectado([c.x, c.y, c.z])] as unknown as Vec3,
      mira_m: [...m.worldAProyectado([this.nav.target.x, this.nav.target.y, this.nav.target.z])] as unknown as Vec3,
      ortografica: this.nav.esOrtografica,
      miniatura: this.esc.capturarMiniatura(MINIATURA_ANCHO, MINIATURA_ALTO),
    });
    this.vistasUsuario = r.vistas;
    this.vistasMensaje = r.ok ? "" : r.mensaje;
    this.pintarVistas();
    if (r.ok) document.getElementById("vista-nombre")?.focus();
  }

  private aplicarVistaUsuario(id: number): void {
    const v = this.vistasUsuario.find((x) => x.id === id);
    if (!v || !this.modelo) return;
    const m = this.modelo.marco;
    this.nav.aplicarVista(m.proyectadoAWorld(v.pos_m) as unknown as V3, m.proyectadoAWorld(v.mira_m) as unknown as V3, v.ortografica);
    this.pintarBarraCad();
  }

  private borrarVistaUsuario(id: number): void {
    if (!this.cfg) return;
    const r = borrarVista(almacenLocal(), this.cfg.linea, this.vistasUsuario, id);
    this.vistasUsuario = r.vistas;
    this.vistasMensaje = r.ok ? "" : r.mensaje;
    this.pintarVistas();
  }

  // ------------------------------------------------------------------ interfaz
  /** Estado de cada comando alternable (aria-pressed); la cinta y la barra provisional lo leen de aquí. */
  estadoComando(id: string): EstadoBoton {
    if (this.noImplementados.has(id)) return { oculto: true };
    // R-10 (7e): sin modelo, los comandos que lo requieren quedan no disponibles con un único motivo, que manda sobre cualquier otro
    if (!this.modelo && requiereModelo(id)) return { motivo: "no hay modelo cargado" };
    const enBoceto = this.modo === "boceto";
    const soloBoceto = enBoceto ? undefined : "activa el modo Boceto (D)";
    switch (id) {
      case "proyeccion": return { pulsado: this.nav.esOrtografica, etiqueta: this.nav.esOrtografica ? "Paralela" : "Perspectiva" };
      case "medir": return { pulsado: this.modo === "medir" };
      case "boceto": return { pulsado: this.modo === "boceto" };
      case "xray": return { pulsado: this.xray };
      case "modo-lienzo": return { pulsado: this.panelesOcultos };
      case "presentacion": return { pulsado: this.presentacion };
      case "corte-alternar": return { pulsado: this.corteActivo, motivo: this.modelo ? undefined : "no hay modelo cargado" };
      case "corte-ajustar": return { motivo: this.seleccion.length ? undefined : "selecciona una pieza" };
      case "med-copiar": case "med-borrar": return { motivo: this.mediciones.length ? undefined : "no hay mediciones" };
      case "herr-ruta": return { pulsado: this.herramienta === "Ruta", motivo: soloBoceto };
      case "herr-nota": return { pulsado: this.herramienta === "Nota", motivo: soloBoceto };
      case "plano-a": case "plano-h": case "plano-v": return { pulsado: this.plano === id.slice(-1).toUpperCase(), motivo: soloBoceto };
      case "snap-ciclo": return { etiqueta: `Snap: ${this.snapModo}`, motivo: soloBoceto };
      case "bo-exportar": case "bo-limpiar": return { motivo: soloBoceto };
      case "comparar": return { pulsado: this.cmp.estado === "activa" };
      case "cmp-ver-a": case "cmp-ver-b": return { motivo: this.cmp.c ? undefined : "activa la comparación" };
      default: return {};
    }
  }

  private pintarBarraCad(): void {
    this.cinta?.refrescar();
  }

  private pintarVersiones(): void {
    reemplazar(
      $("versiones"),
      ...this.versiones.map((v) => {
        const it = this.itemsVersion.find((x) => x.version === v);
        const b = el("button", { type: "button", "data-v": v, "aria-pressed": String(v === this.params.version), "aria-current": v === this.params.version ? "true" : null }, `v${v}`);
        adjuntarTooltip(b, it?.texto ?? `Versión ${v}`);
        b.addEventListener("click", () => void this.cargarVersion(v));
        return b;
      }),
    );
    this.pintarVistas();
  }

  private pintarCapas(): void {
    if (!this.cfg || !this.modelo) return;
    const filas = this.cfg.capas.map((c) => {
      const vis = this.modelo!.capas.get(c.k)?.mesh.visible ?? true;
      const cb = el("input", { type: "checkbox", "data-capa": c.k });
      cb.checked = vis;
      cb.addEventListener("change", () => {
        const capa = this.modelo!.capas.get(c.k);
        if (capa) capa.mesh.visible = cb.checked;
        if (this.atributoColor && this.cmp.estado !== "activa") this.aplicarColorActual();
        this.esc.pedirRender();
      });
      const sw = el("span", { class: "swatch" });
      sw.style.background = c.color;
      return el("label", { class: "fila fila-capa" }, cb, sw, el("span", { class: "trunc" }, c.label));
    });
    const ign = el("input", { type: "checkbox", id: "ignorar-fondo" });
    ign.checked = this.ignorarFondo;
    ign.addEventListener("change", () => (this.ignorarFondo = ign.checked));
    reemplazar($("capas"), el("h2", { class: "solo-lectores" }, "Capas"), ...filas, el("label", { class: "fila" }, ign, " Ignorar fondo en snap"));
  }

  private pintarVistas(): void {
    if (!this.cfg) return;
    this.panelVistas.render({
      modelo: this.cfg.vistas.map((v) => ({ k: v.k, label: v.label })),
      usuario: this.vistasUsuario,
      aviso: this.vistasAviso,
      mensaje: this.vistasMensaje,
      versiones: this.itemsVersion,
      versionActual: this.params.version,
    });
  }

  private pintarPropiedades(): void {
    if (!this.modelo) {
      reemplazar($("propiedades"), el("p", { class: "nota", id: "propiedades-sin-modelo" }, "Sin modelo cargado."));
      return;
    }
    const e = this.modelo && this.seleccion.length ? (this.modelo.porId.get(this.seleccion[0]) ?? null) : null;
    this.mostrarPropiedades(e, this.seleccion);
  }

  /** Panel de propiedades: todo el texto entra por textContent (un valor con marcado se muestra como texto, no se interpreta). */
  mostrarPropiedades(e: ElementoModelo | null, seleccion: readonly string[] = e ? [e.jej_id] : []): void {
    const modo = this.modoCoord();
    const ejes = modo === "sin-validar" ? ["E (sin validar)", "N (sin validar)", "EL (sin validar)"] : modo === "local" ? ["x local", "y local", "z local"] : ["E", "N", "EL"];
    reemplazar($("propiedades"), ...contenidoPropiedades(e ? this.elementoEnVista(e) : null, seleccion, { copiar: (t) => this.copiarTexto(t) }, ejes));
  }

  private pintarMedicion(): void {
    const cont = $("medicion");
    const m = this.medActual;
    const n = this.mediciones.length;
    const titulo = el("h2", { class: "solo-lectores" }, `Medición ${this.modo === "medir" ? "(activa: haz 2 clics)" : "(M)"}`);
    if (!n) {
      reemplazar(cont, titulo, el("p", {}, this.medPuntos.length === 1 ? "Segundo punto…" : "Sin medición."), this.modo === "medir" ? el("p", { class: "nota" }, "Modo medir activo: haz 2 clics sobre el modelo.") : null);
      return;
    }
    // D-9: tres columnas nombre / valor / unidad; el valor va a la derecha con cifras tabulares (la coma queda alineada)
    const fila = (nombre: string, valor: string | null, unidad: string) =>
      el("tr", {}, el("th", { scope: "row", class: "prop-nombre" }, nombre), el("td", { class: "prop-valor num" }, valor ?? sinDato()), el("td", { class: "prop-unidad" }, valor === null ? "" : unidad));
    const delta = (x: Medicion) => medir(this.aVista(x.a), this.aVista(x.b));
    const d = delta(m!);
    const [de, dn, dz] = this.modoCoord() === "local" ? ["Δx", "Δy", "Δz"] : ["ΔE", "ΔN", "ΔZ"];
    const ultima = el(
      "table",
      { id: "resultado-medicion", class: "rejilla-prop", "aria-label": `Última medición (${rotuloMedicion(n - 1)})` },
      el("colgroup", {}, el("col", { class: "c-nombre" }), el("col", { class: "c-valor" }), el("col", { class: "c-unidad" })),
      el(
        "tbody",
        {},
        fila("Distancia 3D", fmt(m!.L3d_m), "m"),
        fila("Horizontal", fmt(m!.Lh_m), "m"),
        fila(de, fmt(d.dE_m), "m"),
        fila(dn, fmt(d.dN_m), "m"),
        fila(dz, fmt(d.dZ_m), "m"),
        fila("Pendiente", m!.pend_pct === null ? null : fmt2(m!.pend_pct), "%"),
      ),
    );
    const lista = el("table", { class: "props mono", id: "lista-mediciones" });
    lista.appendChild(el("caption", { class: "solo-lectores" }, "Mediciones de la sesión"));
    lista.appendChild(el("thead", {}, el("tr", {}, ...["Id", "L3D (m)", `${dz} (m)`, "Pend. (%)", "Acción"].map((t, i) => el("th", { scope: "col", class: i >= 1 && i <= 3 ? "num" : null }, t)))));
    const cuerpo = el("tbody");
    this.mediciones.forEach((x, i) => {
      const borrar = el("button", { type: "button", "data-borrar-med": i + 1, "aria-label": `Borrar ${rotuloMedicion(i)}` }, "✕");
      borrar.addEventListener("click", () => this.borrarMedicion(i));
      cuerpo.appendChild(el("tr", {}, el("td", {}, rotuloMedicion(i)), el("td", { class: "num" }, fmt(x.L3d_m)), el("td", { class: "num" }, fmt(delta(x).dZ_m)), el("td", { class: "num" }, fmt2(x.pend_pct)), el("td", {}, borrar)));
    });
    lista.appendChild(cuerpo);
    const copiar = el("button", { type: "button", id: "med-copiar" }, "Copiar (formato técnico)");
    copiar.addEventListener("click", () => void this.copiarMediciones());
    const borrarTodas = el("button", { type: "button", id: "med-borrar-todas" }, "Borrar todas");
    borrarTodas.addEventListener("click", () => this.limpiarMedicion());
    const texto = el("textarea", { id: "med-texto", readonly: true, rows: "5", "aria-label": "Mediciones en formato técnico (para copiar)" });
    texto.value = formatoTecnico(this.mediciones, this.vistaMedicion());
    reemplazar(
      cont,
      titulo,
      el("h3", { class: "sec-titulo" }, `Última medición (${rotuloMedicion(n - 1)})`),
      ultima,
      el("h3", { class: "sec-titulo" }, `Mediciones (${n})`),
      lista,
      el("div", { class: "fila" }, copiar, borrarTodas),
      el("p", { id: "med-estado", role: "status" }, this.medMensaje),
      el("details", { class: "vista-previa", id: "med-vista-previa" }, el("summary", {}, "Vista previa del formato técnico"), texto),
    );
  }

  private pintarBoceto(): void {
    const cont = $("boceto");
    if (this.modo !== "boceto") {
      reemplazar(cont, el("h2", { class: "solo-lectores" }, "Boceto (D)"), el("p", {}, `${this.boceto?.elementos.length ?? 0} elemento(s) guardado(s) en este navegador.`));
      return;
    }
    const b = this.boceto!;
    const bt = (id: string, txt: string, on: boolean) => {
      const x = el("button", { type: "button", "data-bt": id, "aria-pressed": String(on) }, txt);
      x.addEventListener("click", () => {
        if (id === "Ruta" || id === "Nota") this.herramienta = id;
        else if (id.startsWith("plano-")) this.plano = id.slice(6) as PlanoTrabajo;
        else if (id.startsWith("rest-")) this.restriccion = (this.restriccion === id.slice(5) ? "ninguna" : id.slice(5)) as Restriccion;
        this.pintarBoceto();
        this.pintarBarraCad();
      });
      return x;
    };
    const param = (nombre: string, campo: HTMLElement, para?: string) => [el(para ? "label" : "span", { class: "param-nombre", for: para ?? null }, nombre), el("div", { class: "param-campo" }, campo)];
    const opciones = (valores: Array<[string, string]>, actual: string) => valores.map(([v, t]) => el("option", { value: v, selected: v === actual }, t));
    const selSnap = el("select", { id: "sel-snap", "aria-label": "Modo de snap" }, ...["Auto", "Eje", "Superficie"].map((x) => el("option", { selected: x === this.snapModo }, x)));
    selSnap.addEventListener("change", () => {
      this.snapModo = selSnap.value as ModoSnap;
      this.pintarBarraCad();
    });
    const selPend = el("select", { id: "sel-pend", "aria-label": "Pendiente predefinida" }, ...opciones([["", "—"], ["0", "0 %"], ["-0.5", "\u22120,5 %"], ["-1", "\u22121 %"], ["-2", "\u22122 %"], ["1", "+1 %"]], this.pendientePct === null ? "" : String(this.pendientePct)));
    selPend.addEventListener("change", () => (this.pendientePct = selPend.value === "" ? null : Number(selPend.value)));
    // FIXTURE (C-11, ficha 7c): la lista 63/90/110/160/200 mm es de ejemplo para el boceto; no proviene de una norma ni de un catálogo citado
    const selDiam = el("select", { id: "sel-diam", "aria-label": "Diámetro (mm, FIXTURE)" }, ...[63, 90, 110, 160, 200].map((d) => el("option", { selected: d === this.diametro }, String(d))));
    selDiam.addEventListener("change", () => (this.diametro = Number(selDiam.value)));
    const lista = el(
      "ul",
      { class: "lista", id: "lista-boceto" },
      ...b.elementos.map((e) => {
        const del = el("button", { type: "button", "data-del": e.id, "aria-label": `Borrar elemento ${e.id}` }, "✕");
        del.addEventListener("click", () => {
          this.boceto!.borrar(e.id);
          this.redibujarBoceto();
          this.pintarBoceto();
        });
        return el("li", {}, `#${e.id} ${e.tipo}${e.texto ? ": " + e.texto : ""} · ${e.puntos.length} pt `, del);
      }),
    );
    reemplazar(
      cont,
      el("h2", { class: "solo-lectores" }, "Boceto 3D"),
      // D-14: Ruta, Nota, Plano A/H/V, Exportar y Limpiar viven solo en la cinta; el inspector es la rejilla de parámetros
      el(
        "div",
        { class: "rejilla-param", role: "group", "aria-label": "Parámetros del boceto" },
        ...param("Snap", selSnap, "sel-snap"),
        ...param("Restricción", el("span", { class: "fila-botones", role: "group", "aria-label": "Restricción" }, ...[["E", "E"], ["N", "N"], ["Z", "Z"], ["perp", "\u27c2"], ["orto", "Orto"]].map(([r, t]) => bt("rest-" + r, t, this.restriccion === r)))),
        ...param("Pendiente", selPend, "sel-pend"),
        ...param("Ø (mm, FIXTURE)", selDiam, "sel-diam"),
        ...param("Texto de la nota", el("input", { type: "text", id: "nota-texto", placeholder: "Texto de la nota" }), "nota-texto"),
        ...param("Ruta activa", el("span", { class: "mono", id: "boceto-ruta" }, `${b.activo ? b.activo.puntos.length + " punto(s)" : "—"}${this.cursorBoceto ? ` · cursor ${this.aVista(this.cursorBoceto).map((v) => formatoEsCL(v, 3)).join(" ; ")} (${this.cursorSnap})` : ""}`)),
      ),
      el("p", { id: "msg-boceto", role: "status" }, this.mensajeBoceto || b.mensaje),
      lista,
    );
  }

  /** Línea de comandos del dock inferior (`#entrada-num`): siempre en el DOM, activa solo en modo Boceto; Enter aplica el valor, Esc devuelve el foco al lienzo. */
  private iniciarLineaComandos(): void {
    const campo = $("entrada-num") as HTMLInputElement;
    $("linea-comandos").prepend(icono("teclado"));
    campo.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter") {
        this.mensajeBoceto = this.aplicarEntradaNumerica(campo.value);
        if (!this.mensajeBoceto) campo.value = "";
        this.pintarBoceto();
      } else if (ev.key === "Escape") {
        ev.stopPropagation();
        this.esc.canvas.focus();
      }
    });
    this.pintarLineaComandos();
  }

  private pintarLineaComandos(): void {
    const campo = document.getElementById("entrada-num") as HTMLInputElement | null;
    if (campo) campo.disabled = this.modo !== "boceto";
  }

  private descargarBoceto(): void {
    const j = this.exportarBoceto();
    if (!j) return;
    const texto = JSON.stringify(j, null, 2);
    void navigator.clipboard?.writeText(texto).catch(() => undefined);
    const a = document.createElement("a");
    a.href = URL.createObjectURL(new Blob([texto], { type: "application/json" }));
    a.download = `boceto_${this.cfg!.linea}_v${this.cfg!.version}.json`;
    a.click();
    URL.revokeObjectURL(a.href);
  }

  /** Segmentos de la barra de estado: se crean una vez y se actualizan en el sitio (sin role=status que cambie con el cursor; el movimiento no reconstruye nodos). */
  private segmentos: Record<string, HTMLElement> = {};
  private georefEstado = "";
  private claveModelo = "";
  private textoModelo = "";
  private coordCopia: Vec3 | null = null;
  /** 0 = ancho (≥72 rem), 1 = medio (48–72 rem), 2 = estrecho (<48 rem). */
  private nivelBarra = 0;
  private claveNivel = "";
  /** Solo pruebas (control negativo de C-3): fija el nivel sin adaptarlo al desborde. */
  private nivelFijoPrueba: number | null = null;
  private ajustandoNivel = false;
  private selTexto: Text = document.createTextNode("");

  private iniciarBarraEstado(): void {
    const crear = (id: string, ...hijos: Parameters<typeof el>[2][]) => (this.segmentos[id] = el("span", { id: `estado-${id}`, class: "seg" }, ...hijos));
    const copiar = el("button", { type: "button", id: "estado-copiar", class: "btn-icono", "aria-label": "Copiar E N EL", "aria-disabled": "true" }, icono("copiar"));
    copiar.addEventListener("click", async () => {
      if (!this.coordCopia) return;
      const ok = await this.copiarTexto(this.coordCopia.map((v) => textoCopia(v, 3)).join(" "));
      mostrarTooltip(copiar, ok ? TEXTO_COPIA[this.modoCoord()].copiado : "No se pudo copiar");
    });
    adjuntarTooltip(copiar, () => (this.coordCopia ? TEXTO_COPIA[this.modoCoord()].tooltip : "No disponible: mueve el cursor sobre el modelo"));
    this.segmentos.copiar = copiar;
    reemplazar(
      $("barra-estado"),
      crear("modo"),
      el("span", { class: "seg seg-coord" }, el("span", { id: "estado-coord", class: "mono" }), copiar),
      crear("snap"),
      crear("marco"),
      crear("epsg"),
      crear("datum"),
      crear("georef-lugar"),
      crear("sel"),
      crear("modelo"),
    );
    // R-3 (7d): la insignia «NO validada» es un botón que abre un popover no modal (el aviso se registra una sola vez por carga, en cargarModelo)
    this.segmentos["georef-lugar"].setAttribute("role", "status");
    document.addEventListener("pointerdown", (e) => {
      const b = document.getElementById("estado-georef");
      if (this.popGeo && !this.popGeo.contains(e.target as Node) && e.target !== b && !b?.contains(e.target as Node)) this.cerrarPopoverGeo(false);
    });
    this.segmentos.sel.classList.add("seg-flex");
    this.segmentos.modelo.classList.add("seg-flex", "seg-flex-2");
    // D-10: la selección es [ícono][prefijo «Selección: »][texto truncable]; el prefijo pasa a solo-lectores cuando la barra es estrecha (el texto accesible no cambia)
    this.selTexto = document.createTextNode("");
    this.segmentos.sel.append(icono("enfocar"), el("span", { class: "trunc" }, el("span", { class: "estado-pref" }, "Selección: "), this.selTexto));
    // B1: nodos internos fijos; en compacta, « vertical» y « · nombre» pasan a solo-lectores (el textContent no cambia)
    this.epsgBase = document.createTextNode("");
    this.epsgNombre = el("span", {});
    this.segmentos.epsg.append(this.epsgBase, this.epsgNombre);
    this.datumResto = document.createTextNode("");
    this.datumVertical = el("span", {});
    this.datumInicio = document.createTextNode("");
    this.segmentos.datum.append(el("span", { class: "trunc" }, this.datumInicio, this.datumVertical, this.datumResto));
    // D-10 / C-3: el nivel MÍNIMO sale del ancho (<72 rem selección corta y modelo «v1 · 18 el.»; <48 rem el modelo se reduce a la insignia FIXTURE);
    // pintarBarraEstado lo sube mientras #estado-sel o #estado-modelo desborden (scrollWidth > clientWidth), de modo que el ID y el modelo no se recorten de más
    const barra = $("barra-estado");
    const medir = () => {
      this.claveNivel = ""; // el ancho cambió: se reevalúa el nivel
      this.pintarBarraEstado();
    };
    let pendiente = false;
    const alCambiar = () => {
      if (pendiente) return;
      pendiente = true;
      requestAnimationFrame(() => {
        pendiente = false;
        if (this.tamanoBarra() !== this.tamanoEvaluado) medir();
      });
    };
    medir();
    if (typeof ResizeObserver !== "undefined") new ResizeObserver(alCambiar).observe(barra);
    adjuntarTooltip(this.segmentos.epsg, () => this.segmentos.epsg.textContent ?? "", false);
    adjuntarTooltip(this.segmentos.datum, () => this.segmentos.datum.textContent ?? "", false);
    adjuntarTooltip(this.segmentos.marco, () => this.textoMarcoCompleto, false);
    adjuntarTooltip(this.segmentos.modelo, () => this.textoModelo, false);
    adjuntarTooltip(this.segmentos.sel, () => this.segmentos.sel.textContent ?? "", false);
  }

  private epsgBase!: Text;
  private epsgNombre!: HTMLElement;
  private datumInicio!: Text;
  private datumVertical!: HTMLElement;
  private datumResto!: Text;

  /** Segmentos «epsg» y «datum»: solo cambia el texto de sus nodos. */
  private pintarSistema(): void {
    const { sistema, datum } = sistemaDe(this.ctxGeo);
    const corte = sistema.startsWith("Sistema: local") ? sistema.indexOf(" · ") : -1;
    const base = corte < 0 ? sistema : sistema.slice(0, corte);
    const nombre = corte < 0 ? "" : sistema.slice(corte);
    const [inicio, vertical] = ["Datum", " vertical"];
    const resto = datum.slice((inicio + vertical).length);
    if (this.epsgBase.data !== base) this.epsgBase.data = base;
    if (this.epsgNombre.textContent !== nombre) this.epsgNombre.textContent = nombre;
    if (this.datumInicio.data !== inicio) this.datumInicio.data = inicio;
    if (this.datumVertical.textContent !== vertical) this.datumVertical.textContent = vertical;
    if (this.datumResto.data !== resto) this.datumResto.data = resto;
  }

  /** Paso de compactación de la barra (B1). 0 = textos completos. */
  private fijarCompacta(c: 0 | 1 | 2 | 3): void {
    const barra = $("barra-estado");
    if (c) barra.dataset.compacta = String(c);
    else delete barra.dataset.compacta;
    this.datumVertical.classList.toggle("solo-lectores", c > 0);
    this.epsgNombre.classList.toggle("solo-lectores", c > 0);
  }

  private fijarNivel(n: number): void {
    if (n === this.nivelBarra) return;
    this.nivelBarra = n;
    $("barra-estado").dataset.nivel = String(n);
    this.dibujarBarraEstado();
  }

  /** «Una línea si se puede»: primer paso de la escalera sin recortes en una sola línea. Si ninguno sirve, queda nivel 1 compacta 1. */
  private ajustarUnaLinea(min: number): boolean {
    const pasos: [number, 0 | 1 | 2 | 3][] = [[1, 1], [1, 2], [1, 3]];
    if (min === 0) pasos.unshift([0, 0]);
    delete $("barra-estado").dataset.envolver;
    for (const [n, c] of pasos) {
      this.fijarNivel(n);
      this.fijarCompacta(c);
      if (!this.barraDesborda() && this.lineasBarra() === 1) return true;
    }
    this.fijarCompacta(1);
    return false;
  }

  private tamanoEvaluado = "";
  /** E24b-D: la barra puede crecer al aparecer una coordenada, pero no se achica solo porque desaparezca. */
  private altoRetenido = 0;
  private claveAlto = "";

  /** Sin coordenada ni nivel en la clave: solo un cambio de selección, modelo, modo, marco, sistema, insignia, presentación o tamaño libera el alto. */
  private retenerAlto(): void {
    const barra = $("barra-estado");
    const sg = this.segmentos;
    const natural = barra.getBoundingClientRect().height;
    const clave = [barra.clientWidth, getComputedStyle(document.documentElement).fontSize, this.seleccion.join(), this.textoModelo, sg.modo.textContent, sg.marco.textContent, sg.epsg.textContent, sg.datum.textContent, $("estado-georef").textContent, this.presentacion].join("|");
    const retener = !this.presentacion && this.nivelFijoPrueba === null;
    this.altoRetenido = retener && clave === this.claveAlto ? Math.max(this.altoRetenido, natural) : natural;
    this.claveAlto = clave;
    if (retener && this.altoRetenido - natural > 0.5) barra.style.minHeight = `${this.altoRetenido}px`;
  }

  private tamanoBarra(): string {
    const r = $("barra-estado").getBoundingClientRect();
    return `${r.width}|${r.height}|${getComputedStyle(document.documentElement).fontSize}`;
  }

  private textoMarcoCompleto = "";
  private claveMarco = "";

  /** Segmento «Marco» (E24a §4.1): texto, o botón con menú si hay más de un marco. El botón se conserva para no perder el foco. */
  private pintarSegmentoMarco(): void {
    const sg = this.segmentos.marco;
    const marcos = this.paquete.marcos;
    const elegido = marcos.find((x) => x.id === this.marcoElegido) ?? null;
    const t = elegido ? textoMarco(elegido, marcos) : null;
    const varios = marcos.length > 1;
    const corta = this.nivelBarra >= 1;
    this.textoMarcoCompleto = elegido ? `${elegido.nombre} · ${elegido.id}` : "Marco: sin dato";
    const clave = `${elegido?.id ?? ""}|${t?.texto ?? ""}|${varios}|${corta}`;
    if (clave === this.claveMarco) return;
    this.claveMarco = clave;
    const cuerpo = [
      el("span", { class: corta ? "estado-pref solo-lectores" : "estado-pref" }, "Marco: "),
      t ? el("span", { class: t.mono ? "mono" : "" }, t.texto) : sinDato(),
    ];
    if (!varios) {
      sg.replaceChildren(...cuerpo);
      return;
    }
    let boton = sg.querySelector<HTMLButtonElement>("button");
    if (!boton) {
      const b = el("button", { type: "button", id: "estado-marco-boton", class: "marco-boton", "aria-haspopup": "menu", "aria-expanded": "false" });
      b.addEventListener("click", () => this.abrirSelectorMarco(b));
      sg.replaceChildren(b);
      boton = b;
    }
    boton.replaceChildren(...cuerpo, el("span", { "aria-hidden": "true" }, " ▾"));
  }

  private abrirSelectorMarco(boton: HTMLButtonElement): void {
    const items = itemsSelector(this.ctxGeo, this.paquete, this.marcoElegido).map((i) => ({
      etiqueta: i.etiqueta,
      marcado: i.marcado,
      motivo: i.motivo,
      accion: () => {
        this.marcoElegido = i.id; // solo cambia lo que dice el segmento; permisos y coordenadas son los del marco del modelo
        this.pintarBarraEstado();
      },
    }));
    abrirMenu(boton, "Marcos del paquete", items, "menu-marcos");
  }

  private tituloObservado = false;

  /** C-7 / R-12 (7d): con la cabecera de menos de 72 rem el título del modelo se reduce a «FX-L1 v1» (la insignia FIXTURE de la barra de estado ya informa); el título completo queda en el tooltip. */
  private pintarTitulo(): void {
    const t = $("titulo");
    const cfg = this.cfg;
    if (!cfg) return;
    const completo = cfg.titulo ?? `${cfg.linea} v${cfg.version}`;
    const rem = parseFloat(getComputedStyle(document.documentElement).fontSize) || 16;
    const corto = $("cabecera").getBoundingClientRect().width / rem < UMBRAL_TITULO_REM;
    const texto = corto ? `${cfg.linea} v${cfg.version}` : completo;
    if (t.textContent !== texto) t.textContent = texto;
    this.tituloCompleto = completo;
    if (!this.tituloObservado) {
      this.tituloObservado = true;
      adjuntarTooltip(t, () => (t.textContent === this.tituloCompleto ? "" : this.tituloCompleto), false);
      const marca = document.querySelector<HTMLElement>("#cabecera h1.marca");
      if (marca) adjuntarTooltip(marca, () => (marca.scrollWidth > marca.clientWidth ? marca.textContent ?? "" : ""), false); // C-7: la marca cede ancho con «…»; su nombre completo en el tooltip
      if (typeof ResizeObserver !== "undefined") new ResizeObserver(() => this.pintarTitulo()).observe($("cabecera"));
    }
  }

  private tituloCompleto = "";

  /** Nivel mínimo de la barra por ancho (umbrales en rem). */
  private nivelMinimoBarra(): number {
    const rem = parseFloat(getComputedStyle(document.documentElement).fontSize) || 16;
    const w = $("barra-estado").getBoundingClientRect().width / rem;
    return w < 48 ? 2 : w < 72 ? 1 : 0;
  }

  /** C-3: true si el texto de la selección o del modelo está recortado (el segmento o su `.trunc` desbordan). */
  private barraDesborda(): boolean {
    return [this.segmentos.sel, this.segmentos.modelo].some((seg) => [seg, ...seg.querySelectorAll<HTMLElement>(".trunc")].some((e) => e.scrollWidth > e.clientWidth));
  }

  pintarBarraEstado(): void {
    if (!this.segmentos.modo) this.iniciarBarraEstado();
    this.dibujarBarraEstado();
    if (this.ajustandoNivel) return;
    const sg = this.segmentos;
    const clave = `${$("barra-estado").clientWidth}|${sg.sel.textContent}|${this.claveModelo}|${$("estado-coord").textContent?.length}|${sg.modo.textContent}|${sg.marco.textContent}|${sg.epsg.textContent}|${sg.datum.textContent}|${$("estado-georef").textContent}|${getComputedStyle(document.documentElement).fontSize}`;
    if (clave === this.claveNivel) return; // sin cambios de ancho ni de contenido: no se fuerza layout en cada movimiento del cursor
    $("barra-estado").style.minHeight = ""; // el alto natural se mide sin la retención
    this.ajustandoNivel = true;
    try {
      // por cada nivel (desde el mínimo por ancho): primero con los segmentos truncables; si desbordan, con la barra envuelta (data-envolver:
      // #estado-sel y #estado-modelo no bajan de su contenido y saltan de línea); si aún desbordan, se sube el nivel. A nivel 0 no se envuelve (basta subir a 1).
      const barra = $("barra-estado");
      delete barra.dataset.ocultaModelo; // R-7: cada evaluación parte con todos los segmentos a la vista
      delete barra.dataset.ocultaSnap;
      delete barra.dataset.ocultaModo;
      this.marcarModoSoloLectores(barra, false);
      this.fijarCompacta(0);
      const min = this.nivelMinimoBarra();
      let n = this.nivelFijoPrueba ?? min;
      let enUnaLinea = false;
      if (this.nivelFijoPrueba === null && min < 2) {
        for (const s of barra.querySelectorAll(".seg-inicio-linea")) s.classList.remove("seg-inicio-linea");
        enUnaLinea = this.ajustarUnaLinea(min);
        n = 1;
      }
      let envolver = false;
      while (!enUnaLinea) {
        if (n !== this.nivelBarra) {
          this.nivelBarra = n;
          barra.dataset.nivel = String(n);
          this.dibujarBarraEstado();
        }
        if (envolver) barra.dataset.envolver = "";
        else delete barra.dataset.envolver;
        if (this.nivelFijoPrueba !== null || !this.barraDesborda()) break;
        if (n >= 1 && !envolver) {
          envolver = true;
          continue;
        }
        if (n >= 2) break;
        n++;
        envolver = false;
      }
      if (this.nivelFijoPrueba === null && !enUnaLinea) this.ocultarSegmentosEnteros(barra);
    } finally {
      this.ajustandoNivel = false;
    }
    this.marcarInicioDeLinea();
    this.retenerAlto();
    this.tamanoEvaluado = this.tamanoBarra();
    this.claveNivel = `${$("barra-estado").clientWidth}|${sg.sel.textContent}|${this.claveModelo}|${$("estado-coord").textContent?.length}|${sg.modo.textContent}|${sg.marco.textContent}|${sg.epsg.textContent}|${sg.datum.textContent}|${$("estado-georef").textContent}|${getComputedStyle(document.documentElement).fontSize}`;
  }

  // ---------------------------------------------------------------- R-3: popover de georreferencia
  private popGeo: HTMLElement | null = null;

  /** Insignia del estado (E24a §4.2): botón en los seis estados, con ícono y texto; abre un popover no modal. */
  private crearInsigniaGeoref(estado: EstadoGeorref): HTMLElement {
    const ok = estado === "EPSG_VALIDADO";
    const ins = insignia(ok ? "ok" : "aviso", ETIQUETA_ESTADO[estado], {}, { palabra: "", clase: ok ? "badge-ok" : "badge-aviso" });
    const atributos = { type: "button", id: "estado-georef", class: `${ins.className} estado-boton`, "aria-haspopup": "dialog", "aria-expanded": "false", "aria-label": ok ? null : `${ETIQUETA_ESTADO[estado]}. ${FRASE_NO_VALIDADA}` };
    const b = el("button", atributos, ...Array.from(ins.childNodes));
    b.addEventListener("click", () => (this.popGeo ? this.cerrarPopoverGeo(true) : this.abrirPopoverGeo()));
    return b;
  }

  private abrirPopoverGeo(): void {
    const b = document.getElementById("estado-georef");
    if (!b || this.popGeo) return;
    const ctx = this.ctxGeo;
    const ok = ctx.estado === "EPSG_VALIDADO";
    const ver = el("button", { type: "button" }, "Ver mensajes");
    const cerrar = el("button", { type: "button" }, "Cerrar");
    const ids = this.paquete.marcos.map((m) => m.id);
    const sinCorte = (t: string) => conIdsEnteros(t, ids).map((x) => (x.id ? el("span", { class: "sin-corte" }, x.texto) : x.texto));
    const pares = (filas: [string, string][], clase: string) => el("dl", { class: clase }, ...filas.flatMap(([k, v]) => [el("dt", {}, k), el("dd", {}, ...sinCorte(v))]));
    const pop = el(
      "div",
      { id: "popover-georef", role: "dialog", "aria-labelledby": "popover-georef-titulo", tabindex: "-1", class: ok ? "popover-georef popover-ok" : "popover-georef" },
      el("h2", { id: "popover-georef-titulo" }, ETIQUETA_ESTADO[ctx.estado]),
      ok ? null : el("p", {}, FRASE_NO_VALIDADA),
      pares(filasCajetin(ctx, this.georef ?? {}), "cajetin"),
      ...lineasVinculo(ctx).map((l) => el("p", {}, ...sinCorte(l))),
      el("h3", {}, "Qué permite este estado"),
      pares(filasPermisos(ctx.estado), "cajetin permisos"),
      el("div", { class: "popover-acciones" }, ver, cerrar),
    );
    ver.addEventListener("click", () => {
      this.cerrarPopoverGeo(false);
      this.abrirPanel("mensajes");
    });
    cerrar.addEventListener("click", () => this.cerrarPopoverGeo(true));
    pop.addEventListener("keydown", (e) => {
      if (e.key === "Escape") {
        e.preventDefault();
        e.stopPropagation();
        this.cerrarPopoverGeo(true);
      }
    });
    document.body.append(pop);
    this.popGeo = pop;
    b.setAttribute("aria-expanded", "true");
    // anclado sobre la insignia (la barra de estado está al pie): borde izquierdo alineado, sin salirse de la ventana
    const r = b.getBoundingClientRect();
    pop.style.left = `${Math.max(4, Math.min(r.left, window.innerWidth - pop.offsetWidth - 4))}px`;
    pop.style.bottom = `${Math.max(4, window.innerHeight - r.top + 4)}px`;
    pop.style.maxHeight = `${Math.max(0, r.top - 8)}px`; // cabe entre el borde superior y la insignia; el resto se desplaza
    pop.focus();
  }

  private cerrarPopoverGeo(devolverFoco: boolean): void {
    if (!this.popGeo) return;
    this.popGeo.remove();
    this.popGeo = null;
    const b = document.getElementById("estado-georef");
    b?.setAttribute("aria-expanded", "false");
    if (devolverFoco) b?.focus();
  }

  /** Líneas que ocupa la barra (segmentos visibles agrupados por la altura de su centro). */
  private lineasBarra(): number {
    const centros: number[] = [];
    for (const e of $("barra-estado").children) {
      if (!(e instanceof HTMLElement) || !e.getClientRects().length) continue;
      const r = e.getBoundingClientRect();
      const cy = r.top + r.height / 2;
      if (!centros.some((c) => Math.abs(c - cy) <= 4)) centros.push(cy);
    }
    return centros.length;
  }

  /** T2 (7e): true si algún `.seg` visible de la barra (o su `.trunc`) tiene el contenido cortado (scrollWidth > clientWidth + 1). */
  private hayCortes(): boolean {
    return [...$("barra-estado").querySelectorAll<HTMLElement>(".seg")].some((s) => s.getClientRects().length > 0 && [s, ...s.querySelectorAll<HTMLElement>(".trunc")].some((e) => e.getClientRects().length > 0 && e.scrollWidth > e.clientWidth + 1));
  }

  /** R-7 (7d) / T2 (7e): si aun con el nivel más corto la barra pasa del máximo de líneas (2; 4 con raíz > 16 px) o algún segmento queda cortado, se degrada en este orden y solo hasta que quepa:
   *  1) texto del modelo, 2) Snap, 3) el segmento de modo pasa de «Navegación · paneles ocultos» a «Navegación». Cada paso oculta ENTERO (display:none por CSS).
   *  E/N/EL, EPSG, datum, georreferencia y la insignia FIXTURE nunca se ocultan; nada queda a medias. */
  private ocultarSegmentosEnteros(barra: HTMLElement): void {
    const rem = parseFloat(getComputedStyle(document.documentElement).fontSize) || 16;
    const maxLineas = rem > 16.5 ? 4 : 2;
    const cabe = () => this.lineasBarra() <= maxLineas && !this.hayCortes();
    if (cabe()) return;
    barra.dataset.ocultaModelo = "";
    if (cabe()) return;
    barra.dataset.ocultaSnap = "";
    if (cabe()) return;
    barra.dataset.ocultaModo = "";
    this.marcarModoSoloLectores(barra, true);
  }

  /** T2 (7f): en estado degradado el sufijo «· paneles ocultos» pasa a `.solo-lectores` (fuera de la vista, dentro del árbol de accesibilidad). */
  private marcarModoSoloLectores(barra: HTMLElement, oculto: boolean): void {
    barra.querySelector(".modo-paneles")?.classList.toggle("solo-lectores", oculto);
  }

  /** C-10: el primer segmento de cada línea (la barra salta de línea) no lleva separador a su izquierda. Se repite hasta que las marcas se estabilizan (quitar un separador puede mover un segmento). */
  private marcarInicioDeLinea(): void {
    const segs = [...$("barra-estado").children].filter((e): e is HTMLElement => e instanceof HTMLElement && e.getClientRects().length > 0);
    for (let vuelta = 0; vuelta < 4; vuelta++) {
      let cambio = false;
      let cyPrev = -Infinity;
      for (const s of segs) {
        const r = s.getBoundingClientRect();
        const cy = r.top + r.height / 2;
        const primero = cy - cyPrev > 4; // centros alineados en una misma línea; otra línea queda >= 1 alto de segmento más abajo
        cyPrev = cy;
        if (s.classList.contains("seg-inicio-linea") !== primero) {
          s.classList.toggle("seg-inicio-linea", primero);
          cambio = true;
        }
      }
      if (!cambio) break;
    }
  }

  private dibujarBarraEstado(): void {
    const sg = this.segmentos;
    const g = this.georef;
    const modo = this.modoCoord();
    const c = this.cursorEstado ? this.aVista(this.cursorEstado) : null;
    if (c) this.coordCopia = c;
    // T2 (7e): «· paneles ocultos» va en su propio span para que la degradación lo pueda ocultar entero (data-oculta-modo)
    const modoBase = `${this.modo === "nav" ? "Navegación" : this.modo === "medir" ? "Medir" : "Boceto"}${this.nav.esOrtografica ? " · paralela" : ""}${this.xray ? " · Rayos X" : ""}`;
    const modoPaneles = this.panelesOcultos ? " · paneles ocultos" : "";
    const modoFin = this.presentacion ? " · presentación" : "";
    const poner = (nodo: HTMLElement, t: string) => {
      if (nodo.textContent !== t) nodo.textContent = t;
    };
    if (sg.modo.textContent !== modoBase + modoPaneles + modoFin) sg.modo.replaceChildren(modoBase, ...(modoPaneles ? [el("span", { class: "modo-paneles" + ("ocultaModo" in $("barra-estado").dataset ? " solo-lectores" : "") }, modoPaneles)] : []), modoFin);
    poner($("estado-coord"), textoBarraCoord(modo, c));
    sg.copiar.setAttribute("aria-label", TEXTO_COPIA[modo].boton);
    if (this.coordCopia) sg.copiar.removeAttribute("aria-disabled");
    poner(sg.snap, `Snap: ${this.snapModo}`);
    this.pintarSistema();
    this.pintarSegmentoMarco();
    // la insignia de georreferencia solo se reemplaza al cambiar de estado (es la única región viva de la barra)
    // C-8: sin modelo (error de carga) no hay dato que validar: segmento neutro «Georreferencia: sin dato», sin aviso
    const sinModelo = this.errorCarga && !this.modelo;
    const estadoGeo = sinModelo ? "sin" : this.ctxGeo.estado;
    if (this.georefEstado !== estadoGeo) {
      this.georefEstado = estadoGeo;
      this.cerrarPopoverGeo(false);
      const nueva =
        estadoGeo === "sin"
          ? el("span", { id: "estado-georef", class: "georef-sin-dato" }, "Georreferencia: ", sinDato())
          : this.crearInsigniaGeoref(this.ctxGeo.estado);
      const previo = document.getElementById("estado-georef");
      if (previo) previo.replaceWith(nueva);
      else sg["georef-lugar"].replaceChildren(nueva);
    }
    $("viewcube").hidden = sinModelo; // C-8: ViewCube (con su botón Inicio) no se ofrece sin modelo
    const corta = this.nivelBarra >= 1;
    // C-10: con el prefijo «Selección: » oculto (nivel >= 1) el texto visible dice «Sin selección» en vez de «ninguna»
    const textoSel = this.seleccion.length ? `${this.seleccion.length} · ${truncarMedio(this.seleccion[0])}` : corta ? "Sin selección" : "ninguna";
    (sg.sel.children[0] as HTMLElement).hidden = !corta;
    (sg.sel.querySelector(".estado-pref") as HTMLElement).className = corta ? "estado-pref solo-lectores" : "estado-pref";
    if (this.selTexto.data !== textoSel) this.selTexto.data = textoSel;
    const clave = `${this.nivelBarra}|${sinModelo ? "S" : ""}${g?.es_fixture ? 1 : 0}|${this.cfg?.linea ?? ""}|${this.params.version}|${this.modelo?.elementos.length ?? 0}`;
    if (clave !== this.claveModelo) {
      this.claveModelo = clave;
      // la insignia FIXTURE va primero y no se recorta; el texto cede ancho con puntos suspensivos y su valor completo sale en el tooltip
      const texto = sinModelo ? "Sin modelo" : g?.es_fixture || this.cfg ? `${this.cfg?.linea ?? ""} v${this.params.version} · ${this.modelo?.elementos.length ?? 0} elementos` : "";
      this.textoModelo = texto; // el tooltip conserva siempre el texto completo
      const corto = sinModelo ? texto : `v${this.params.version} · ${this.modelo?.elementos.length ?? 0} el.`;
      const mostrado = this.nivelBarra === 0 ? texto : this.nivelBarra === 1 ? (texto ? corto : "") : g?.es_fixture ? "" : sinModelo ? texto : texto ? `v${this.params.version}` : "";
      sg.modelo.replaceChildren(...(g?.es_fixture ? [insignia("fixture")] : []), ...(mostrado ? [el("span", { class: "trunc" }, mostrado)] : []));
    }
  }

  // ------------------------------------------------------------------ ganchos de prueba (solo MODE=test)
  instalarGanchos(): void {
    const self = this;
    (window as any).__jej = {
      get listo() { return !!self.modelo; },
      estado() {
        const cam = self.esc.camara;
        const m = self.modelo?.marco;
        return {
          linea: self.params.linea,
          version: self.params.version,
          seleccion: [...self.seleccion],
          elementos: self.modelo?.elementos.length ?? 0,
          modo: self.modo,
          camara: {
            pos: m ? m.worldAProyectado([cam.position.x, cam.position.y, cam.position.z]) : null,
            mira: m ? m.worldAProyectado([self.nav.target.x, self.nav.target.y, self.nav.target.z]) : null,
            dir: (() => { const d = self.nav.pos.clone().sub(self.nav.target).normalize(); return [d.x, d.y, d.z]; })(),
            proyeccion: self.nav.esOrtografica ? "ortografica" : "perspectiva",
          },
          xray: self.xray,
          presentacion: self.presentacion,
          rendersTotales: self.esc.renders,
        };
      },
      fijarNivelBarra(n: number | null) { self.nivelFijoPrueba = n; self.claveNivel = ""; self.pintarBarraEstado(); },
      aPantalla: (e: number, n: number, el: number) => self.aPantalla([e, n, el]),
      centroElemento(id: string) {
        const b = self.bboxDeIds([id]);
        if (!b || !self.modelo) return null;
        const c = [(b.min[0] + b.max[0]) / 2, (b.min[1] + b.max[1]) / 2, (b.min[2] + b.max[2]) / 2] as Vec3;
        return self.modelo.marco.worldAProyectado(c);
      },
      enfocar(id: string) {
        const b = self.bboxDeIds([id]);
        if (b) self.nav.encuadrar(b);
        return !!b;
      },
      /** Selecciona por jej_id como lo haría un clic en 3D (pruebas de sincronía). */
      seleccionar: (ids: string[]) => self.seleccionar(ids),
      ultimaMedicion: () => self.medActual,
      /** Puntos de medición (m proyectados): el primero ya pulsado (si falta el segundo) y los extremos de la última medición (R-8: comprobar el enganche). */
      puntosMedicion: () => ({ pendientes: self.medPuntos.map((p) => [...p]), n: self.mediciones.length, ultima: self.medActual ? { a: [...self.medActual.a], b: [...self.medActual.b] } : null }),
      mediciones: () => ({ lista: [...self.mediciones], texto: formatoTecnico(self.mediciones) }),
      boceto: () => self.exportarBoceto(),
      fijarCursorBoceto(p: Vec3) { self.cursorBoceto = p; },
      aplicarEntrada: (t: string) => self.aplicarEntradaNumerica(t),
      cache: () => self.cache.claves(),
      peticionesGlb: () => [...peticionesGlb],
      capasVisibles: () => (self.modelo ? [...self.modelo.capas].filter(([, c]) => c.mesh.visible).map(([k]) => k) : []),
      opacidades: () => (self.modelo ? Object.fromEntries([...self.modelo.capas].map(([k, c]) => [k, (c.mesh.material as THREE.MeshStandardMaterial).opacity])) : {}),
      cargarVersion: (n: number) => self.cargarVersion(n),
      /** Ejecuta un comando del registro por su id (cinta, teclado y ayuda llaman al mismo punto). */
      ejecutar: (id: string) => self.ejecutar(id),
      /** Prueba de D6: marca o desmarca un comando como «sin implementar» (la cinta lo oculta). */
      ocultarComando: (id: string, oculto: boolean) => {
        if (oculto) self.noImplementados.add(id);
        else self.noImplementados.delete(id);
        self.cinta.refrescar();
      },
      mensajes: () => ({ lista: this.mensajes.todos.map((m) => ({ ...m })), sinLeer: this.mensajes.sinLeer }),
      registrarMensaje: (nivel: "error" | "aviso" | "ok" | "info", origen: string, texto: string) => this.mensajes.registrar({ nivel, origen, texto }),
      shell: () => ({ layout: JSON.parse(JSON.stringify(self.shell.layout)), visibles: self.shell.visibles(), lienzo: self.shell.lienzo, hoja: self.shell.hoja, invalido: self.shell.layoutInvalido }),
      /** Frustum de la cámara activa y tamaño del lienzo (prueba de redimensión, v3 T5). */
      frustum() {
        const c = self.esc.camara;
        const f = c instanceof THREE.OrthographicCamera ? { left: c.left, right: c.right, top: c.top, bottom: c.bottom } : null;
        return { ortografica: !!f, frustum: f, aspectoPersp: self.esc.persp.aspect, ancho: self.esc.canvas.clientWidth, alto: self.esc.canvas.clientHeight };
      },
      /** Solo para el control negativo de T5: apaga la reaplicación del frustum al redimensionar (comportamiento de v2). */
      reaplicarAlRedimensionar(on: boolean) { self.esc.alRedimensionar = on ? () => self.nav.aplicar() : null; },
      /** Render síncrono y contadores de three (llamadas, triángulos, geometrías): base de las pruebas de rendimiento deterministas. */
      rendererInfo() {
        self.esc.renderAhora();
        const i = self.esc.renderer.info;
        return { calls: i.render.calls, triangles: i.render.triangles, geometries: i.memory.geometries, textures: i.memory.textures };
      },
      coloreo: () => ({
        activo: !!self.modelo && hayColoreo(self.modelo),
        atributo: self.atributoColor,
        clasif: self.clasif ? { tipo: self.clasif.tipo, clases: self.clasif.clases, sinDato: self.clasif.sinDato, total: self.clasif.total } : null,
        capas: self.modelo
          ? Object.fromEntries([...self.modelo.capas].map(([k, c]) => [k, { color: (c.mesh.material as THREE.MeshStandardMaterial).color.getHexString(), vertexColors: (c.mesh.material as THREE.MeshStandardMaterial).vertexColors }]))
          : {},
      }),
      colorDePieza(id: string) {
        const m = self.modelo;
        if (!m) return null;
        for (const c of m.capas.values()) {
          const r = c.rangos.find((x) => x.jej_id === id);
          const attr = c.mesh.geometry.getAttribute("color");
          if (!r || !attr || !(c.mesh.material as THREE.MeshStandardMaterial).vertexColors) continue;
          const v = c.mesh.geometry.getIndex()!.getX(r.ini * 3);
          return [attr.getX(v), attr.getY(v), attr.getZ(v)].map((x) => Math.round(x * 255));
        }
        return null;
      },
      corte: () => ({ activo: self.corteActivo, planos: self.cortePlanos.length, caja: self.corteCaja, planosClip: self.modelo ? [...self.modelo.capas.values()].map((c) => (c.mesh.material as THREE.Material).clippingPlanes?.length ?? 0) : [] }),
      comparacion: () => ({ estado: self.cmp.estado, errores: [...self.cmp.errores], fila: self.cmp.fila }),
      aplicarComparacionJson: (j: unknown) => self.aplicarComparacionJson(j),
      vistasUsuario: () => self.vistasUsuario.map((v) => ({ ...v, miniatura: v.miniatura.length })),
      mostrarPropiedades: (e: ElementoModelo) => self.mostrarPropiedades(e),
      mostrarEstructura: (elementos: any[]) => self.estructura.mostrar(elementos, self.cfg?.capas ?? []),
      colorToken: (n: string) => colorToken(n).getHexString(),
      colorearPor: (k: string | null) => self.colorearPor(k),
      tokenDeComparacion: (cat: string) => (TOKEN as Record<string, string>)[cat],
    };
  }
}
