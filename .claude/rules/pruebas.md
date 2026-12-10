---
paths:
  - "server/tests/**"
  - "web-viewer/test/**"
  - "web-viewer/e2e/**"
  - "pyproject.toml"
  - "web-viewer/playwright.config.ts"
  - "web-viewer/vitest.config.ts"
  - "bench/**"
---
# Pruebas
- pytest usa `--ds=config.settings.test` (addopts) porque pixi fija `DJANGO_SETTINGS_MODULE=config.settings.local`; no quitarlo.
- Marcador `e2e` separado: `pixi run test` lo excluye y `pixi run e2e` lo corre.
- Playwright usa el Chrome instalado (`channel: "chrome"`), sin descargar navegadores; WebGL por software: no medir FPS ahí.
- Oráculos analíticos en float64 desde el route-model, no desde el código bajo prueba. Incluir controles negativos.
- `bench` es informativo (sin umbrales); no commitear resultados salvo que la ficha lo pida.
