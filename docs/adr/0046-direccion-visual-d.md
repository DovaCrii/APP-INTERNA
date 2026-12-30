# ADR 0046 — Dirección visual D: sobria y técnica

- Estado: aceptado (2026-12-22, usuario; U1-U3)
- Fecha: 2026-12-22
- Origen: `docs/ux/DISENO_D_2026-12-22.md`; el usuario aprobó la dirección D (solo apariencia)

> Nota 2026-12-29: el ADR 0050 reemplaza, solo en el visor en línea, el §1, el §2 y el «visor sigue en D2» de la enmienda 2026-12-23 (identidad SOFOS, siempre oscuro). Gestión y el visor de diseño no cambian. Decidido, no implementado.

## Contexto
Gestión y visor comparten `tokens.css`, con paleta Blue Marble, Inter,
Space Grotesk y JetBrains Mono. La georreferencia se muestra de formas
distintas y gestión no tiene navegación común.

## Decisión
1. Paleta neutra con un acento azul, en claro y oscuro. `tokens.css` sigue
   siendo el único origen de color.
2. IBM Plex Sans 400/500/600 para leer; IBM Plex Mono 400/500 para
   coordenadas, medidas y códigos. OFL-1.1, servidas localmente, sin CDN.
3. Gestión: cabecera de 44 px con migas, menú de 208 px y línea de marco de
   28 px. En táctil crecen.
4. La línea de marco muestra marco, EPSG, datum vertical, unidad y
   georreferencia en toda pantalla con coordenadas. No se oculta. Lo ausente
   se lee «sin dato».
5. Estado = ícono con color y palabra, sin fondo. FIXTURE = etiqueta neutra
   con cuadro rayado.
6. Densidad objetivo: filas de 30/38 px y controles de 32 px.
7. Aplicación por cortes. Lo no migrado conserva su regla anterior.

| ADR | Qué reemplaza | Corte |
|---|---|---|
| 0024 §1 | «Los valores de la ESPEC no se modifican» | 1 |
| 0024 §5 | Inter y Space Grotesk | 1 |
| 0027 §1 | Valores de los tokens v3; se mantiene la fuente única | 1 |
| 0027 §5 y §8 | Familias, pesos y mono solo para identificadores | 1 |
| 0027 §2 | Alturas de densidad | 3 gestión, 6 visor |
| 0027 §3 y §14 | Regiones, cinta y modo lienzo | 6 |
| 0035 §1 y §2 | «0 hex nuevos» y tipografía | 1 |
| 0035 §3 | Cajetín como único elemento distintivo | 1 agrega la línea; 3 lo retira |
| 0035 §4 | Franja achurada | 1 solo en la línea; 3 el resto |
| 0035, enmienda E27 | Fondos por estado, tarjetas e ícono FIXTURE | 3 |
| 0042 §4 | Franja del avance declarado: pasa a trazo segmentado | 8 |

Se mantienen: 0004, 0023, 0024 §2-4, §6 y §7, 0027 §4, §6, §7, §9-13, §15
y §16, 0035 §5 (D-NUM), 0040, 0042 §1-3 y 0043.

## Enmienda 2026-12-22: contraste y profundidad (usuario; U4-U6)
§1: se mantienen los neutros con un acento azul y se reemplazan los valores
por la tabla D2 (`docs/ux/FICHA_D2_contraste_2026-12-22.md` §3). Se agrega
`--border-panel`. §3: la cabecera de gestión usa `--header` (tinta), no
`--surface`. §8 (nuevo): los esquemas informativos usan solo datos del
servidor y los decorativos se declaran como tales; toda animación es finita,
dura menos de 2 s y respeta `prefers-reduced-motion`. La escena breve del
ingreso reemplaza la intro de 4,8 s. No cambian §2, §4, §5 ni §6.

## Enmienda 2026-12-23: variante A «chasis tinta» en gestión (elección del usuario)
El usuario eligió la variante A el 2026-12-23 (en el chat; lo transmite el
coordinador) al comparar capturas de tres variantes propuestas por Opus. La
aprobación de las capturas finales sigue pendiente.

- **Alcance:** solo gestión. El visor sigue en D2, porque sobre el panel oscuro
  de A los colores de datos bajan de 3:1.
- **Zonas oscuras en ambos temas:** barra lateral, menú móvil y línea de marco.
  Cabecera de tabla oscura. Franja de título unida a su tabla o lista.
- **Valores:** tokens `--gestion-*` en `tokens.css`, que sigue siendo el único
  origen de color; solo `gestion.css` los usa y reasigna los nombres comunes.

| Rol | Claro | Oscuro |
|---|---|---|
| Fondo | `#d9e0e8` | `#10161d` |
| Panel | `#ffffff` | `#25303c` |
| Fila alterna y `surface-2` | `#e9eef3` | `#2e3a47` |
| Franja de título (`surface-3`) | `#c2cdd8` | `#354352` |
| Divisor | `#a9b6c3` | `#4b5b6b` |
| Chasis (barra y línea de marco) | `#1f3a52` | `#1f3a52` |
| Cabecera de tabla | `#34495d` | `#4a5f74` |
| Anillo del elemento activo | `#4a90c8` | `#7fc4f2` |

Los mínimos de separación entre superficies (`web-viewer/test/contraste.test.ts`)
son propuestas de diseño, no exigencias de WCAG. La paleta D2 falla en
panel/fondo, franja/panel, cabecera de tabla/panel, divisor/panel y roles que
comparten color; en fila alterna cumple.

§1 y la enmienda 2026-12-22 siguen vigentes para el visor. No hay efecto en
coordenadas, unidades, precisión ni contratos.

## Consecuencias
- Cambian todas las capturas y las pruebas que fijan colores o fuentes.
- Hasta el corte 6 el visor conserva cabecera, barra de estado y disposición.
- Sin efecto en coordenadas, unidades ni precisión.
- Reversible: sin migraciones ni contratos.
- No se afirma cumplimiento WCAG global ni «sin regresiones».

## Alternativas descartadas
- Tokens separados para gestión: rompen la fuente única.
- Cambiar todo el visor ahora: mezcla paleta con reescritura de interfaz.
- Fuentes por CDN: contradice los ADR 0024 y 0027.

## No decide
Creación de cuentas, vínculo levantamiento–modelo ni M4.
