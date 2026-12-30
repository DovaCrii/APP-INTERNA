// Rendimiento de la vista (ficha R1). Lógica sin DOM ni three.js, probada con reloj simulado.
import { CUADRO_LENTO_MS, DETALLE_HOLGURA, DETALLE_PASOS_MAX, ESPERA_TRAS_BAJAR_MS, NIVELES, VENTANA_CUADROS, VENTANA_CUADROS_MIN, VENTANA_MS } from "./config";

/** Paso de reducción de detalle de la nube. Con la cámara quieta nunca baja, para que no oscile. */
export function siguientePaso(paso: number, puntos: number, tope: number, movio: boolean): number {
  if (puntos > tope) return Math.min(paso + 1, DETALLE_PASOS_MAX);
  if (movio && paso > 0 && puntos < tope * DETALLE_HOLGURA) return paso - 1;
  return paso;
}

function mediana(v: number[]): number {
  const o = [...v].sort((a, b) => a - b);
  const m = o.length >> 1;
  return o.length % 2 ? o[m] : (o[m - 1] + o[m]) / 2;
}

/** Tiempo entre cuadros consecutivos con la cámara en movimiento. */
export class Medidor {
  private previo: { t: number; cuadro: number } | null = null;
  private muestras: number[] = [];
  private espera = 0;

  /** `cuadro` cuenta los ciclos de animación: si no sigue al anterior, hubo reposo y no hay intervalo que medir. */
  registrar(t: number, cuadro: number, movio: boolean): boolean {
    const p = this.previo;
    this.previo = movio ? { t, cuadro } : null;
    if (!movio || !p || cuadro !== p.cuadro + 1 || t < this.espera) return false;
    this.muestras.push(t - p.t);
    const n = this.muestras.length;
    if (n < VENTANA_CUADROS && (n < VENTANA_CUADROS_MIN || this.muestras.reduce((a, b) => a + b, 0) < VENTANA_MS)) return false;
    const lento = mediana(this.muestras) > CUADRO_LENTO_MS;
    this.muestras = [];
    if (lento) this.espera = t + ESPERA_TRAS_BAJAR_MS;
    return lento;
  }
}

export type Nivel = keyof typeof NIVELES;
export interface Ajuste {
  tope: number;
  densidad: number;
  /** El relieve se muestra solo con la cámara quieta. */
  soloQuieto: boolean;
}

/** Niveles de calidad: baja sola por lentitud, nunca sube sola. */
export class Calidad {
  nivel: Nivel = "completo";
  /** Durante una prueba de rendimiento el nivel queda fijo. */
  fija = false;
  private respetar = false;
  private readonly medidor = new Medidor();

  constructor(
    private readonly tipo: "NUBE" | "IFC",
    private readonly densidadCompleta: number,
    private readonly aplicar: (a: Ajuste, reducida: boolean) => void,
    private readonly conRelieve: () => boolean = () => false,
  ) {}

  ajuste(nivel: Nivel = this.nivel): Ajuste {
    const n = NIVELES[nivel];
    return { tope: n.tope, densidad: Math.min(this.densidadCompleta, n.densidadMax), soloQuieto: n.soloQuieto };
  }

  cuadro(t: number, cuadro: number, movio: boolean): void {
    if (!this.fija && this.medidor.registrar(t, cuadro, movio) && !this.respetar) this.bajar();
  }

  /** Un nivel menos; si no cambiaría nada (un modelo con densidad 1), no se baja ni se avisa. */
  bajar(): boolean {
    const niveles: Nivel[] = this.tipo === "NUBE" ? ["completo", "reposo", "medio", "bajo"] : ["completo", "medio"];
    let i = niveles.indexOf(this.nivel) + 1;
    // sin relieve, «reposo» no cambiaría nada: se salta sin aviso
    if (niveles[i] === "reposo" && !this.conRelieve()) i++;
    const siguiente = niveles[i];
    if (!siguiente) return false;
    const antes = this.ajuste();
    const despues = this.ajuste(siguiente);
    if (siguiente !== "reposo" && antes.densidad === despues.densidad && (this.tipo === "IFC" || antes.tope === despues.tope)) return false;
    this.nivel = siguiente;
    this.aplicar(despues, true);
    return true;
  }

  /** «Usar calidad completa»: desde ahí no vuelve a bajar por lentitud hasta recargar. */
  completa(): void {
    this.respetar = true;
    this.nivel = "completo";
    this.aplicar(this.ajuste(), false);
  }
}
