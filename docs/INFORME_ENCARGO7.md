# Informe del encargo 7 — Visor v3 (look & feel de ingeniería)

Estado: EN CURSO (rama local `encargo-10-visor-v3`, worktree `D:\I+D\APP-INTERNA-v3`, sin push ni PR). Modelo ejecutor: `claude-sonnet-5-5`.
Ficha: `docs/ux/FICHA_VISOR_V3.md`. Este informe se completa al cierre; aquí queda la tabla pedida antes de T6.

## Tabla «T-v3 → T-t que la modifica» (entregada antes de T6)
Cada tarea de layout hereda los criterios de las tareas tipográficas posteriores; el orden de ejecución es T1–T6, T-t0–T-t5, T7–T13, T-t6, T-t7, T-t8, T14, T-t9, T15, T-t10.

| Tarea v3 | T-t que la modifica o la restringe | Qué cambia |
|---|---|---|
| T6 shell y divisores | T-t1, T-t3, T-t6 | alturas y anchos en rem; divisor activo con `forced-colors`; sin solapes ni recortes a 200 % y a 1024×768 |
| T7 cinta y tooltips | T-t0, T-t1, T-t2, T-t3, T-t5, T-t8 | rasgos OpenType medidos; escala de fuentes; matriz de contraste; activo con `border-bottom` y forced-colors; tooltip con texto truncado; etiquetas del glosario |
| T8 docks con pestañas | T-t1, T-t3, T-t6 | tamaños en rem; pestaña activa con borde de 3 px; legibilidad |
| T9 rejilla de propiedades | T-t1, T-t3, T-t4, T-t5, T-t6 | valor numérico `tabular-nums slashed-zero` con formato es-CL; «sin dato» literal; IDs en mono con truncado al medio y botón Copiar |
| T10 tabla de datos | T-t3, T-t4, T-t5, T-t6, T-t8 | cifras con las mismas decimales por columna y «−» U+2212; IDs truncados; estado vacío; etiquetas del glosario |
| T11 barra de estado y comandos | T-t3, T-t4, T-t5, T-t6 | E/N/EL en es-CL con copia sin miles; estados con ícono+palabra; a 1024 nunca se oculta E, N, EL, EPSG, datum ni la insignia |
| T12 atajos con foco en el lienzo | T-t8 | el glosario fija las etiquetas que muestran los atajos |
| T13 densidad | T-t1, T-t6 | la densidad cambia alturas, no tamaños de letra; raíz 150 % |
| T14 pruebas transversales (axe) | T-t3, T-t6, T-t7 | `forced-colors`, 200 %, coloreo con patrón y etiqueta |
| T15 capturas y documentos | T-t9, T-t10 | matriz de capturas tipográficas; ADR 0027 y addendum |
