# Lecciones verificadas

Cada una con su fuente. Si pasa a regla con alcance en `.claude/rules/`, se reemplaza por un enlace.

1. **GLTFLoader «sanea» los nombres de nodo** (quita `.` y espacios): la identidad se lee de `extras.jej_id`. → `.claude/rules/visor.md`; ADR 0023.
2. **three-mesh-bvh reordena los índices** por defecto y desfasa el picking: `computeBoundsTree({ indirect: true })`. → `.claude/rules/visor.md`; ADR 0023.
3. **pytest necesita `--ds=config.settings.test`** porque pixi fija `DJANGO_SETTINGS_MODULE=config.settings.local`. → `.claude/rules/pruebas.md`; `docs/INFORME_ENCARGO1.md`.
4. **Playwright usa el Chrome instalado** (`channel: "chrome"`), sin descargar navegadores; con WebGL por software no se mide FPS. → `.claude/rules/pruebas.md`; `docs/INFORME_ENCARGO2.md`.
5. **`round` de Python y `toFixed` de JS dan SHA distintos en empates**: se usa redondeo medio-par escalado con aritmética entera (`jej.canonico/2`). → `.claude/rules/precision-espacial.md`; `docs/INFORME_ENCARGO1.md` (T1).
6. **Un trazado sin TIE_OUT salía «publicable»**: `no_evaluado` también bloquea. → `.claude/rules/ingenieria-datos.md`; `docs/INFORME_ENCARGO1.md` (T2).
7. **Ficha inconsistente**: SP3 en S10/0,0 dejaba un vano de 70,003 m sobre el máximo FIXTURE; se corrigió a S04/5,0. Verificar siempre una ficha de Opus con los oráculos antes de implementarla. `docs/INFORME_ENCARGO1.md`.
8. **Un oráculo de prueba puede estar mal**: el centro de S09 es donde está la válvula; el picking acertó y el test fallaba. `docs/INFORME_ENCARGO2.md`.
9. **`pixi run lint` y `pixi run test` ejecutan `npm ci`** en cada corrida (`depends-on` en `pixi.toml`); es normal que tarden unos segundos.
10. **`/model <x>` escribe en la configuración GLOBAL del usuario**; para cambiar solo la sesión usar `s` en el selector, `--model` o `--agent`. Fuente: documentación de Claude Code (model-config), 2026-12-10.
11. **Fusión por squash: `git cherry` no basta** para decidir que una rama ya está en `main` (todos sus commits salen «no aplicados»). Se compara `headRefOid` del PR fusionado con la rama y la lista de archivos contra el commit de fusión. Fuente: ficha E-H2 (2026-12-14); procedimiento en `docs/PROCESO_RAMAS_Y_WORKTREES.md`.
