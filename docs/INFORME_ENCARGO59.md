# Informe del encargo 59: SOFOS Viewer integrado y correcciones

Fecha: 2026-12-30. Modelo ejecutor: `claude-sonnet-5-6`. Rama local `encargo-59-viewer-integrado`, sin push ni PR.

## Alcance
La rama reúne los encargos 51 (relieve), 56 (aplicación independiente), 57 (comando de preparación) y 58
(despliegue), y sobre ella la ficha de correcciones del 2026-12-30: B1 a B7, D1, D3, M1 a M8 y la revisión
independiente R1 a R3, R5 y R8 a R12. Sin cambios en `contracts/`, `reglas.py` ni `geo-core/`. Coordenadas, unidades y
precisión: sin efecto (presentación y datos FIXTURE).

## Desviaciones de la ficha (para la revisión de Opus)
- B1: además de `object-fit:contain`, la máscara del desvanecido se dimensiona a la imagen 16:9 (con
  `container-type:size` en la vista); con la máscara sobre la caja quedaba un borde recto. A 1440 todavía se
  percibía una zona lisa en Inicio y Emitir (corregido en C1). Las miniaturas guardadas
  antes de este cambio y que no sean 16:9 se verían recortadas.
- B1: el recorte une las zonas libres y, si no cabe en el lienzo (teléfono vertical), se rellena con el mismo color.
  El color vive en el token `--escena-miniatura`.
- B4: «Paralela» usa peso 500 pulsado o no; al cambiar de ancho movía el encuadre.
- D1: la primera miniatura espera 1 s de carga estable (FIXTURE) y el servidor no pisa una existente
  (`If-None-Match: *`, 412).
- M2: Accesos conserva 124 px de relleno para no cruzarse con «‹ Personas».
- M4: las versiones reemplazadas conservan «Reemplazada por la versión N».
- B5: el ADR 0054 no menciona 0.10; no se cambió.

## Segunda revisión de Opus (C1 a C4, I1 a I4)
Aplicados en el orden pedido, con comprobaciones en `web-viewer/e2e-viewer/recorrido.spec.ts`.
- C1: `.vista:has(>img)` con `mix-blend-mode:lighten`. Diferencia medida en la zona sin modelo, de 3 a 6 niveles
  (criterio 9); sin mezcla, de 9 a 40; píxeles de modelo cambiados, de 0 a 0,7 %. A la vista no se nota la rejilla
  sobre el modelo.
- C2: menú de usuario sobre la barra de herramientas. C3: la demostración carga las miniaturas de
  `<paquetes>/miniaturas/` (con carpeta durable, todas las versiones; sin carpeta, avisa y sigue). C4: los errores del
  formulario se limpian al corregir. I1, I2, I4: ancho de la tabla, columnas y orden «Emitir», «Abrir».
- I3: recorte de la miniatura. Estanques 0,60 x 0,90 y Rack 0,68 x 0,90 del cuadro, centrados, sin tocar el borde.

## Verificación local (Windows, sin `pixi run` ni `npm ci`; comandos directos con el entorno de e41)
Con todo el código de la segunda revisión, salvo donde se indica.
| Comando | Resultado |
|---|---|
| ruff check y format, `lint_schemas` | verde, 0 hallazgos |
| pytest sin e2e | 2902 pasadas, 38 omitidas, 2 deseleccionadas |
| `server/tests/viewer` | 112 pasadas |
| pytest e2e | 2 pasadas, 10 omitidas |
| tsc, Vitest, build | verde; 889 pruebas en 42 archivos |
| Playwright de gestión (completa) | 311 pasadas, 2 fallidas: `cuentas-diseno` 1280 y 360 por tiempo agotado (60 s) con el equipo cargado; no se repitieron. «E42b menú de usuario» pasa a 1280 y 360 |
| Playwright del visor (puerto 5184) | **incompleta**: se detuvo en 181 de 622. 3 fallidas: `a11y-v3` T14 oscuro compacta (1,8 min, sin diagnosticar), `carga` (puerto 5174 escrito) y `legibilidad` T-t6 (inestable en la primera vuelta) |
| Recorrido `e2e-viewer` | 1 pasada con el código final de la aplicación. Las dos últimas corridas, con el equipo al 100 % de CPU, **fallaron**: una midió 14 niveles en la rejilla de Inicio 1440 (4 repeticiones posteriores dieron 4) y otra agotó 90 s cargando la nube |

La suite completa anterior del visor (antes de la segunda revisión) dio 619 pasadas y 3 fallidas (`carga`,
`legibilidad` y `visor-encuadre` IFC 1280, este último corregido en `4e73d1c`).

La generación de la nube y los IFC (entorno `geo`) conserva los colores, incluida la línea L-203.

Pesos medidos en el recorrido: miniaturas de 199 a 472 kB; Archivos con 6 filas, sin caché, 2 320 833 bytes en
total, de ellos 1 906 404 en miniaturas (antes del recorte I3, 1 580 075 y 1 166 662).

## Pendiente y no probado
- Repetir con el equipo libre: Playwright del visor completo, recorrido y `cuentas-diseno`. Las corridas dirigidas de
  `a11y-v3`, `carga`, `legibilidad` y `visor-encuadre` se detuvieron sin resultado.
- CI, pruebas `pg`, la guía de instalación (todo NV), Linux, teléfono físico y navegadores distintos de Chrome.
