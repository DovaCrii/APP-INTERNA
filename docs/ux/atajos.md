# Atajos del visor v3

Generado desde `web-viewer/src/ui/shell/comandos.ts` (registro único de comandos). No editar a mano: `GEN_ATAJOS=1 npx vitest run test/atajos-doc.test.ts` lo regenera y el test falla si está desactualizado.

Los atajos de una tecla funcionan con el foco en el lienzo; Esc es global. Pestañas de la cinta: Vista, Modelo, Corte, Medir, Boceto, Comparar, Resultados.

## Generales

| Tecla | Comando | Modos | Qué hace |
|---|---|---|---|
| `Z` | Zoom extensión | nav, medir | Encuadra el modelo completo |
| `F` | Enfocar selección | nav, medir, boceto | Encuadra la selección actual |
| `1` | Planta | nav, medir, boceto | Vista en planta |
| `2` | Frontal | nav, medir, boceto | Vista frontal |
| `3` | Lateral | nav, medir, boceto | Vista lateral |
| `0` | Isométrica SO | nav, medir, boceto | Vista isométrica suroeste |
| `P` | Perspectiva/Paralela | nav, medir, boceto | Alterna entre proyección en perspectiva y paralela (ortográfica) |
| `X` | Rayos X | nav, medir, boceto | Hace translúcido el modelo para ver el interior |
| `T` | Presentación | nav, medir, boceto | Oculta paneles y herramientas; Esc sale |
| `H` | Modo lienzo | nav, medir | Oculta los paneles laterales para ampliar el lienzo |
| `?` | Ayuda | nav, medir, boceto | Muestra los atajos y los controles del visor |
| `M` | Medir | nav, medir, boceto | Mide entre dos puntos con snap (dos clics) |
| `D` | Boceto | nav, medir, boceto | Modo boceto 3D: traza rutas y notas sobre el modelo |
| `Escape` | Cancelar | nav, medir, boceto | Cancela la acción en curso, limpia la selección o sale de la presentación |

## Solo en modo boceto

| Tecla | Comando | Modos | Qué hace |
|---|---|---|---|
| `A` | Plano A | boceto | Plano de trabajo automático |
| `H` | Plano H | boceto | Plano de trabajo horizontal |
| `V` | Plano V | boceto | Plano de trabajo vertical |
| `E` | Eje E | boceto | Restringe el trazo al eje E |
| `N` | Eje N | boceto | Restringe el trazo al eje N |
| `Z` | Eje Z | boceto | Restringe el trazo al eje Z |
| `O` | Orto | boceto | Restringe el trazo a ángulos rectos |
| `Q` | Perpendicular | boceto | Restringe el trazo a la perpendicular del tramo anterior |
| `Tab` | Entrada numérica | boceto | Lleva el foco a la entrada numérica |
| `Backspace` | Deshacer punto | boceto | Quita el último punto de la ruta activa |
| `Enter` | Cerrar ruta | boceto | Termina la ruta activa |
