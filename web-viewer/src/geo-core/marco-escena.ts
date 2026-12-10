// Puente geo-core ↔ three.js. "World" = escena Z-up en mm RELATIVA al centro RTC del modelo (float64 en CPU).
import { escenaAProyectado, proyectadoAEscena, type Marco, type Vec3 } from "./geo";

export class MarcoEscena {
  constructor(
    readonly marco: Marco,
    /** Centro RTC en escena Z-up mm (float64). */
    readonly centroMm: Vec3,
  ) {}

  /** escena mm → world (resta el centro RTC). */
  aWorld(s: Vec3): Vec3 {
    return [s[0] - this.centroMm[0], s[1] - this.centroMm[1], s[2] - this.centroMm[2]];
  }

  deWorld(w: Vec3): Vec3 {
    return [w[0] + this.centroMm[0], w[1] + this.centroMm[1], w[2] + this.centroMm[2]];
  }

  /** (E, N, EL) en m → world mm. */
  proyectadoAWorld(u: Vec3): Vec3 {
    return this.aWorld(proyectadoAEscena(u, this.marco));
  }

  /** world mm → (E, N, EL) en m. */
  worldAProyectado(w: Vec3): Vec3 {
    return escenaAProyectado(this.deWorld(w), this.marco);
  }
}
