# Plataforma J.E.J. — APP-INTERNA (instrucciones para Claude Code)
Español de Chile, conciso. Este archivo manda sobre `D:\I+D\CLAUDE.md` para este repositorio.

## 0. Separación de modelos (regla más alta)
- **Opus 5.5** (`claude-opus-5-5`, esfuerzo medium) SOLO planifica: investiga, diseña, decide opciones y entrega fichas. No edita archivos ni ejecuta comandos que cambien estado.
- **Sonnet 5.5** (`claude-sonnet-5-5`) implementa, depura, refactoriza, prueba, documenta lo implementado y hace revisiones rutinarias (subagente `reviewer`).
- Modelo del proyecto: `opusplan` (en `.claude/settings.json`): Plan Mode = Opus; fuera de Plan Mode = Sonnet. Planificación aislada y de solo lectura real: `claude --agent planner` o el subagente `planner`.
- Antes de editar, confirmar con `/model` que el activo es Sonnet 5.5. Para cambiar de modelo, usar la opción «solo esta sesión» del selector (`s`): `/model <x>` escribe en la configuración GLOBAL del usuario.
- Prohibido: implementar con Opus, escalar implementación a Opus, aceptar fallback o sustitución silenciosa de versión. Si no se puede cumplir, detenerse y avisar.
- Bloqueo arquitectónico durante la implementación: pausar, volver a Plan Mode (Opus), aprobar el plan nuevo y reanudar con Sonnet.
- Sonnet sigue la ficha aprobada y reporta desviaciones. Si hay que guardar la ficha en el repo, la escribe Sonnet.
- **Diseño y flujo pasan por Opus:** el diseño de la página (layout, componentes, estados, accesibilidad), el flujo de usuario y toda decisión de arquitectura o de modelo de cálculo las define Opus en una ficha antes de implementar. Sonnet no decide diseño: si falta una definición, se detiene y pregunta. Tras implementar, Opus revisa el resultado (capturas y código) y emite las correcciones de diseño; Sonnet las aplica.
- Este archivo no impone restricciones técnicas; las garantías reales están en settings, agentes y permisos.

## 1. Proyecto y estado
Plataforma web interna J.E.J. (ingeniería, BIM, geomática, 4D), software abierto, on-premise.
Estado: encargos 1 a 7 (contratos, kernel, Django, visor v2/v3, motor hidráulico H1/H1b) y el MVP base (registro, seguimiento, paquete, topografía, gestión visual; PR 13 a 19) integrados en `main` (PR 18 y 19 fusionados el 2026-12-14). Estado vivo, línea base de pruebas y decisiones abiertas: `knowledge/ESTADO.md`.
Pila vigente (no cambiar sin ADR): Django 6.1 + django-ninja + django-tasks-db (BD: PostgreSQL con pool, ADR 0002 aceptado el 2026-12-10); kernel Python puro `server/jej_kernel` (sin Django); visor Vite + TypeScript sin framework + three 0.187 + three-mesh-bvh 0.10; entorno `pixi` (`docs/VERSIONES.md`).
Carpetas: `contracts/` (esquemas JSON = origen único de formatos; fixtures sintéticos) · `server/jej_kernel/` · `server/{core,accounts,projects,design,registro,seguimiento}/` · `server/jej_{hidraulica,paquete,topo}/` · `worker/jej_worker/` · `web-viewer/src/{geo-core,scene,medir,nav,sketch,…}` · `bench/` · `docs/` · `spikes/` (desechables, no modificar).

## 2. Comandos (PowerShell, raíz del repo)
`pixi install` · `pixi run lint` · `pixi run test` (pytest sin e2e + Vitest) · `pixi run e2e` · `pixi run bench` · `pixi run migrate` · `pixi run dev` · `pixi run gen-visor-fx` · `pixi run test-visor` · `pixi run build-visor` · `pixi run e2e-visor` (Playwright, Chrome instalado).
Verificar un cambio: skill `/verificar-cambios`.

## 3. Reglas de ingeniería (no negociables)
- Ningún valor numérico de ingeniería por defecto en código: todo valor es FIXTURE marcado o viene de una fuente citada.
- En el repo solo datos sintéticos; nada de clientes ni del piloto.
- Marcos espaciales inmutables sin arnés de regresión (ADR 0004): GLB Y-up mm → escena Z-up mm → proyectado E/N/EL m; float64 en CPU, float32 relativo a RTC en GPU.
- Cambios en `contracts/`, `server/jej_kernel/reglas.py` y `web-viewer/src/geo-core/` requieren aprobación humana previa.
- No tocar plantillas ni entregables CAD cerrados; un solo agente por aplicación CAD.
- Cada PR declara su efecto sobre coordenadas, unidades y precisión (`docs/PR_TEMPLATE.md`).
- El visor original NO es recuperable: el actual es una reconstrucción por contrato (ADR 0023, `docs/visor/CONTRATO_FUNCIONAL.md`); nunca afirmar «sin regresiones».

## 4. Disciplina y terminado
- Marcar [H] hecho verificado / [E] estimación / [S] suposición / NV no verificado. No inventar archivos, resultados ni benchmarks.
- Cambios pequeños y reversibles; commits revisables; decisiones relevantes como ADR (`docs/adr/0000-plantilla.md`).
- Terminado = criterios de la ficha cumplidos + pruebas de flujos críticos (con controles negativos) + `/verificar-cambios` en verde + efecto en coordenadas revisado + informe con modelo ejecutor, archivos tocados, pruebas y límites.
- Al cerrar un encargo: `docs/INFORME_ENCARGO<n>.md` y actualizar `knowledge/ESTADO.md`.
- Asistente AI futuro: no modifica nada sin confirmación; no se envían datos de clientes a APIs externas sin política aprobada.

## 5. Referencias (no se cargan; leer cuando aplique)
- `knowledge/INDEX.md` (mapa) · `knowledge/ESTADO.md` · `knowledge/LECCIONES.md`.
- ADR vigentes: 0002 pila servidor (aceptado 2026-12-10, PostgreSQL con pool) · 0004 marco espacial · 0005 identidad `jej_id` y SHA canónico/2 · 0012 el trazado es la fuente, el 3D es derivado (ChangeSet → DesignVersion) · 0016 intercambio E1 JSON / E2 DXF, sin importación parcial · 0017 plano rápido BORRADOR frente a lámina oficial en CAD · 0018 cuatro relojes con procedencia y C1 · 0023 visor reconstruido por contrato. Aceptados el 2026-12-15 por el usuario (ficha O-5; «aceptado» = decidido, no implementado): 0006 almacén global con procedencia · 0010 licencias · 0024 tokens y marca del visor · 0025 motores hidráulicos · 0026 fricción en la banda de transición · 0027 visor v3, interfaz de ingeniería · 0028 MVP Aero/p340 · 0029 seguimiento, incidencias y avance C3 · 0030 visibilidad del Mandante · 0031 fechas de avance, hecho y registro · 0032 marcos por levantamiento · 0033 rescate ampliado de Aero* · 0034 Topografía en el worker · 0035 capa visual de gestión · 0036 perfil y exportaciones · 0040 entrada y navegación · 0042 presentación del Mandante y evidencia · 0043 aislamiento y membresías.
- ADR sin propuesto vigente; reservados sin archivo y diferidos: 0037–0039 y 0041; siguiente libre 0044 (tabla única de números y estados en `docs/adr/README.md`).
- Visión de producto, alcance A–D, UX, fases 0–5 y criterios de investigación de pila: `knowledge/archivo/CLAUDE_rector_2026-12-09.md` (copia íntegra del rector original).
