import * as THREE from "three";
import { colorToken } from "../ui/tokens";

// Sistema Z-up (CAD): debe fijarse antes de crear cualquier objeto o cámara.
THREE.Object3D.DEFAULT_UP.set(0, 0, 1);

export class Escena {
  readonly renderer: THREE.WebGLRenderer;
  readonly scene = new THREE.Scene();
  readonly persp = new THREE.PerspectiveCamera(50, 1, 1, 1e8);
  readonly orto = new THREE.OrthographicCamera(-1, 1, 1, -1, -1e8, 1e8);
  readonly raiz = new THREE.Group();
  readonly overlay = new THREE.Group();
  camara: THREE.PerspectiveCamera | THREE.OrthographicCamera = this.persp;
  private sucio = true;
  /** Cuenta de renders (para pruebas y diagnóstico). */
  renders = 0;
  /** Cuenta de ciclos de animación, dibujen o no (para saber si dos dibujos fueron seguidos). */
  cuadros = 0;
  /** Se invoca tras cada render real (p. ej. para reubicar rótulos DOM sobre el lienzo). */
  alRender: (() => void) | null = null;
  /** Se invoca al cambiar el tamaño del lienzo: la cámara ortográfica debe recalcular su frustum con el aspecto nuevo (v3 T5). */
  alRedimensionar: (() => void) | null = null;

  constructor(readonly canvas: HTMLCanvasElement) {
    // iPad: se limita el pixelRatio a 1,5 (README §2.8).
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true, logarithmicDepthBuffer: true });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
    this.renderer.localClippingEnabled = true; // caja de sección (encargo 9); sin planos asignados no cambia nada
    this.scene.background = colorToken("lienzo-escena"); // lienzo neutro (UX §2.1), independiente del tema de la UI
    this.scene.add(this.raiz, this.overlay);
    this.scene.add(new THREE.HemisphereLight(colorToken("escena-luz-cielo"), colorToken("escena-luz-suelo"), 1.6));
    const sol = new THREE.DirectionalLight(colorToken("escena-luz-sol"), 1.4);
    sol.position.set(30000, -50000, 100000);
    this.scene.add(sol);
    this.persp.position.set(1e5, -1e5, 1e5);
    this.redimensionar();
    const ro = new ResizeObserver(() => this.redimensionar());
    ro.observe(canvas);
    if (canvas.parentElement) ro.observe(canvas.parentElement);
    const bucle = () => {
      this.cuadros++;
      if (this.sucio) {
        this.sucio = false;
        this.renderer.render(this.scene, this.camara);
        this.renders++;
        this.alRender?.();
      }
      requestAnimationFrame(bucle);
    };
    requestAnimationFrame(bucle);
  }

  pedirRender(): void {
    this.sucio = true;
  }

  /** Render inmediato y síncrono (pruebas de rendimiento y miniaturas): no cuenta en `renders`. */
  renderAhora(): void {
    this.renderer.render(this.scene, this.camara);
  }

  /** Miniatura PNG (data URL) del lienzo actual, recortada «cover» a ancho×alto. Se renderiza y se copia en la misma tarea.
   *  `centroX` (0 a 1) es dónde va el centro del recorte a lo ancho, sin salirse del lienzo. */
  capturarMiniatura(ancho: number, alto: number, centroX = 0.5): string {
    this.renderAhora();
    const src = this.canvas;
    const c = document.createElement("canvas");
    c.width = ancho;
    c.height = alto;
    const g = c.getContext("2d");
    if (!g) return "";
    const k = Math.max(ancho / src.width, alto / src.height);
    const w = ancho / k;
    const h = alto / k;
    const x = Math.min(Math.max(centroX * src.width - w / 2, 0), src.width - w);
    g.drawImage(src, x, (src.height - h) / 2, w, h, 0, 0, ancho, alto);
    return c.toDataURL("image/png");
  }

  get aspecto(): number {
    return this.canvas.clientWidth / Math.max(1, this.canvas.clientHeight);
  }

  redimensionar(): void {
    // tamaño CSS del propio lienzo (v3: los divisores laterales le restan ancho al contenedor)
    const w = this.canvas.clientWidth;
    const h = this.canvas.clientHeight;
    this.renderer.setSize(w, h, false);
    this.persp.aspect = w / Math.max(1, h);
    this.persp.updateProjectionMatrix();
    this.alRedimensionar?.();
    this.pedirRender();
  }
}
