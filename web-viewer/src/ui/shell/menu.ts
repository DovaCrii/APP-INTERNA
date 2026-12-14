// Menú emergente accesible (APG Menu Button simplificado) para el «⋯» de cada dock: role=menu, flechas, Inicio/Fin, Esc devuelve el foco al botón.
// Los textos entran por textContent (dom.ts). Un solo menú abierto a la vez.
import { el } from "../dom";

export interface ItemMenu {
  etiqueta: string;
  accion: () => void;
  /** Elemento marcado (opción vigente): role=menuitemradio con aria-checked. */
  marcado?: boolean;
  /** Si existe, el ítem queda aria-disabled y muestra el motivo. */
  motivo?: string;
  /** Texto de grupo que se antepone como separador (role=separator con etiqueta visible). */
  grupo?: string;
}

let abierto: { menu: HTMLElement; boton: HTMLElement; cerrar: (foco: boolean) => void } | null = null;

export function cerrarMenuAbierto(foco = false): void {
  abierto?.cerrar(foco);
}

/** Abre un menú bajo `boton` (o sobre él si no cabe). Devuelve el nodo del menú. */
export function abrirMenu(boton: HTMLElement, etiqueta: string, items: ItemMenu[], idMenu = "menu-emergente"): HTMLElement {
  cerrarMenuAbierto(false);
  const menu = el("div", { id: idMenu, role: "menu", "aria-label": etiqueta, class: "menu-emergente" });
  let grupoPrevio: string | undefined;
  for (const it of items) {
    if (it.grupo && it.grupo !== grupoPrevio) {
      menu.append(el("div", { role: "separator", class: "menu-grupo", "aria-label": it.grupo }, it.grupo));
      grupoPrevio = it.grupo;
    }
    const b = el(
      "button",
      { type: "button", role: it.marcado !== undefined ? "menuitemradio" : "menuitem", class: "btn-cinta item-menu", tabindex: "-1", "aria-checked": it.marcado === undefined ? null : String(it.marcado), "aria-disabled": it.motivo ? "true" : null },
      el("span", { class: "cinta-etiqueta" }, it.etiqueta),
      it.motivo ? el("span", { class: "cinta-atajo" }, `No disponible: ${it.motivo}`) : null,
    );
    b.addEventListener("click", () => {
      if (it.motivo) return;
      cerrar(true);
      it.accion();
    });
    menu.append(b);
  }
  const cerrar = (foco: boolean) => {
    menu.remove();
    boton.setAttribute("aria-expanded", "false");
    document.removeEventListener("pointerdown", fuera, true);
    if (abierto?.menu === menu) abierto = null;
    if (foco) boton.focus();
  };
  const fuera = (e: Event) => {
    if (!menu.contains(e.target as Node) && !boton.contains(e.target as Node)) cerrar(false);
  };
  menu.addEventListener("keydown", (e) => {
    const bs = [...menu.querySelectorAll<HTMLElement>('button[role^="menuitem"]')];
    const i = bs.indexOf(document.activeElement as HTMLElement);
    let j = -1;
    if (e.key === "ArrowDown") j = (i + 1) % bs.length;
    else if (e.key === "ArrowUp") j = (i - 1 + bs.length) % bs.length;
    else if (e.key === "Home") j = 0;
    else if (e.key === "End") j = bs.length - 1;
    else if (e.key === "Escape") {
      e.preventDefault();
      e.stopPropagation();
      cerrar(true);
      return;
    } else if (e.key === "Tab") {
      cerrar(false);
      return;
    }
    if (j >= 0) {
      e.preventDefault();
      bs[j].focus();
    }
  });
  (document.getElementById("lienzo-contenedor") ?? document.body).append(menu); // dentro de un landmark: axe «region»
  const r = boton.getBoundingClientRect();
  menu.style.left = `${Math.round(Math.max(4, Math.min(r.left, window.innerWidth - menu.offsetWidth - 4)))}px`;
  const abajo = r.bottom + 2;
  menu.style.top = `${Math.round(abajo + menu.offsetHeight > window.innerHeight ? Math.max(4, r.top - menu.offsetHeight - 2) : abajo)}px`;
  boton.setAttribute("aria-expanded", "true");
  boton.setAttribute("aria-controls", idMenu);
  document.addEventListener("pointerdown", fuera, true);
  abierto = { menu, boton, cerrar };
  menu.querySelector<HTMLElement>('button[aria-checked="true"], button[role^="menuitem"]')?.focus();
  return menu;
}
