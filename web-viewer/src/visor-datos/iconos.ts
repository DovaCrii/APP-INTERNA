// Íconos del visor de datos (ADR 0050): los propios de SOFOS donde existen; el resto, Tabler (ui/iconos). Un ícono, un significado.
import oculto from "@tabler/icons/outline/eye-off.svg?raw";
import archivos from "@tabler/icons/outline/files.svg?raw";
import ver from "@tabler/icons/outline/eye.svg?raw";
import ficha from "@tabler/icons/outline/file-info.svg?raw";
import gizmo from "@tabler/icons/outline/gizmo.svg?raw";
import puntero from "@tabler/icons/outline/pointer.svg?raw";
import { dibujar, icono as iconoUi, type NombreIcono as NombreUi } from "../ui/iconos";
import caja from "../ui/iconos/sofos/caja.svg?raw";
import color_por from "../ui/iconos/sofos/color_por.svg?raw";
import cota from "../ui/iconos/sofos/cota.svg?raw";
import encuadrar from "../ui/iconos/sofos/encuadrar.svg?raw";
import limpiar from "../ui/iconos/sofos/limpiar.svg?raw";
import mas from "../ui/iconos/sofos/mas.svg?raw";
import medir from "../ui/iconos/sofos/medir.svg?raw";
import mod_estructura from "../ui/iconos/sofos/mod_estructura.svg?raw";
import mod_nube from "../ui/iconos/sofos/mod_nube.svg?raw";

export const PROPIOS = { encuadrar, medir, caja, mas, nube: mod_nube, elementos: mod_estructura, cota, color: color_por, limpiar, isometrica: gizmo, elegir: puntero, datos: ficha, archivos, ver, oculto } as const;

export type NombreIcono = keyof typeof PROPIOS | NombreUi;

export function icono(nombre: NombreIcono): SVGElement {
  return nombre in PROPIOS ? dibujar(`sofos-${nombre}`, PROPIOS[nombre as keyof typeof PROPIOS]) : iconoUi(nombre as NombreUi);
}
