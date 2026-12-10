// Aplicación del visor reconstruido: une escena, carga, picking, navegación, medición, capas, caché y boceto.
import * as THREE from "three";
import { Escena } from "../scene/escena";
import { CadNav } from "../nav/cadnav";
import { ViewCube } from "../nav/viewcube";
import { bboxDe, type BBox, type V3 } from "../nav/vistas";
import { cargarModelo, liberar, peticionesGlb, type ElementoModelo, type ModeloCargado, type SceneConfig } from "../models/glb";
import { construirResalte, pickear } from "../models/picking";
import { CacheLru } from "./cache";
import { medir, type Medicion } from "../medir/medicion";
import { aplicarEntrada, parsearEntrada } from "../sketch/entrada-numerica";
import { aplicarRestriccion, intersectarPlano, type PlanoTrabajo, type Restriccion } from "../sketch/restricciones";
import { buscarSnap, type ModoSnap } from "../sketch/snap";
import { Boceto } from "../sketch/boceto";
import type { Marco, Vec3 } from "../geo-core/geo";

const BASE = "/datos";
type Modo = "nav" | "medir" | "boceto";

const $ = <T extends HTMLElement>(id: string): T => document.getElementById(id) as T;
const fmt = (v: number, d = 3) => v.toFixed(d);

export interface Parametros {
  linea: string;
  version: number;
  vista: string | null;
  pieza: string | null;
  georef: "fx" | "validada";
}

export class App {
  esc: Escena;
  nav: CadNav;
  cube: ViewCube;
  cache = new CacheLru<ModeloCargado>(3, (m) => liberar(m));
  modelo: ModeloCargado | null = null;
  cfg: SceneConfig | null = null;
  georef: any = null;
  seleccion: string[] = [];
  modo: Modo = "nav";
  xray = false;
  panelesOcultos = false;
  versiones: number[] = [];
  medPuntos: Vec3[] = [];
  medActual: Medicion | null = null;
  // boceto
  boceto: Boceto | null = null;
  herramienta: "Ruta" | "Nota" = "Ruta";
  snapModo: ModoSnap = "Auto";
  plano: PlanoTrabajo = "A";
  restriccion: Restriccion = "ninguna";
  pendientePct: number | null = null;
  diametro = 110;
  ignorarFondo = false;
  cursorBoceto: Vec3 | null = null;
  cursorSnap = "";
  mensajeBoceto = "";
  private ovResalte = new THREE.Group();
  private ovMedir = new THREE.Group();
  private ovBoceto = new THREE.Group();
  private cursorEstado: Vec3 | null = null;
  private cargaId = 0;

  constructor(private params: Parametros) {
    const canvas = $<HTMLCanvasElement>("lienzo");
    this.esc = new Escena(canvas);
    this.esc.overlay.add(this.ovResalte, this.ovMedir, this.ovBoceto);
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
    this.nav.aplicar();
    this.conectarEventos(canvas);
    this.construirBarraCad();
    this.pintarBarraEstado();
  }

  // ------------------------------------------------------------------ carga
  async iniciar(): Promise<void> {
    const v = await (await fetch(`${BASE}/versiones.json`)).json();
    this.versiones = v.versiones;
    await this.cargarVersion(this.params.version, true);
    if (this.params.vista) this.aplicarVistaPorClave(this.params.vista);
    if (this.params.pieza && this.modelo?.porId.has(this.params.pieza)) this.seleccionar(this.expandirGrupo(this.params.pieza));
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
    let m = this.cache.get(clave);
    const cfg: SceneConfig = await (await fetch(`${BASE}/scene-config-v${n}.json`)).json();
    this.georef = await (await fetch(`${BASE}/${this.params.georef === "validada" ? "georef-validada.json" : cfg.georeference}`)).json();
    if (!m) {
      this.progreso(0);
      m = await cargarModelo(BASE, cfg, this.marcoGeo(), (f) => this.progreso(f));
      this.cache.set(clave, m);
    } else {
      $("carga").hidden = true;
    }
    if (id !== this.cargaId) return; // llegó otra carga más reciente
    this.montar(m, cfg, primera);
  }

  private marcoGeo(): Marco {
    const o = this.georef.origen;
    return { e0_m: o.e_m, n0_m: o.n_m, h0_m: o.el_m, rotacion_deg: this.georef.rotacion_deg, factor_escala: this.georef.factor_escala };
  }

  private montar(m: ModeloCargado, cfg: SceneConfig, primera: boolean): void {
    if (this.modelo) for (const c of this.modelo.capas.values()) this.esc.raiz.remove(c.mesh);
    this.modelo = m;
    this.cfg = cfg;
    this.params.version = cfg.version;
    for (const c of m.capas.values()) this.esc.raiz.add(c.mesh);
    this.aplicarXray();
    this.seleccionar([]);
    this.limpiarMedicion();
    this.boceto = new Boceto(`jej.boceto.${cfg.linea}`);
    this.redibujarBoceto();
    $("titulo").textContent = cfg.titulo ?? `${cfg.linea} v${cfg.version}`;
    this.pintarVersiones();
    this.pintarCapas();
    this.pintarVistas();
    this.pintarBoceto();
    this.pintarMedicion();
    this.pintarBarraEstado();
    if (primera) this.nav.encuadrar(m.bbox);
    this.actualizarUrl();
    this.esc.pedirRender();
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

  private impactoEnNdc(ndc: THREE.Vector2) {
    return this.modelo ? pickear(this.modelo, this.rayo(ndc)) : null;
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

  private alCambiarCamara(): void {
    this.cube?.actualizar();
    this.pintarBarraEstado();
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
    const k = e.key;
    const K = k.length === 1 ? k.toUpperCase() : k;
    if (this.modo === "boceto") {
      const consumida = this.teclaBoceto(K, e);
      if (consumida) {
        e.preventDefault();
        return;
      }
    }
    switch (K) {
      case "Z": this.zoomExtension(); break;
      case "F": this.enfocarSeleccion(); break;
      case "1": case "2": case "3": case "0": this.nav.preset(K); break;
      case "P": this.nav.alternarProyeccion(); this.pintarBarraCad(); break;
      case "M": this.fijarModo(this.modo === "medir" ? "nav" : "medir"); break;
      case "D": this.fijarModo(this.modo === "boceto" ? "nav" : "boceto"); break;
      case "X": this.xray = !this.xray; this.aplicarXray(); this.pintarBarraCad(); this.pintarBarraEstado(); break;
      case "H": this.alternarPaneles(); break;
      case "?": this.alternarAyuda(); break;
      case "Escape":
        if (this.modo === "medir") this.limpiarMedicion();
        else this.seleccionar([]);
        this.cerrarAyuda();
        break;
      default: return;
    }
    e.preventDefault();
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
    this.modo = m;
    if (m !== "medir") this.limpiarMedicion();
    if (m !== "boceto") {
      this.boceto?.cancelar();
      this.cursorBoceto = null;
    }
    this.redibujarBoceto();
    this.pintarBarraCad();
    this.pintarMedicion();
    this.pintarBoceto();
  }

  alternarPaneles(): void {
    this.panelesOcultos = !this.panelesOcultos;
    for (const id of ["panel-izq", "panel-der"]) $(id).hidden = this.panelesOcultos;
    if (this.panelesOcultos) document.getElementById("app")!.dataset.paneles = "ocultos";
    else delete document.getElementById("app")!.dataset.paneles;
    this.pintarBarraEstado();
    this.esc.redimensionar();
    this.pintarBarraCad();
  }

  private alternarAyuda(): void {
    const a = $("ayuda");
    a.hidden = !a.hidden;
    if (!a.hidden) {
      a.innerHTML = `<h2>Ayuda: atajos del visor</h2>
        <p>Rueda: zoom hacia el cursor · Botón central: desplazar · Shift+central: orbitar · Izquierdo: orbitar · Shift/Ctrl+izquierdo o derecho: desplazar · Doble clic en pieza: enfocar · Doble clic central: zoom extensión.</p>
        <p><b>Z</b> zoom extensión · <b>F</b> enfocar selección · <b>1</b> planta · <b>2</b> frontal · <b>3</b> lateral · <b>0</b> iso SO · <b>P</b> perspectiva/paralela · <b>M</b> medir · <b>X</b> rayos X · <b>H</b> ocultar paneles · <b>D</b> boceto · <b>?</b> ayuda · <b>Esc</b> cancelar.</p>
        <p>En modo boceto: <b>A/H/V</b> plano de trabajo, <b>E/N/Z</b> restricción de eje, <b>O</b> orto, <b>Q</b> perpendicular, <b>Tab</b> entrada numérica, <b>Backspace</b> deshacer punto, <b>Enter</b> cerrar, <b>Esc</b> cancelar.</p>
        <p>Entrada numérica: <code>3.5</code> largo · <code>-1%</code> pendiente · <code>EL 99.9</code> cota · <code>dE dN dZ</code> incremento · <code>E N EL</code> absoluto.</p>
        <button id="cerrar-ayuda">Cerrar</button>`;
      $("cerrar-ayuda").addEventListener("click", () => this.cerrarAyuda());
    }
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
    for (const m of [...this.ovResalte.children]) {
      this.ovResalte.remove(m);
      (m as THREE.Mesh).geometry.dispose();
    }
    if (this.modelo && ids.length) for (const m of construirResalte(this.modelo, ids)) this.ovResalte.add(m);
    this.pintarPropiedades();
    this.esc.pedirRender();
    this.actualizarUrl();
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

  // ------------------------------------------------------------------ medición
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
    });
  }

  private clicMedir(e: PointerEvent): void {
    const s = this.snapEn(e);
    if (!s) return;
    const p = this.aProyectado(s.punto);
    if (this.medPuntos.length >= 2) this.limpiarMedicion();
    this.medPuntos.push(p);
    if (this.medPuntos.length === 2) this.medActual = medir(this.medPuntos[0], this.medPuntos[1]);
    this.dibujarMedicion();
    this.pintarMedicion();
  }

  limpiarMedicion(): void {
    this.medPuntos = [];
    this.medActual = null;
    this.dibujarMedicion();
    this.pintarMedicion();
  }

  private dibujarMedicion(): void {
    for (const o of [...this.ovMedir.children]) {
      this.ovMedir.remove(o);
      (o as THREE.Line).geometry?.dispose();
    }
    if (!this.modelo || !this.medPuntos.length) return this.esc.pedirRender();
    const pts = this.medPuntos.map((p) => this.aWorld(p));
    const mat = new THREE.LineBasicMaterial({ color: 0xff8a00, depthTest: false });
    if (pts.length === 2) this.ovMedir.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts), mat));
    const puntos = new THREE.Points(
      new THREE.BufferGeometry().setFromPoints(pts),
      new THREE.PointsMaterial({ color: 0xff8a00, size: 9, sizeAttenuation: false, depthTest: false }),
    );
    this.ovMedir.add(puntos);
    this.esc.pedirRender();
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
      modo, ignorarFondo: this.ignorarFondo,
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

  private teclaBoceto(K: string, e: KeyboardEvent): boolean {
    const b = this.boceto;
    if (!b) return false;
    switch (K) {
      case "A": case "H": case "V": this.plano = K as PlanoTrabajo; break;
      case "E": case "N": case "Z": this.restriccion = this.restriccion === K ? "ninguna" : (K as Restriccion); break;
      case "O": this.restriccion = this.restriccion === "orto" ? "ninguna" : "orto"; break;
      case "Q": this.restriccion = this.restriccion === "perp" ? "ninguna" : "perp"; break;
      case "Tab": ($("entrada-num") as HTMLInputElement)?.focus(); break;
      case "Backspace": b.retroceder(); break;
      case "Enter": b.cerrar(); break;
      case "Escape": b.cancelar(); break;
      default: return false;
    }
    void e;
    this.redibujarBoceto();
    this.pintarBoceto();
    return true;
  }

  /** Aplica el texto de la entrada numérica como siguiente punto. */
  aplicarEntradaNumerica(texto: string): string {
    const b = this.boceto;
    if (!b || !this.modelo) return "sin modelo";
    const e = parsearEntrada(texto);
    if (e.tipo === "invalida") return `Entrada inválida: ${e.motivo}`;
    const prev = this.ultimoPunto();
    const cursor = this.cursorBoceto ?? prev;
    let p: Vec3 | null = null;
    if (!prev) {
      if (e.tipo === "absoluto") p = e.p;
      else return "El primer punto debe ser absoluto (E N EL) o un clic";
    } else if (cursor) {
      p = aplicarEntrada(e, { prev, cursor });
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
    return this.boceto.exportar({
      linea: this.cfg.linea.toLowerCase(),
      modelo: `${this.cfg.linea.toLowerCase()}-v${this.cfg.version}`,
      camara: { pos, mira },
      georeference_id: this.georef?.id ?? null,
      estado_georreferencia: this.georef?.validacion?.estado ?? "PENDIENTE",
      modelo_version: this.cfg.version,
    });
  }

  private redibujarBoceto(): void {
    for (const o of [...this.ovBoceto.children]) {
      this.ovBoceto.remove(o);
      (o as THREE.Line).geometry?.dispose();
    }
    if (!this.modelo || !this.boceto) return this.esc.pedirRender();
    const linea = (pts: Vec3[], color: number) => {
      if (pts.length < 2) return;
      this.ovBoceto.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints(pts.map((p) => this.aWorld(p))), new THREE.LineBasicMaterial({ color, depthTest: false })));
    };
    const puntos = (pts: Vec3[], color: number, size = 8) => {
      if (!pts.length) return;
      this.ovBoceto.add(new THREE.Points(new THREE.BufferGeometry().setFromPoints(pts.map((p) => this.aWorld(p))), new THREE.PointsMaterial({ color, size, sizeAttenuation: false, depthTest: false })));
    };
    for (const el of this.boceto.elementos) {
      if (el.tipo === "Ruta") linea(el.puntos, 0x00a86b);
      puntos(el.puntos, el.tipo === "Nota" ? 0xe6c200 : 0x00a86b);
    }
    const a = this.boceto.activo;
    if (a) {
      linea(a.puntos, 0xff8a00);
      puntos(a.puntos, 0xff8a00);
      if (this.cursorBoceto && a.puntos.length) linea([a.puntos[a.puntos.length - 1], this.cursorBoceto], 0x888888);
    }
    if (this.modo === "boceto" && this.cursorBoceto) {
      const color = { "vértice": 0xffd400, eje: 0x00c853, cara: 0x2979ff, "plano de trabajo": 0x9e9e9e }[this.cursorSnap] ?? 0x9e9e9e;
      puntos([this.cursorBoceto], color, 11);
    }
    this.esc.pedirRender();
  }

  // ------------------------------------------------------------------ interfaz
  private construirBarraCad(): void {
    this.pintarBarraCad();
  }

  private pintarBarraCad(): void {
    const b = (k: string, texto: string, titulo: string, activo = false) =>
      `<button data-cad="${k}" title="${titulo}" aria-label="${texto}: ${titulo}" aria-pressed="${activo}">${texto}</button>`;
    $("barra-cad").innerHTML =
      b("Z", "⤢ Z", "Zoom extensión (Z)") +
      b("F", "◎ F", "Enfocar selección (F)") +
      b("1", "1 Planta", "Vista planta (1)") +
      b("2", "2 Frontal", "Vista frontal (2)") +
      b("3", "3 Lateral", "Vista lateral (3)") +
      b("0", "0 Iso SO", "Vista isométrica SO (0)") +
      b("P", this.nav.esOrtografica ? "P Paralela" : "P Perspectiva", "Proyección (P)", this.nav.esOrtografica) +
      b("M", "M Medir", "Medir (M)", this.modo === "medir") +
      b("X", "X Rayos X", "Rayos X (X)", this.xray) +
      b("H", "H Paneles", "Ocultar paneles (H)", this.panelesOcultos) +
      b("D", "D Boceto", "Modo boceto (D)", this.modo === "boceto") +
      b("?", "? Ayuda", "Ayuda (?)");
    for (const el of document.querySelectorAll<HTMLButtonElement>("#barra-cad button")) {
      el.addEventListener("click", () => {
        this.esc.canvas.focus();
        window.dispatchEvent(new KeyboardEvent("keydown", { key: el.dataset.cad! }));
      });
    }
  }

  private pintarVersiones(): void {
    $("versiones").innerHTML = this.versiones
      .map((v) => `<button data-v="${v}" aria-pressed="${v === this.params.version}" title="${v > 2 ? "Copia FIXTURE para probar el caché" : "Versión " + v}">v${v}</button>`)
      .join("");
    for (const el of document.querySelectorAll<HTMLButtonElement>("#versiones button")) {
      el.addEventListener("click", () => void this.cargarVersion(Number(el.dataset.v)));
    }
  }

  private pintarCapas(): void {
    if (!this.cfg || !this.modelo) return;
    $("capas").innerHTML =
      `<h2>Capas</h2>` +
      this.cfg.capas
        .map((c) => {
          const vis = this.modelo!.capas.get(c.k)?.mesh.visible ?? true;
          return `<label class="fila"><input type="checkbox" data-capa="${c.k}" ${vis ? "checked" : ""}/> <span class="swatch" style="background:${c.color}"></span> ${c.label}</label>`;
        })
        .join("") +
      `<label class="fila"><input type="checkbox" id="ignorar-fondo" ${this.ignorarFondo ? "checked" : ""}/> Ignorar fondo en snap</label>`;
    for (const el of document.querySelectorAll<HTMLInputElement>("#capas input[data-capa]")) {
      el.addEventListener("change", () => {
        const c = this.modelo!.capas.get(el.dataset.capa!);
        if (c) c.mesh.visible = el.checked;
        this.esc.pedirRender();
      });
    }
    $("ignorar-fondo").addEventListener("change", (ev) => (this.ignorarFondo = (ev.target as HTMLInputElement).checked));
  }

  private pintarVistas(): void {
    if (!this.cfg) return;
    $("vistas").innerHTML =
      `<h2>Vistas guardadas</h2>` +
      this.cfg.vistas.map((v) => `<div class="fila"><button data-vista="${v.k}">${v.label}</button></div>`).join("");
    for (const el of document.querySelectorAll<HTMLButtonElement>("#vistas button")) {
      el.addEventListener("click", () => this.aplicarVistaPorClave(el.dataset.vista!));
    }
  }

  private pintarPropiedades(): void {
    const cont = $("propiedades");
    if (!this.modelo || !this.seleccion.length) {
      cont.innerHTML = `<h2>Propiedades</h2><p>Haz clic en una pieza.</p>`;
      return;
    }
    const e: ElementoModelo = this.modelo.porId.get(this.seleccion[0])!;
    const filas = Object.entries(e.props)
      .filter(([k]) => k !== "grupo")
      .map(([k, v]) => `<tr><td>${k}</td><td class="mono">${Array.isArray(v) ? v.map((x) => (typeof x === "number" ? x.toFixed(3) : x)).join(", ") : String(v)}</td></tr>`)
      .join("");
    cont.innerHTML = `<h2>Propiedades</h2>
      <p><b id="prop-id">${e.jej_id}</b></p>
      <p>${e.desc}</p>
      <table class="props"><tr><td>tipo</td><td>${e.tipo}</td></tr><tr><td>capa</td><td>${e.capa}</td></tr>
      <tr><td>nodo GLB (etiqueta)</td><td>${e.nodo}</td></tr><tr><td>ifc_guid</td><td class="mono">${e.ifc_guid ?? "—"}</td></tr>${filas}</table>
      ${this.seleccion.length > 1 ? `<p>Grupo: ${this.seleccion.join(", ")}</p>` : ""}`;
  }

  private pintarMedicion(): void {
    const cont = $("medicion");
    const m = this.medActual;
    cont.innerHTML = `<h2>Medición ${this.modo === "medir" ? "(activa: haz 2 clics)" : "(M)"}</h2>` +
      (m
        ? `<table class="props mono" id="resultado-medicion">
            <tr><td>Distancia 3D</td><td>${fmt(m.L3d_m)} m</td></tr><tr><td>Horizontal</td><td>${fmt(m.Lh_m)} m</td></tr>
            <tr><td>ΔE</td><td>${fmt(m.dE_m)} m</td></tr><tr><td>ΔN</td><td>${fmt(m.dN_m)} m</td></tr>
            <tr><td>ΔZ</td><td>${fmt(m.dZ_m)} m</td></tr><tr><td>Pendiente</td><td>${m.pend_pct === null ? "—" : fmt(m.pend_pct, 2) + " %"}</td></tr></table>`
        : `<p>${this.medPuntos.length === 1 ? "Segundo punto…" : "Sin medición."}</p>`);
  }

  private pintarBoceto(): void {
    const cont = $("boceto");
    if (this.modo !== "boceto") {
      cont.innerHTML = `<h2>Boceto (D)</h2><p>${this.boceto?.elementos.length ?? 0} elemento(s) guardado(s) en este navegador.</p>`;
      return;
    }
    const b = this.boceto!;
    const bt = (id: string, txt: string, on: boolean) => `<button data-bt="${id}" aria-pressed="${on}">${txt}</button>`;
    cont.innerHTML = `<h2>Boceto 3D</h2>
      <div class="fila">${bt("Ruta", "Ruta", this.herramienta === "Ruta")}${bt("Nota", "Nota", this.herramienta === "Nota")}
        <select id="sel-snap" aria-label="Modo de snap">${["Auto", "Eje", "Superficie"].map((s) => `<option ${s === this.snapModo ? "selected" : ""}>${s}</option>`).join("")}</select></div>
      <div class="fila">Plano: ${(["A", "H", "V"] as const).map((p) => bt("plano-" + p, p, this.plano === p)).join("")}</div>
      <div class="fila">Restricción: ${[["E", "E"], ["N", "N"], ["Z", "Z"], ["perp", "⟂"], ["orto", "Orto"]].map(([r, t]) => bt("rest-" + r, t, this.restriccion === r)).join("")}</div>
      <div class="fila"><label>Pendiente <select id="sel-pend" aria-label="Pendiente predefinida">${[["", "—"], ["0", "0 %"], ["-0.5", "−0,5 %"], ["-1", "−1 %"], ["-2", "−2 %"], ["1", "+1 %"]].map(([v, t]) => `<option value="${v}" ${(this.pendientePct === null ? "" : String(this.pendientePct)) === v ? "selected" : ""}>${t}</option>`).join("")}</select></label>
        <label>Ø <select id="sel-diam" aria-label="Diámetro (mm)">${[63, 90, 110, 160, 200].map((d) => `<option ${d === this.diametro ? "selected" : ""}>${d}</option>`).join("")}</select> mm</label></div>
      <div class="fila"><label>⌨ <input type="text" id="entrada-num" placeholder="3.5 · -1% · EL 99.9 · dE dN dZ" aria-label="Entrada numérica"/></label></div>
      <div class="fila"><input type="text" id="nota-texto" placeholder="Texto de la nota" aria-label="Texto de la nota"/></div>
      <p id="msg-boceto" role="status">${this.mensajeBoceto || b.mensaje}</p>
      <p class="mono">Ruta activa: ${b.activo ? b.activo.puntos.length + " punto(s)" : "—"}${this.cursorBoceto ? ` · cursor ${this.cursorBoceto.map((v) => v.toFixed(3)).join(", ")} (${this.cursorSnap})` : ""}</p>
      <ul class="lista" id="lista-boceto">${b.elementos.map((e) => `<li>#${e.id} ${e.tipo}${e.texto ? ": " + e.texto : ""} · ${e.puntos.length} pt <button data-del="${e.id}" aria-label="Borrar elemento ${e.id}">✕</button></li>`).join("")}</ul>
      <div class="fila"><button id="exportar-boceto">Exportar JSON</button><button id="limpiar-boceto">Limpiar</button></div>`;
    for (const el of cont.querySelectorAll<HTMLButtonElement>("button[data-bt]")) {
      el.addEventListener("click", () => {
        const id = el.dataset.bt!;
        if (id === "Ruta" || id === "Nota") this.herramienta = id;
        else if (id.startsWith("plano-")) this.plano = id.slice(6) as PlanoTrabajo;
        else if (id.startsWith("rest-")) this.restriccion = (this.restriccion === id.slice(5) ? "ninguna" : id.slice(5)) as Restriccion;
        this.pintarBoceto();
      });
    }
    $("sel-snap").addEventListener("change", (ev) => (this.snapModo = (ev.target as HTMLSelectElement).value as ModoSnap));
    $("sel-pend").addEventListener("change", (ev) => {
      const v = (ev.target as HTMLSelectElement).value;
      this.pendientePct = v === "" ? null : Number(v);
    });
    $("sel-diam").addEventListener("change", (ev) => (this.diametro = Number((ev.target as HTMLSelectElement).value)));
    const campo = $("entrada-num") as HTMLInputElement;
    campo.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter") {
        this.mensajeBoceto = this.aplicarEntradaNumerica(campo.value);
        if (!this.mensajeBoceto) campo.value = "";
        this.pintarBoceto();
        ($("entrada-num") as HTMLInputElement).focus();
      }
    });
    for (const el of cont.querySelectorAll<HTMLButtonElement>("button[data-del]")) {
      el.addEventListener("click", () => {
        this.boceto!.borrar(Number(el.dataset.del));
        this.redibujarBoceto();
        this.pintarBoceto();
      });
    }
    $("exportar-boceto").addEventListener("click", () => this.descargarBoceto());
    $("limpiar-boceto").addEventListener("click", () => {
      this.boceto!.limpiar();
      this.redibujarBoceto();
      this.pintarBoceto();
    });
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

  pintarBarraEstado(): void {
    const g = this.georef;
    const epsg = g?.crs_horizontal?.epsg ?? null;
    const datum = g?.crs_vertical?.modelo_geoide ?? (g?.crs_vertical?.epsg ? `EPSG:${g.crs_vertical.epsg}` : null);
    const validada = g?.validacion?.estado === "VALIDADO";
    const c = this.cursorEstado;
    $("barra-estado").innerHTML = [
      `<span id="estado-coord" class="mono">${c ? `E ${fmt(c[0])} · N ${fmt(c[1])} · EL ${fmt(c[2])} m` : "E — · N — · EL —"}</span>`,
      `<span id="estado-epsg">EPSG: ${epsg ?? "sin dato"}</span>`,
      `<span id="estado-datum">Datum vertical: ${datum ?? "sin dato"}</span>`,
      validada
        ? `<span class="badge-ok" id="estado-georef">✔ Georreferencia validada</span>`
        : `<span class="badge-aviso" id="estado-georef" role="status">⚠ Georreferencia NO validada</span>`,
      g?.es_fixture || this.cfg ? `<span id="estado-modelo">${this.cfg?.linea ?? ""} v${this.params.version} · ${this.modelo?.elementos.length ?? 0} elementos${g?.es_fixture ? " · FIXTURE" : ""}</span>` : "",
      `<span id="estado-modo">${this.modo === "nav" ? "Navegación" : this.modo === "medir" ? "Medir" : "Boceto"}${this.nav.esOrtografica ? " · paralela" : ""}${this.xray ? " · Rayos X" : ""}${this.panelesOcultos ? " · paneles ocultos" : ""}</span>`,
    ].join("");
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
          rendersTotales: self.esc.renders,
        };
      },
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
      ultimaMedicion: () => self.medActual,
      boceto: () => self.exportarBoceto(),
      fijarCursorBoceto(p: Vec3) { self.cursorBoceto = p; },
      aplicarEntrada: (t: string) => self.aplicarEntradaNumerica(t),
      cache: () => self.cache.claves(),
      peticionesGlb: () => [...peticionesGlb],
      capasVisibles: () => (self.modelo ? [...self.modelo.capas].filter(([, c]) => c.mesh.visible).map(([k]) => k) : []),
      opacidades: () => (self.modelo ? Object.fromEntries([...self.modelo.capas].map(([k, c]) => [k, (c.mesh.material as THREE.MeshStandardMaterial).opacity])) : {}),
      cargarVersion: (n: number) => self.cargarVersion(n),
    };
  }
}
