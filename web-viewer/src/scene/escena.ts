import * as THREE from "three";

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

  constructor(readonly canvas: HTMLCanvasElement) {
    // iPad: se limita el pixelRatio a 1,5 (README §2.8).
    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true, logarithmicDepthBuffer: true });
    this.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
    this.scene.background = new THREE.Color(0xd5dbe1); // lienzo neutro (UX §2.1), independiente del tema de la UI
    this.scene.add(this.raiz, this.overlay);
    this.scene.add(new THREE.HemisphereLight(0xffffff, 0x667788, 1.6));
    const sol = new THREE.DirectionalLight(0xffffff, 1.4);
    sol.position.set(30000, -50000, 100000);
    this.scene.add(sol);
    this.persp.position.set(1e5, -1e5, 1e5);
    this.redimensionar();
    new ResizeObserver(() => this.redimensionar()).observe(canvas.parentElement ?? canvas);
    const bucle = () => {
      if (this.sucio) {
        this.sucio = false;
        this.renderer.render(this.scene, this.camara);
        this.renders++;
      }
      requestAnimationFrame(bucle);
    };
    requestAnimationFrame(bucle);
  }

  pedirRender(): void {
    this.sucio = true;
  }

  get aspecto(): number {
    return this.canvas.clientWidth / Math.max(1, this.canvas.clientHeight);
  }

  redimensionar(): void {
    const w = this.canvas.parentElement?.clientWidth ?? this.canvas.clientWidth;
    const h = this.canvas.parentElement?.clientHeight ?? this.canvas.clientHeight;
    this.renderer.setSize(w, h, false);
    this.persp.aspect = w / Math.max(1, h);
    this.persp.updateProjectionMatrix();
    this.pedirRender();
  }
}
