# ADR 0051 — Realce visual, separado del dato

- Estado: aceptado por el usuario el 2026-12-29 (relieve implementado)
- Fecha: 2026-12-29
- Origen: ficha «nubes con mejor lectura visual» (Opus 5.6, 2026-12-29) y decisión del usuario en el chat del mismo día.

## Contexto
La biblioteca de nubes ya trae relieve (EDL), apagado. Mejora la lectura de bordes y escalones sin calcular normales ni sumar dependencias.

## Decisión
1. El visor puede realzar cómo se **ven** los puntos. El realce nunca cambia posiciones, atributos ni medidas: elegir y medir usan los enteros del archivo, no la imagen.
2. Relieve «No / Suave / Fuerte», con «Suave» al abrir y el texto «Realce visual. No agrega detalle al levantamiento.». Valores FIXTURE de interfaz en `web-viewer/src/visor-datos/config.ts`.
3. En paralela se reemplaza `log2(-z)` por una profundidad lineal equivalente, solo en esa proyección.
4. Calidad adaptable: nivel nuevo «reposo» (relieve solo al detenerse) antes de recortar puntos o densidad.
5. Sin `EXT_color_buffer_float` el relieve queda deshabilitado, con motivo.
6. No se adopta: luz o sombras sobre nubes (faltan normales y georreferencia), tonos que cambien los colores del archivo, puntos «esfera» ni Gaussian splats.

## Consecuencias
- Los puntos se dibujan dos veces mientras el relieve está activo.
- El oscurecimiento tiene un piso: un punto nunca baja del 40 % de su brillo (`RELIEVE_PISO = 0.4`). Sin piso aparecían puntos negros en nubes ralas.
- Medido en las pruebas E2E con datos sintéticos: una rampa se oscurece 4,9 % (Suave) y 9,2 % (Fuerte) en perspectiva, 5,8 % y 10,9 % en paralela; un plano, 0 %; un borde, entre 31 % y 53 %.
- En la nube sintética de 5 millones de puntos, los huecos que se ven en piso, estanque y muro aparecen igual con «No»: son falta de densidad a esa distancia, no del relieve. Subir el tamaño del punto a 1,25 los reducía entre 13 % y 33 % (menos de la mitad) y no se adoptó.
- El parche depende de una línea de `3d-tiles-renderer`; `test/material-nube.test.ts` falla si cambia.
- Coordenadas, unidades y precisión: sin efecto.
