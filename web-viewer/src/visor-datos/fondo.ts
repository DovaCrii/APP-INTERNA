// Fondo degradado y rejilla visual de la escena (ADR 0052). Son presentación: no son dato, no se eligen,
// no se miden ni entran en el encuadre. Solo en SOFOS Viewer (`data-producto`); sin él queda el fondo D2.
import * as THREE from "three";
import type { BBox } from "../nav/vistas";
import type { Escena } from "../scene/escena";
import { colorToken, tokenCss } from "../ui/tokens";

// FIXTURE de interfaz (maqueta v5 aprobada el 2026-12-29): pasos 1-2-5 y separación mínima en pantalla.
const PASOS_M = [0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50];
const SEPARACION_MIN_PX = 34;
const RADIO_MIN_MM = 18_000; // hasta dónde se ve, como mínimo
const RADIO_POR_DISTANCIA = 1.15;
const BAJO_LA_CAJA_MM = 12; // evita que compita con un piso dibujado en la Z mínima
// Degradado: elipse de 75 % × 85 % con centro en 52 %, 46 %.
const LADO_PX = 512;

function degradado(): THREE.CanvasTexture {
  const c = document.createElement("canvas");
  c.width = c.height = LADO_PX;
  const g = c.getContext("2d")!;
  const [cx, cy, rx, ry] = [0.52, 0.46, 0.75, 0.85].map((v) => v * LADO_PX);
  g.translate(cx, cy);
  g.scale(rx, ry);
  const d = g.createRadialGradient(0, 0, 0, 0, 0, 1);
  d.addColorStop(0, tokenCss("escena-centro"));
  d.addColorStop(0.38, tokenCss("escena-medio"));
  d.addColorStop(1, tokenCss("escena-borde"));
  g.fillStyle = d;
  g.fillRect(-cx / rx, -cy / ry, LADO_PX / rx, LADO_PX / ry);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  return t;
}

const VERTICE = `
#include <common>
#include <logdepthbuf_pars_vertex>
varying vec3 vMundo;
void main() {
  vec4 w = modelMatrix * vec4(position, 1.0);
  vMundo = w.xyz;
  gl_Position = projectionMatrix * viewMatrix * w;
  #include <logdepthbuf_vertex>
}`;

const FRAGMENTO = `
#include <logdepthbuf_pars_fragment>
uniform float uPaso, uRadio;
uniform vec2 uOrigen;
uniform vec3 uCentro, uColor;
varying vec3 vMundo;
float linea(vec2 p) {
  vec2 g = abs(fract(p - 0.5) - 0.5) / fwidth(p);
  return 1.0 - min(min(g.x, g.y), 1.0);
}
void main() {
  #include <logdepthbuf_fragment>
  vec2 local = vMundo.xy + uOrigen;
  float fina = linea(local / uPaso);
  float gruesa = linea(local / (uPaso * 5.0));
  float borde = 1.0 - smoothstep(uRadio * 0.35, uRadio, length(vMundo.xy - uCentro.xy));
  float alfa = max(fina * 0.15, gruesa * 0.30) * borde;
  if (alfa < 0.004) discard;
  gl_FragColor = vec4(uColor, alfa);
  #include <colorspace_fragment>
}`;

export interface Fondo {
  readonly rejilla: boolean;
  mostrarRejilla(si: boolean): void;
}

/**
 * `caja`: la del paquete en mm relativos a su centro. `centroMm`: ese centro, para que las líneas caigan en
 * múltiplos de las coordenadas locales. `mira`: punto hacia el que mira la cámara.
 */
export function montarFondo(esc: Escena, caja: BBox, centroMm: readonly number[], mira: () => THREE.Vector3): Fondo | null {
  if (document.documentElement.dataset.producto !== "sofos-viewer") return null;
  esc.scene.background = degradado();

  const diagonal = Math.hypot(...caja.max.map((v, i) => v - caja.min[i]));
  const lado = Math.max(diagonal * 40, RADIO_MIN_MM * 4);
  const uniformes = {
    uPaso: { value: 1000 },
    uRadio: { value: RADIO_MIN_MM },
    uOrigen: { value: new THREE.Vector2(centroMm[0], centroMm[1]) },
    uCentro: { value: new THREE.Vector3() },
    uColor: { value: colorToken("escena-rejilla") },
  };
  const malla = new THREE.Mesh(
    new THREE.PlaneGeometry(lado, lado),
    new THREE.ShaderMaterial({ uniforms: uniformes, vertexShader: VERTICE, fragmentShader: FRAGMENTO, transparent: true, depthWrite: false, side: THREE.DoubleSide }),
  );
  malla.name = "rejilla-visual";
  malla.position.z = caja.min[2] - BAJO_LA_CAJA_MM;
  malla.raycast = () => {}; // visual: ningún clic la toca
  malla.frustumCulled = false;
  malla.onBeforeRender = (_r, _s, camara) => {
    const alto = Math.max(1, esc.canvas.clientHeight);
    const distancia = camara.position.distanceTo(mira());
    const paralela = camara === esc.orto;
    const visibleMm = paralela ? (esc.orto.top - esc.orto.bottom) / esc.orto.zoom : 2 * distancia * Math.tan(THREE.MathUtils.degToRad(esc.persp.fov) / 2);
    const paso = PASOS_M.find((v) => (v * 1000 * alto) / visibleMm >= SEPARACION_MIN_PX) ?? PASOS_M[PASOS_M.length - 1];
    uniformes.uPaso.value = paso * 1000;
    uniformes.uRadio.value = Math.max(RADIO_MIN_MM, (paralela ? visibleMm : distancia) * RADIO_POR_DISTANCIA);
    uniformes.uCentro.value.copy(mira());
  };
  esc.scene.add(malla);
  esc.pedirRender();

  return {
    get rejilla() {
      return malla.visible;
    },
    mostrarRejilla(si) {
      malla.visible = si;
      esc.pedirRender();
    },
  };
}
