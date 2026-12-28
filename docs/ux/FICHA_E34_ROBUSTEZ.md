# Ficha — Encargo 34: robustez y verdad documental

Origen: auditoría de Opus 5.6 del 2026-12-24 (§5). Aprobado por el usuario el 2026-12-24. Las decisiones A2–A8 de esa auditoría **no** están aprobadas: no se cambia `CLAUDE.md`, ni cuentas o membresías, ni `clasificacion_max`.

Rama `encargo-34-robustez`. Fuera de alcance: `contracts/`, `reglas.py`, `geo-core`, roles y visor. Coordenadas, unidades y precisión: sin efecto. Migraciones: ninguna.

Rutas relativas a `server/`. [H] comprobado leyendo; [S] efecto esperado, sin ejecutar.

## Hallazgos que cubre

| # | Hallazgo | Corrección |
|---|---|---|
| 1 | La API responde 422 pero deja creada la incidencia (`punto` o `camara` inválidos). [H] | Validar `issue/1` dentro de la transacción |
| 2 | Sin `STATIC_ROOT` en producción. [H] | Obligatorio en `prod`; los sirve el proxy |
| 6 | Los 500 no dejan traza en producción. [H] | `LOGGING` a consola, sin cuerpos ni claves |
| 7 | Las siembras FIXTURE de Topografía y Seguimiento corren contra cualquier base. [H] | Ajuste `SIEMBRA_FX`, apagado en `base` |
| 8 | Ingreso con usuario de 65 a 150 caracteres: la auditoría del bloqueo no cabe. [H] 500 en PostgreSQL. [S] | Auditar un identificador acotado |
| 9 | Byte NUL sin filtrar en la API y en dos envíos de pantalla. [H] 500 en PostgreSQL. [S] | Rechazo común en ambas API y en los dos envíos |
| 10 | CSV con textos más largos que la columna. [H] | Validar largos en el servicio, con error por fila |
| 11 | `responsable=U-` con un número enorme. [H] | Acotar y responder 422 |
| 12 | Verificar y anular no bloquean la línea; un cruce con la emisión rompe la auditoría del corte. [H] | Bloquear la línea, con la hora tomada después |
| 13 | (a) dos importaciones chocan en la versión; (b) el ingreso puede buscar una fila recién borrada; (c) dos subidas iguales comparten temporal. [H] | (a) bloquear el proyecto; (b) reintentar; (c) temporal único |
| 14 | Variables sin documentar en `prod.py`. [H] | Exigir el almacén, avisar si falta la clave, tabla única |
| 15 | `asgi.py` usa `local` por defecto. [H] | Exigir la variable |
| 17 | Compartir por API salta dos controles de la pantalla. [H] | Mover el control al servicio |
| 20 | Documentos de estado atrasados. [H] | T7 |

## Tareas y criterios

| T | Hallazgos | Criterio medible |
|---|---|---|
| T1 | 1, 17 | `punto` o `camara` inválidos, o con NaN: 422, 0 filas y correlativo intacto. Compartir por API sin clave: rechazo sin cambios |
| T2 | 8, 9, 11 | NUL en cada campo y ruta, usuario de 100 caracteres e id enorme: ningún 500 en ambos motores. El usuario de 100 queda bloqueado |
| T3 | 10, 13a | Largo excedido: 422 con número de fila y 0 filas creadas |
| T4 | 12, 13 | Dos hilos por caso sin excepción ajena; `auditar_corte` verdadero. Negativo: sin el bloqueo, la prueba falla |
| T5 | 7 | Con `SIEMBRA_FX` apagado: `CommandError` y 0 filas. En `local`, activo solo con SQLite |
| T6 | 2, 6, 14, 15 | Sin `JEJ_STATIC_ROOT` o `JEJ_ALMACEN_DIR`, `prod` no inicia. `collectstatic` termina. Un 500 deja traza sin cuerpo ni clave |
| T7 | 20 | Una sola línea base, copiada de la última CI verde de `main`; todos los informes enlazados |

Dependencias: T3 antes de T4; T7 al final. Riesgo: una prueba verde en SQLite no cierra T2, T3 ni T4 (las pruebas `pg` se verifican en el job `linux-pg`).

Cierre: `/verificar-cambios`, subagente `reviewer` y `docs/INFORME_ENCARGO34.md`.
