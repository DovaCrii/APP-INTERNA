// Modelo del boceto 3D (README §2.7 y §5). Puro (sin three.js): coordenadas proyectadas E, N, EL en m.
import type { Vec3 } from "../geo-core/geo";

export interface Tramo {
  L_m: number;
  horiz_m: number;
  dZ_m: number;
  pend_pct: number | null;
}

export interface ElementoBoceto {
  id: number;
  tipo: "Ruta" | "Nota";
  puntos: Vec3[];
  piezas: string[];
  snap: string[];
  diametro_mm?: number;
  texto?: string;
  tramos?: Tramo[];
}

export interface ContextoExportacion {
  linea: string;
  modelo: string;
  camara: { pos: Vec3; mira: Vec3; marco?: "LOCAL_M" | "PROYECTADO_ENEL_M" };
  /** Texto del campo `coordenadas`; por defecto, el literal del README. */
  coordenadas?: string;
  /** Lleva los puntos guardados (marco del modelo) a las coordenadas en que se exportan. */
  convertir?: (p: Vec3) => Vec3;
  georeference_id: string | null;
  estado_georreferencia: string;
  modelo_version: number;
  fecha?: string;
}

export const redondear = (v: number, d = 3): number => {
  const k = 10 ** d;
  const r = Math.round(v * k) / k;
  return r === 0 ? 0 : r;
};

export function calcularTramos(puntos: readonly Vec3[]): Tramo[] {
  const out: Tramo[] = [];
  for (let i = 1; i < puntos.length; i++) {
    const dE = puntos[i][0] - puntos[i - 1][0];
    const dN = puntos[i][1] - puntos[i - 1][1];
    const dZ = puntos[i][2] - puntos[i - 1][2];
    const h = Math.hypot(dE, dN);
    out.push({
      L_m: redondear(Math.sqrt(h * h + dZ * dZ)),
      horiz_m: redondear(h),
      dZ_m: redondear(dZ),
      pend_pct: h < 1e-6 ? null : redondear((100 * dZ) / h),
    });
  }
  return out;
}

interface Almacen {
  getItem(k: string): string | null;
  setItem(k: string, v: string): void;
}

function almacenSeguro(): Almacen | null {
  try {
    return window.localStorage;
  } catch {
    return null;
  }
}

export class Boceto {
  elementos: ElementoBoceto[] = [];
  /** Ruta en construcción (aún no confirmada con Enter). */
  activo: { puntos: Vec3[]; piezas: string[]; snap: string[]; diametro_mm: number } | null = null;
  private siguienteId = 1;
  mensaje = "";

  constructor(
    private clave: string,
    private almacen: Almacen | null = almacenSeguro(),
  ) {
    this.cargar();
  }

  private cargar(): void {
    try {
      const raw = this.almacen?.getItem(this.clave);
      if (!raw) return;
      const d = JSON.parse(raw);
      if (Array.isArray(d.elementos)) {
        this.elementos = d.elementos;
        this.siguienteId = Math.max(1, d.siguienteId ?? this.elementos.reduce((m, e) => Math.max(m, e.id), 0) + 1);
      }
    } catch {
      /* almacenamiento ausente o corrupto: se parte vacío */
    }
  }

  private guardar(): void {
    try {
      this.almacen?.setItem(this.clave, JSON.stringify({ elementos: this.elementos, siguienteId: this.siguienteId }));
    } catch {
      /* sin almacenamiento: el boceto sigue en memoria */
    }
  }

  iniciarRuta(diametro_mm: number): void {
    this.activo = { puntos: [], piezas: [], snap: [], diametro_mm };
  }

  /** `diametro_mm = 110` es un valor FIXTURE de ejemplo (C-11, ficha 7c): sin fuente citada; no es un dato de ingeniería. */
  agregarPunto(p: Vec3, pieza: string, snap: string, diametro_mm = 110): void {
    if (!this.activo) this.iniciarRuta(diametro_mm);
    const a = this.activo!;
    a.puntos.push([redondear(p[0]), redondear(p[1]), redondear(p[2])]);
    a.piezas.push(pieza);
    a.snap.push(snap);
  }

  /** Backspace: deshace el último punto; sin puntos, descarta la ruta. */
  retroceder(): void {
    if (!this.activo) return;
    this.activo.puntos.pop();
    this.activo.piezas.pop();
    this.activo.snap.pop();
    if (!this.activo.puntos.length) this.activo = null;
  }

  /** Enter: cierra la ruta (≥2 puntos). Devuelve true si se confirmó. */
  cerrar(): boolean {
    const a = this.activo;
    if (!a) return false;
    if (a.puntos.length < 2) {
      this.mensaje = "La ruta necesita al menos 2 puntos";
      return false;
    }
    this.elementos.push({
      id: this.siguienteId++,
      tipo: "Ruta",
      puntos: a.puntos,
      piezas: a.piezas,
      snap: a.snap,
      diametro_mm: a.diametro_mm,
      tramos: calcularTramos(a.puntos),
    });
    this.activo = null;
    this.mensaje = "";
    this.guardar();
    return true;
  }

  /** Esc: descarta la ruta en construcción. */
  cancelar(): void {
    this.activo = null;
  }

  agregarNota(p: Vec3, texto: string, pieza: string): void {
    this.elementos.push({
      id: this.siguienteId++,
      tipo: "Nota",
      puntos: [[redondear(p[0]), redondear(p[1]), redondear(p[2])]],
      piezas: [pieza],
      snap: [],
      texto,
    });
    this.guardar();
  }

  borrar(id: number): void {
    this.elementos = this.elementos.filter((e) => e.id !== id);
    this.guardar();
  }

  limpiar(): void {
    this.elementos = [];
    this.activo = null;
    this.guardar();
  }

  exportar(ctx: ContextoExportacion): Record<string, unknown> {
    const piezas = new Set<string>();
    for (const e of this.elementos) for (const p of e.piezas) if (p) piezas.add(p);
    return {
      boceto: "visor 3D",
      linea: ctx.linea,
      modelo: ctx.modelo,
      fecha: ctx.fecha ?? new Date().toISOString(),
      // Texto literal del README, por compatibilidad. Con C-15 abierta el estado real va en `_jej`.
      coordenadas: ctx.coordenadas ?? "UTM [E, N, EL] en m",
      camara: {
        pos: ctx.camara.pos.map((v) => redondear(v)),
        mira: ctx.camara.mira.map((v) => redondear(v)),
        ...(ctx.camara.marco ? { marco: ctx.camara.marco } : {}),
      },
      elementos: (JSON.parse(JSON.stringify(this.elementos)) as ElementoBoceto[]).map((e) =>
        ctx.convertir ? { ...e, puntos: e.puntos.map((p) => ctx.convertir!(p).map((v) => redondear(v)) as unknown as Vec3) } : e,
      ),
      _jej: {
        georeference_id: ctx.georeference_id,
        estado_georreferencia: ctx.estado_georreferencia,
        modelo_version: ctx.modelo_version,
        piezas_jej_id: [...piezas].sort(),
      },
    };
  }
}
