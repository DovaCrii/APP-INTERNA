# Informe: 404 para el no miembro en las API (ADR 0043 D1, errata E4)

Modelo ejecutor: `claude-sonnet-5-6`.

## Cambio
- `server/accounts/acceso.py`: `proyecto_de_miembro` y `NoMiembro`; una sola consulta, así proyecto inexistente y proyecto ajeno no se distinguen.
- `server/registro/api.py` y `server/seguimiento/api.py`: todas las rutas de proyecto la usan y responden `404 {"detalle": "No encontrada."}` en ambas API.
- Sin sesión sigue 401, resuelto antes de buscar el proyecto. Miembro sin la acción sigue 403.
- Un superusuario sin membresía en el proyecto también recibe 404 (antes 403).
- Sin cambios en `contracts/`, `jej_kernel`, `geo-core`, `roles.py` ni migraciones.

## Rutas revisadas
Las dos API django-ninja: 22 rutas de proyecto (matriz) y 6 sin proyecto (`auth/*` y `notificaciones*`, que ya filtran por membresía vigente y responden 404 a lo ajeno).

## Pruebas
`server/tests/django/test_matriz_api_404.py`: inventario contra el OpenAPI (una ruta nueva sin clasificar falla), 401 anónimo, 404 de no miembro (incluidos un superusuario sin membresía y un miembro de otro proyecto), que un rol permitido no reciba ese 404 (salvo el Mandante ante una incidencia no compartida), matriz de los 8 roles y control negativo (cada ruta, sin protección, hace fallar la comprobación). La columna de miembros se fijó ejecutándola contra el código anterior.

Expectativas existentes que pasan de 403 a 404 (solo estas tres):
1. `test_registro_api.py`: no miembro, `GET .../entregables`.
2. `test_registro_api.py`: proyecto inexistente, `GET .../entregables`.
3. `test_seguimiento_api.py::test_crear_422_y_403`: no miembro, `GET .../incidencias`.

En `test_registro_api.py` además se renombró esa prueba (`..._404_entregable_inexistente_403`). E31 edita el mismo archivo: el cambio son tres líneas.

## Verificación
| Comando | Resultado | Pruebas | Observación |
|---|---|---|---|
| `pixi run lint` | verde | - | ruff, esquemas y tsc |
| `pixi run pytest -m "not e2e"` | verde | 1808 pasan, 11 omitidas | |
| Vitest, `e2e`, `e2e-gestion`, `e2e-visor` | no ejecutados | - | encargo limitado a lint y pytest; no se tocó web ni HTML |

## Pendientes para decidir (no se cambiaron)
1. **Entregable inexistente pedido por un miembro con permiso** sigue respondiendo 403. D1 dice que el 403 queda solo para quien no tiene la acción, pero solo nombra «proyecto inexistente», y una prueba existente espera 403.
2. **Vista HTML de Topografía** (fuera de las API): sin sesión busca el proyecto antes de revisar la sesión, así que un anónimo recibe 404 si no existe y 403 si existe. Además ADR 0043 D1 pide 302 sin sesión y hoy es 403.
3. D1 pide «cuerpo idéntico en el HTML y en las dos API»; se entendió idéntico entre «ajeno» e «inexistente», y además igual entre las dos API. El HTML mantiene su propia página 404.

## Límites
- **422 antes que 404:** django-ninja valida cuerpo y parámetros antes de entrar a la ruta. Un usuario autenticado que envía una petición mal formada recibe 422, sea o no miembro y exista o no el proyecto. No revela qué proyectos existen, pero no es el 404 de D1.
- `knowledge/ESTADO.md` no se actualiza en esta rama para no chocar con E31; queda pendiente para después de integrar ambas.

## Efecto en coordenadas, unidades y precisión
Ninguno.
