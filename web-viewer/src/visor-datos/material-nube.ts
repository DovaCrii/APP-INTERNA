// Relieve (EDL) de la nube: realce visual sobre los puntos dibujados; no toca los datos ni las medidas.
import * as THREE from "three";
import { RELIEVE_ESPERA_MS, RELIEVE_FACTOR_PARALELA, RELIEVE_PISO } from "./config";

const LINEA = "vLogDepth = log2( - mvPosition.z );";
const SOMBRA = "return exp( - ( sum / 8.0 ) * 300.0 * uEdlStrength );";

function reemplazar(shader: string, linea: string, nueva: string): string {
  if (!shader.includes(linea)) throw new Error("3d-tiles-renderer cambió el sombreador de la nube");
  return shader.replace(linea, nueva);
}

/** La biblioteca usa log2(-z), que falla en paralela con puntos detrás de la cámara. Solo cambia en paralela. */
export function parchearVertice(shader: string): string {
  return reemplazar(shader, LINEA, `vLogDepth = isPerspectiveMatrix( projectionMatrix ) ? log2( - mvPosition.z ) : - mvPosition.z * projectionMatrix[ 1 ][ 1 ] * ${RELIEVE_FACTOR_PARALELA};`);
}

/** La biblioteca oscurece sin límite: un punto muy atrás de sus vecinos llegaba a negro. */
export function parchearFragmento(shader: string): string {
  return reemplazar(shader, SOMBRA, `return mix( ${RELIEVE_PISO.toFixed(2)}, 1.0, exp( - ( sum / 8.0 ) * 300.0 * uEdlStrength ) );`);
}

export function prepararMaterial(material: THREE.Material): void {
  if (material.userData.relieve) return;
  material.userData.relieve = true;
  const previo = material.onBeforeCompile.bind(material);
  material.onBeforeCompile = (shader, renderer) => {
    previo(shader, renderer);
    shader.vertexShader = parchearVertice(shader.vertexShader);
    shader.fragmentShader = parchearFragmento(shader.fragmentShader);
  };
  material.needsUpdate = true;
}

type Material = THREE.Material & { isPointCloudMaterial?: boolean; edlTexture: THREE.Texture | null; edlDepthPass: boolean };
export interface Efectos {
  edlStrength: number;
  edlRadius: number;
  tiles: { group: THREE.Object3D };
  _renderDepthPass: (renderer: THREE.WebGLRenderer, camara: THREE.Camera) => void;
}

/**
 * Con `soloQuieto()`, mientras la cámara se mueve se omite la pasada de profundidad y se entrega una textura
 * vacía (así no se recompilan los materiales). El relieve vuelve tras RELIEVE_ESPERA_MS sin moverse.
 */
export function controlarPase(efectos: Efectos, soloQuieto: () => boolean, pedirRender: () => void): void {
  const vacia = new THREE.DataTexture(new Float32Array(1), 1, 1, THREE.RedFormat, THREE.FloatType);
  vacia.needsUpdate = true;
  const original = efectos._renderDepthPass.bind(efectos);
  let previa = "";
  let moviendo = false;
  let espera: ReturnType<typeof setTimeout> | undefined;
  efectos._renderDepthPass = (renderer, camara) => {
    if (efectos.edlStrength <= 0) return;
    const vista = [...camara.matrixWorld.elements, ...camara.projectionMatrix.elements].join();
    if (soloQuieto() && previa && vista !== previa) {
      moviendo = true;
      clearTimeout(espera);
      espera = setTimeout(() => {
        moviendo = false;
        pedirRender();
      }, RELIEVE_ESPERA_MS);
    }
    previa = vista;
    if (!(moviendo && soloQuieto())) return original(renderer, camara);
    efectos.tiles.group.traverseVisible((o) => {
      if (!(o instanceof THREE.Points)) return;
      const m = o.material as Material;
      if (!m.isPointCloudMaterial) return;
      m.edlTexture = vacia;
      m.edlDepthPass = false;
    });
  };
}
