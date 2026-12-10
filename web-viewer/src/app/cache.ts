// Caché LRU de modelos cargados (README §2.1: hasta 3 modelos en memoria para cambiar de versión al instante).
export class CacheLru<T> {
  private mapa = new Map<string, T>();

  constructor(
    private max: number,
    private alDescartar: (v: T, clave: string) => void = () => {},
  ) {}

  get(clave: string): T | undefined {
    const v = this.mapa.get(clave);
    if (v === undefined) return undefined;
    this.mapa.delete(clave);
    this.mapa.set(clave, v); // pasa a más reciente
    return v;
  }

  set(clave: string, v: T): void {
    this.mapa.delete(clave);
    this.mapa.set(clave, v);
    while (this.mapa.size > this.max) {
      const [k, viejo] = this.mapa.entries().next().value as [string, T];
      this.mapa.delete(k);
      this.alDescartar(viejo, k);
    }
  }

  /** Claves de la menos a la más reciente. */
  claves(): string[] {
    return [...this.mapa.keys()];
  }
}
