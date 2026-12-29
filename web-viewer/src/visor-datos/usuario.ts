// Menú de usuario del portal en el visor. Django lo entrega en un <template> (con su formulario y su CSRF);
// aquí solo se ubica: en la cabecera, o dentro de «Más» en pantallas angostas.
import { iniciarDensidad } from "../ui/densidad";
import { el } from "../ui/dom";
import { icono } from "../ui/iconos";
import { iniciarTema } from "../ui/tema";
import { crearGrupo } from "./grupo";

/** Devuelve el botón «Más» y su grupo, para la barra de herramientas; vacío si la página no trae el menú. */
export function montarMenuUsuario(plantilla: HTMLTemplateElement | null, sitio: HTMLElement): HTMLElement[] {
  const menu = plantilla?.content.querySelector<HTMLDetailsElement>("details.menu-usuario");
  if (!menu) return [];
  const [tema, densidad] = ["#boton-tema", "#boton-densidad"].map((s) => menu.querySelector<HTMLButtonElement>(s)!);
  tema.hidden = densidad.hidden = false;
  iniciarTema(tema);
  iniciarDensidad(densidad);
  const grupo = el("div", { id: "mas", role: "group", "aria-label": "Más" });
  const boton = el("button", { type: "button", id: "btn-mas", class: "angosto" }, icono("mas"), el("span", {}, "Más"));
  const desplegable = crearGrupo(boton, grupo);
  boton.addEventListener("click", desplegable.alternar);
  const cabecera = sitio.parentElement!;
  sitio.remove();
  const angosto = matchMedia("(max-width: 40rem)");
  const ubicar = () => {
    desplegable.cerrar();
    menu.open = angosto.matches; // dentro de «Más» se ve sin abrirlo de nuevo
    (angosto.matches ? grupo : cabecera).append(menu);
  };
  angosto.addEventListener("change", ubicar);
  ubicar();
  return [boton, grupo];
}
