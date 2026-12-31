# ADR 0056 — Ver varios archivos de un proyecto juntos

- Estado: aceptado por el usuario el 2026-12-31 (decisiones de la adenda 3 §3); implementado en rama local, sin despliegue
- Fecha: 2026-12-31
- Origen: ficha del encargo 66, adenda 3 (Opus 5.6, 2026-12-31); aprobación del usuario en el chat. La ficha es material de trabajo fuera del repositorio.
- Relación: 0032 (marcos por levantamiento), 0043 (aislamiento), 0048 (visor en línea) y 0054 (SOFOS Viewer). No cambia ninguno.

## Contexto
El visor abría un solo archivo. Superponer dos nubes, o una nube y un modelo, solo es correcto si ambos están en el mismo sistema de coordenadas, y el visor no puede deducirlo: el paquete guarda `origen_local_m` en el sistema del archivo original y solo indica si trae CRS, no cuál.

## Decisión
1. **El proyecto tiene un sistema de coordenadas** con nombre y fuente (ambos o ninguno), que fija un Administrador del proyecto. No cambia mientras haya versiones sin retirar o cargas vivas declaradas en él.
2. **Cada versión declara** si está en ese sistema: «Sí» o «No, o no lo sé». Se pregunta al subir cuando el proyecto ya tiene sistema; se corrige desde Detalle, con motivo y auditoría. Una versión nueva no hereda la respuesta. Lo publicado antes o por comando queda «Sin declarar».
3. **Solo las «Sí» se ven juntas**, y solo dentro de un proyecto. El primer archivo fija el origen de la escena; los demás se corren por la diferencia de sus `origen_local_m` (metros enteros, float64). No hay rotación, escala ni alineación.
4. **El servidor decide** (`visor/juntos/?v=<archivo>:<versión>`): primero visibilidad (lo que no se ve responde el mismo 404, sin decir cuál), después declaración, máximos (4 archivos, 2 IFC) y caja conjunta de a lo más 8.192 m por lado. Cada archivo deja su registro de apertura.
5. Los máximos y el lado de la caja son **FIXTURE** de interfaz, no tolerancias ni valores de ingeniería.

No se valida EPSG, datum ni zona (C-15 sigue abierta). `contracts/`, `reglas.py` y `geo-core/` no cambian: la declaración vive en la base y el paquete sigue inmutable.

## Consecuencias
- Una declaración equivocada produce una superposición creíble pero falsa. Se reduce con la pregunta explícita, la fuente del sistema, el aviso de cajas que no se tocan y el rótulo en las medidas entre archivos; no se elimina.
- Un IFC en coordenadas locales debe declararse «No, o no lo sé».
- El rendimiento y la memoria con varios archivos en equipos modestos no están medidos.

## Alternativas descartadas
- Deducir el sistema del CRS del archivo: el paquete no lo registra y muchos originales no lo traen.
- Marco único obligatorio por proyecto: ya descartado en ADR 0032.
- Mezclar proyectos: rompe el aislamiento (ADR 0043) y no hay sistema común entre ellos.
- Alinear o ajustar nubes en el visor: fuera de alcance.
