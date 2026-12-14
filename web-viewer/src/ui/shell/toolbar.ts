// Barra de herramientas ARIA (patrón APG «Toolbar»): role=toolbar, un solo botón en el orden de Tab (tabindex itinerante),
// flechas ←/→ (y ↑/↓ si es vertical), Inicio y Fin; los botones deshabilitados se saltan. `refrescar()` se llama tras repintar los botones.

export class Toolbar {
  private actualId: string | null = null;

  constructor(
    private cont: HTMLElement,
    etiqueta: string,
    private selector = "button",
  ) {
    cont.setAttribute("role", "toolbar");
    cont.setAttribute("aria-label", etiqueta);
    cont.addEventListener("keydown", (e) => this.alTecla(e));
    cont.addEventListener("focusin", (e) => {
      const b = (e.target as HTMLElement).closest<HTMLElement>(this.selector);
      if (b && this.cont.contains(b)) {
        this.actualId = this.idDe(b);
        this.aplicarTabindex();
      }
    });
  }

  private botones(): HTMLElement[] {
    return [...this.cont.querySelectorAll<HTMLElement>(this.selector)].filter((b) => !(b as HTMLButtonElement).disabled && !b.hidden && b.getClientRects().length > 0);
  }

  private idDe(b: HTMLElement): string {
    return b.dataset.cmd ?? b.id ?? "";
  }

  /** Reaplica el tabindex itinerante (el botón con el foco previo, o el primero). */
  refrescar(): void {
    this.aplicarTabindex();
  }

  private aplicarTabindex(): void {
    const todos = [...this.cont.querySelectorAll<HTMLElement>(this.selector)];
    const habilitados = this.botones();
    const actual = habilitados.find((b) => this.idDe(b) === this.actualId) ?? habilitados[0] ?? null;
    for (const b of todos) b.tabIndex = b === actual ? 0 : -1;
  }

  private alTecla(e: KeyboardEvent): void {
    const bs = this.botones();
    if (!bs.length) return;
    const i = bs.findIndex((b) => b === document.activeElement || b.contains(document.activeElement));
    if (i < 0) return;
    let j = -1;
    if (e.key === "ArrowRight") j = (i + 1) % bs.length;
    else if (e.key === "ArrowLeft") j = (i - 1 + bs.length) % bs.length;
    else if (e.key === "Home") j = 0;
    else if (e.key === "End") j = bs.length - 1;
    if (j < 0) return;
    e.preventDefault();
    e.stopPropagation();
    this.actualId = this.idDe(bs[j]);
    this.aplicarTabindex();
    bs[j].focus();
  }
}
