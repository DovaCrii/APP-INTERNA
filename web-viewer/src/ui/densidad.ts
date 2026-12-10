// Densidad de la interfaz (v3 T13): compacta (por defecto: control 28, fila 24) o cómoda (control 36, fila 32). Solo cambia alturas, no tamaños de letra.
// Con pointer:coarse los tokens imponen 44 px en ambas. Persistida en localStorage["jej.densidad"]; valor desconocido → compacta.
export type Densidad = "compacta" | "comoda";
export const CLAVE_DENSIDAD = "jej.densidad";
export const EVENTO_DENSIDAD = "jej:densidad";

export const normalizarDensidad = (v: unknown): Densidad => (v === "comoda" ? "comoda" : "compacta");
export const siguienteDensidad = (d: Densidad): Densidad => (d === "compacta" ? "comoda" : "compacta");
export const etiquetaDensidad = (d: Densidad): string => `Densidad: ${d === "comoda" ? "cómoda" : "compacta"}`;

export function aplicarDensidad(d: Densidad, raiz: { dataset: Record<string, string | undefined> } = document.documentElement): void {
  if (d === "comoda") raiz.dataset.densidad = "comoda";
  else delete raiz.dataset.densidad;
}

function almacen(): Storage | null {
  try {
    return typeof localStorage === "undefined" ? null : localStorage;
  } catch {
    return null;
  }
}

export function leerDensidad(a: Pick<Storage, "getItem"> | null = almacen()): Densidad {
  try {
    return normalizarDensidad(a?.getItem(CLAVE_DENSIDAD));
  } catch {
    return "compacta";
  }
}

/** Aplica la densidad guardada y conecta el botón; al cambiar avisa con el evento `jej:densidad` (el shell recalcula sus marcos). */
export function iniciarDensidad(boton: HTMLButtonElement): void {
  let actual = leerDensidad();
  const pintar = () => {
    aplicarDensidad(actual);
    boton.textContent = etiquetaDensidad(actual);
    boton.setAttribute("aria-pressed", String(actual === "comoda"));
  };
  pintar();
  boton.addEventListener("click", () => {
    actual = siguienteDensidad(actual);
    try {
      almacen()?.setItem(CLAVE_DENSIDAD, actual);
    } catch {
      /* sin almacenamiento: vale solo para esta sesión */
    }
    pintar();
    window.dispatchEvent(new Event(EVENTO_DENSIDAD));
  });
}
