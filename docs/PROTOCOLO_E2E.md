# Protocolo de estabilidad E2E

Ficha E-H2 (2026-12-14). Aplica a `pixi run e2e-visor` y `pixi run e2e-gestion`, en local y en CI.

## 1. Alcance
- `e2e-visor` (`web-viewer/playwright.config.ts`) y `e2e-gestion` (`web-viewer/playwright.gestion.config.ts`, servidor FIXTURE `dev-fx` en 127.0.0.1:8791).
- Un solo Playwright a la vez por equipo. No correr `e2e-visor` y `e2e-gestion` en paralelo.

## 2. Registro obligatorio de cada corrida (también las rojas)
| Fecha | Commit (sha corto) | Entorno (local: equipo / CI: job + ImageOS-ImageVersion del runner) | Comando exacto | Total | Pasadas | Fallidas | Omitidas | Run id o ruta de log | Clasificación de la falla (código / prueba / entorno / sin diagnóstico) |
|---|---|---|---|---|---|---|---|---|---|

## 3. Sin reintentos silenciosos
- `retries: 0` (o ausente) en los configs de Playwright.
- Un «Re-run» en CI solo después de registrar la falla y clasificarla; la falla queda en la tabla.
- `--repeat-each` solo como diagnóstico local declarado.
- Sin `continue-on-error` en los jobs E2E (D-H2-2).

## 4. Cuarentena `@inestable`
- Etiqueta `@inestable` en el título de la prueba, con la fecha límite y la ficha o hallazgo que la abre.
- Plazo máximo: 7 días corridos o hasta el siguiente PR que toque el área, lo que ocurra primero. FIXTURE operativo: política pendiente (D-H2-3).
- Mientras haya alguna en cuarentena, el run principal usa `--grep-invert @inestable` y un paso aparte, informativo, la corre y la registra. Ese mecanismo se agrega a CI solo cuando exista la primera prueba en cuarentena, en un PR que la declare. Hoy no hay pruebas en cuarentena.
- Vencido el plazo, se corrige o se elimina con justificación; nunca se renueva en silencio.
- El cuerpo del PR lista todas las `@inestable` vigentes.

## 5. Gate
- Cuenta solo el run de los jobs sobre el `headRefOid` que se fusiona. Las corridas sobre commits anteriores son contexto, no gate.
- Evidencia mínima cuando una ficha cierra una inestabilidad (criterio aprobado por el usuario): 200 repeticiones locales + 3 corridas de CI en verde.
- `e2e-gestion` es bloqueante por protocolo: no se fusiona con rojo. Convertirlo en *required check* exige configurar la protección de ramas de GitHub (no configurada: NV).

## 6. Declaración explícita
Este protocolo no es garantía estadística:
- las fallas están correlacionadas por navegador, runner, imagen y carga;
- 0 fallas en n corridas no acota la tasa de falla futura, porque no hay independencia;
- solo describe lo observado.

## 7. Qué no afirmar
No afirmar «estable», «sin flakiness» ni «sin regresiones». Solo se afirma «n/n corridas registradas en verde sobre los commits X».
