// Lectura de tokens CSS desde TypeScript: tokens.css es el único archivo con literales de color (encargo 9).
import * as THREE from "three";

export function tokenCss(nombre: string, raiz: Element = document.documentElement): string {
  return getComputedStyle(raiz).getPropertyValue(`--${nombre}`).trim();
}

/** Color de un token (p. ej. "escena-resalte"). Falla si el token no existe: no hay valor de respaldo en el código. */
export function colorToken(nombre: string): THREE.Color {
  const v = tokenCss(nombre);
  if (!v) throw new Error(`token --${nombre} sin definir en tokens.css`);
  return new THREE.Color(v);
}
