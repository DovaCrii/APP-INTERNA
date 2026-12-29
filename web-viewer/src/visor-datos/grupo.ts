// Grupo de botones que en pantallas angostas se abre sobre la barra de herramientas: «Vistas» y «Más».

export function crearGrupo(boton: HTMLButtonElement, grupo: HTMLElement) {
  boton.setAttribute("aria-controls", grupo.id);
  const abrir = (si: boolean) => {
    grupo.classList.toggle("abierto", si);
    boton.setAttribute("aria-expanded", String(si));
  };
  /** Cierra y devuelve el foco al botón; no hace nada si no estaba abierto. */
  const cerrar = (): boolean => {
    if (!grupo.classList.contains("abierto")) return false;
    abrir(false);
    boton.focus();
    return true;
  };
  abrir(false);
  document.addEventListener("pointerdown", (e) => {
    if (!grupo.contains(e.target as Node) && !boton.contains(e.target as Node)) abrir(false);
  }, true); // fmt: skip
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && cerrar()) e.stopPropagation();
  }, true); // fmt: skip
  return { alternar: () => abrir(!grupo.classList.contains("abierto")), cerrar };
}
