# Informe del encargo 61 — templo SOFOS: fondo de Inicio (2026-12-30)

Informe breve escrito **después** del encargo, a partir de sus commits, las pruebas que quedaron en el repositorio, la ficha (Opus 5.6) y `docs/INFORME_ENCARGO65.md`. No agrega resultados que no consten allí.

- Modelo ejecutor de los commits: `claude-sonnet-5-6` (según su firma).
- Rama `encargo-61-templo-fondo`, integrada en `encargo-64-viewer-emision`; local, sin push ni PR, sin CI.
- Efecto en coordenadas, unidades y precisión: ninguno. No cambia `contracts/`, `reglas.py` ni `geo-core/`.
- Datos: templo sintético (FIXTURE); no reproduce ningún edificio real. Los recursos web llevan aviso de derechos reservados (ADR 0010, nota).

## Entregado, por commit
| Commit | Qué |
|---|---|
| `dd90ae0` (T1) | `scripts/gen_templo_fx.py` (nube, IFC y geometría del fondo web), generalización de `gen_patio_fx.py`, pruebas en `tests/topo` |
| `38073af` (T3) | Escena WebGL2 propia `templo.js`, imágenes prerenderizadas, `web-viewer/scripts/afiche-templo.mjs`, `static/ORIGEN.md` |
| `b77c665` (T3) | Revisión de diseño C1-C7: la nube se muestrea en el navegador y `templo.bin` queda solo con mallas |
| `0ab173c` (T4) | Inicio con el templo de fondo, miniatura dentro de la ficha, paneles; `image/webp` en la aplicación y en las dos plantillas nginx |
| `b7fb5ac` | Aviso de derechos en los recursos; imagen de 800 más liviana |
| `54f55c1` (T5) | `web-viewer/e2e-viewer/inicio-templo.spec.ts`; botones de 44 px en Inicio; se retira la medición de rejilla de Inicio en `recorrido.spec.ts` |

## Diferencias con la ficha que se ven en el código
- **T2 no hecha:** no hay paquetes «Templo · nube» ni «Templo · modelo» en la demostración (`viewer_fx.py`).
- `templo.js` pesa 19,9 kB; la ficha pedía 14 kB o menos y la prueba fija 20 kB.
- El fondo web ya no trae los 48.000 puntos en `templo.bin` (cambio de la revisión C1-C7).

## Verificación que consta
`docs/INFORME_ENCARGO65.md`, sobre la rama integrada: Playwright `inicio-templo` 6 pasadas (1 worker), gris máximo bajo texto 76,7 (límite 80). Capturas fuera del repositorio. No consta un resultado propio del encargo 61 antes de la integración.

No ejecutado según ese informe: Linux, nginx, systemd y CI.
