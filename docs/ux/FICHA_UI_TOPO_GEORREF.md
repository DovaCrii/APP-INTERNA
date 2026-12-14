# Ficha UI Topografía y asistente de georreferencia — Topo-0 T14 + G1 T11 · Opus 5.5, 2026-12-14

Resumen fiel del encargo recibido, guardado por Sonnet 5.5. Estado: **APROBADA por el usuario (chat, 2026-12-14) con las 8 recomendaciones D-U1…D-U8.** Rama `encargo-12-topo-ui` (creada desde `encargo-12-topo`). Otro agente trabaja en `worker/jej_topo` en otro worktree: no se toca. No se toca `contracts/`, `reglas.py`, `geo-core` ni `jej_kernel/geo.py`; un cambio en `contracts/` requiere aprobación humana y, si una tarea lo exige, se detiene.

Nota de fidelidad: el encargo detalla solo T0, T1, T2 y T15 (esta entrega). T3–T14 y T16 se listan abajo por lo que el encargo menciona de ellas; su contenido completo lo define la ficha de Opus y NO está reproducido aquí (no se inventa).

## Decisiones aprobadas
- **D-U1 (b)** El EPSG de la cabecera del archivo se muestra solo DESPUÉS de confirmar la declaración y solo para comparar. Nunca precargado ni sugerido.
- **D-U2** Matriz de roles (abajo).
- **D-U3** Validación de EPSG por REVISOR + COORDINADOR + DIRECCION, siempre distinto del declarante. (La matriz de `georref.validar` en `roles.py` es COORD_BIM y REVISOR; DIRECCION equivale a Coordinador BIM.)
- **D-U4** El Mandante ve solo lo compartido: Resumen y Derivados, sin coordenadas absolutas salvo EPSG_VALIDADO. Requiere un ADR nuevo que extienda ADR 0030 a topografía (siguiente número libre en todas las ramas; estado PROPUESTO).
- **D-U5** Archivar con motivo; nunca eliminar.
- **D-U6** Puntos de control con filas htmx y CSV.
- **D-U7** Medidas del shell provisionales, como tokens.
- **D-U8** La UI no trae valores por defecto de tolerancias; las pruebas usan FIXTURE marcado.

## Matriz de roles (acciones `topo.*` y `georref.*`)
DIRECCION equivale a Coordinador BIM. ADMIN solo lee (como `diseno.*`). TOPOGRAFO pertenece al perfil «Proyectista».

| Acción | Roles |
|---|---|
| `topo.ver` | ADMIN, COORD_BIM, PROYECTISTA (ESPECIALISTA, MODELADOR, TOPOGRAFO), REVISOR. MANDANTE y CLIENTE_OBSERVADOR solo lo compartido (la proyección en las vistas es T13; en `roles.py` solo existe la acción) |
| `topo.subir`, `topo.importar_aerogeo` | COORD_BIM, TOPOGRAFO |
| `topo.procesar` | COORD_BIM, TOPOGRAFO |
| `georref.declarar`, `georref.confirmar_vinculo` | COORD_BIM, TOPOGRAFO |
| `georref.validar` | COORD_BIM, REVISOR; el validador debe ser distinto del declarante (regla de servicio) |
| `topo.publicar` | COORD_BIM, REVISOR |
| `topo.compartir_mandante` | COORD_BIM |
| `topo.archivar` | COORD_BIM |

## Reglas duras para toda la UI (dejarlas como pruebas donde ya apliquen)
1. Nada sugiere EPSG automáticamente (R5).
2. El estado de georreferencia nunca sube sin una acción humana declarada; solo puede BAJAR sin confirmación humana (R3) y se anuncia.
3. El Mandante no ve coordenadas absolutas si el estado ≠ EPSG_VALIDADO.
4. Publicar bloqueado con marco incompatible muestra el motivo en texto visible (POST 409).
5. El estado se guarda SOLO como salida de `jej_kernel.georref_estado.derivar_estado`; nunca se edita a mano. Ninguna lectura (GET, sondeo, job terminado) lo cambia. Importar un manifiesto no lo cambia.
6. Declarar exige `confirmar=True`. Actor de servicio o IA: nunca confirma ni escribe (PermissionDenied / 403).
7. Sin valores numéricos de ingeniería por defecto: tolerancias y mínimos vienen del usuario con fuente; las pruebas usan FIXTURE.
8. Coordenadas de entrada: un solo separador decimal (coma o punto), sin separador de miles; con más de uno, error «Use un solo separador decimal, sin separador de miles.». float64 en el servidor. Golden de ida y vuelta (es-CL → float64 → pantalla → copia técnica) con diferencia 0; se rechazan `1.234,5,6` y `1.234.567`.

## Tareas
- **T0** Esta ficha. Commit.
- **T1** `server/accounts/roles.py` + `server/tests/django/test_roles_y_config.py`: acciones `topo.*` y `georref.*` con la matriz exacta (test parametrizado; acción desconocida → `AccionDesconocida`; CLIENTE_OBSERVADOR sin acciones de escritura; actor de servicio/IA sin permiso de escritura).
- **T2** `server/topografia/{apps,models,servicios,textos}.py` + migración + `server/tests/django/test_topografia_servicios.py`: modelos Levantamiento (id, proyecto, nombre, tipo LAS/LAZ/COPC/GeoTIFF/Manifiesto, sha256 inmutable, archivado + motivo, compartido_mandante), declaración/marco de georreferencia (según survey-frame-1 y frame-link-1, usando `derivar_estado` sin reimplementarlo) y registro mínimo de jobs/derivados si hace falta. Servicios: `declarar` (confirmar=True obligatorio), `vincular`, `validar`, `archivar`, `importar_manifiesto` (con `jej_topo.ingreso` e `ifc_georef` si aplica). Controles negativos: declarar sin confirmar → error y estado intacto; servicio/IA → PermissionDenied; validador = declarante → rechazo; importar manifiesto no cambia el estado; toda lectura deja el estado idéntico; el estado solo baja sin confirmación (R3) y se anuncia.
- **T3–T14, T16** Definidas por la ficha de Opus; fuera de esta entrega. Conocidas por mención: T11 asistente G1 de ingreso (3 pasos; la IA no puede confirmar), T13 proyección de vistas del Mandante, T14 UI Topografía (D-U6 filas htmx + CSV; D-U7 tokens provisionales).
- **T15** Solo en paralelo si T2 ya definió `textos.py`. El encargo no describe su contenido.

## Qué NO afirmar
- Que la plataforma valida EPSG o datum: solo exige declararlos y los compara por igualdad («Georreferencia NO validada» salvo EPSG_VALIDADO).
- Que un vínculo (PTL) es una transformación geodésica rigurosa o que prueba exactitud absoluta.
- «Sin regresiones».
- Que la georreferencia de algún levantamiento real está resuelta en datos (C-15: modelo definido, datos pendientes).
- Que la cabecera del archivo determina el EPSG: solo sugiere y solo se muestra tras confirmar (D-U1 b).
