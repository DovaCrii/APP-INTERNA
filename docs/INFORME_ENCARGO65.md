# Informe de los encargos 64 y 65 — templo con registro libre, y registro solo con correo de la oficina (2026-12-30)

- Modelo ejecutor: `claude-sonnet-5-6`. Ficha del encargo 65: Opus 5.6, 2026-12-30.
- Rama `encargo-64-viewer-emision`; local, sin push ni PR, sin CI.
- Efecto en coordenadas, unidades y precisión: ninguno. Sin migraciones ni dependencias; no cambia `contracts/`, `reglas.py` ni `geo-core/`.
- Datos: solo FIXTURE, con el dominio reservado `oficina.invalid`.

## Encargo 64: integración
- Fusión de `encargo-62-registro-libre` con `encargo-61-templo-fondo`. Conflictos en `inicio.html` y `_viewer_comun.py`; se conservan ambos comportamientos.
- Inicio sobre el templo: «Su usuario es…» separada 8 px del texto anterior; el aviso de Inicio va en panel.
- `recorrido.spec.ts` en Personas (y=130 en vez de 124): se medía en el primer cuadro de la animación `entra` de `.cuadro` (`translateY(6px)`, `currentTime` 0, `offsetTop` ya correcto). La prueba espera el fin de la animación; el umbral no cambia.
- ADR 0010: nota sobre los derechos reservados de los recursos del templo; la decisión no cambia.
- El encargo 61 no dejó informe en su momento; se escribió después en `docs/INFORME_ENCARGO61.md`.

## Encargo 65: correo de la oficina
- `JEJ_REGISTRO_DOMINIO` obligatoria con el registro en `1`; el correo declarado se exige de ese dominio y único entre cuentas activas. No se verifica ni se envía nada; no va a auditoría.
- «Cuentas por asignar», «Asignar» y «Rechazar» muestran el correo (o «Sin correo declarado»).
- Dos decisiones de texto que la ficha no fijaba: la nota de «Crear cuenta» suma la frase nueva a la anterior, y «Asignar» conserva el aviso sobre el nombre junto al nuevo.
- Un servidor ya instalado con el registro encendido no inicia tras actualizar hasta definir la variable (guía, paso 6).

## Observado, sin cambiar
- A 390, el texto de «Rechazar cuenta» en «Asignar» queda más ancho que su botón; ya ocurría en el encargo 62.

## Verificación local (Windows)
Los resultados van en la tabla; lo que no figura no se ejecutó.

| Comprobación | Resultado |
|---|---|
| `pytest -m "not e2e"` (una corrida) | 2953 pasadas, 40 omitidas |
| pytest del viewer (`config.settings.viewer_test`) | 174 pasadas (151 tras el E64) |
| `pytest -m e2e` | 2 pasadas, 10 omitidas |
| `lint_schemas`, `tsc --noEmit` | sin hallazgos |
| `ruff check` y `ruff format --check` | 1 E402 en `viewer_prod.py` y 2 archivos sin formato, anteriores a estos encargos |
| Playwright `inicio-templo` (1 worker, puerto 8796) | 6 pasadas; gris máximo bajo texto 76,7 (límite 80) |
| Playwright `recorrido` (tras el E64, antes del E65) | 1 pasada |
| Capturas de Chrome a 1440 y 390 | Inicio, «Crear cuenta» y «Asignar»; sin desborde horizontal en las dos últimas |

No ejecutado: pruebas `pg` (incluida la concurrencia del mismo correo), Vitest, suite completa del visor en navegador, Linux, nginx, systemd y CI. No se afirma «sin regresiones».

## Correcciones posteriores (2026-12-30, revisión de diseño e integración del encargo 63)
- Botones de «Asignar», «Rechazar» y «Quitar acceso» sin desborde a 390 y 360 (lo observado arriba queda corregido).
- Aviso al asignar o rechazar, al comienzo de la ficha de Inicio; texto propio para la cuenta registrada sin proyecto; «Falta segundo factor» solo cuando es obligatorio.
- `actualizar` detiene la web antes del respaldo y la vuelve a encender si el respaldo falla.
- E402 y formato de ruff corregidos.
- Capturas FIXTURE a 390 y 1440 (fuera del repositorio).
- Verificación: `pytest -m "not e2e"` una corrida con 1 falla (prueba de «Personas» sin factor para quien mira), 3078 pasadas y 40 omitidas; corregida la prueba, se repitieron solo las afectadas. Viewer 177 pasadas; `ruff check` y `format --check` de `server` y `scripts` sin hallazgos; Playwright `inicio-templo` 6 pasadas. No ejecutados: `recorrido`, pytest `e2e`, Vitest, `pg`, Linux y CI.
