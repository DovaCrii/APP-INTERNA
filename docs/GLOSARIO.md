# Glosario (georreferencia por levantamiento, ADR 0032)

| Término | Significado en esta plataforma |
|---|---|
| Marco (survey-frame) | Sistema de coordenadas de UN levantamiento, con caso A/B/C, unidades, CRS declarado y declaración de una persona. No hay un marco único del proyecto. |
| Caso A / B / C | A: el levantamiento declara un EPSG. B: sin georreferenciación. C: coordenadas locales de referencia con nombre. |
| Estado de georreferencia | Derivado por función pura (`jej_kernel.georref_estado`); nunca se edita a mano. Un documento con estado distinto del derivado se rechaza (R2). |
| PENDIENTE_DECLARAR | Nadie ha declarado el sistema (R1). Solo coordenadas locales y medidas relativas. |
| SIN_GEOREFERENCIA | Caso B declarado: solo medidas relativas, cota relativa. |
| LOCAL_DECLARADO | Caso C declarado: «Local X · Y · Z» con el nombre del sistema; sin vínculo a un EPSG. |
| VINCULADO | Caso B o C con un vínculo confirmado, dentro de tolerancia, hacia un marco con EPSG. Coordenadas absolutas con aviso. |
| EPSG_DECLARADO | Caso A declarado, por verificar. Coordenadas absolutas con el aviso «Georreferencia NO validada». |
| EPSG_VALIDADO | CRS horizontal y vertical con fuente, puntos de comprobación independientes dentro de tolerancia, validador distinto del declarante y fecha. Único estado que muestra coordenadas al mandante y exporta a SIG. |
| Vínculo (frame-link) | Similitud 2D (Helmert de 4 parámetros) más Δh constante, ajustada por mínimos cuadrados con puntos de AJUSTE y comprobada con puntos independientes. No es una transformación geodésica rigurosa. |
| Punto de AJUSTE / COMPROBACION | Los de ajuste fijan el vínculo; los de comprobación no entran en el ajuste y miden el resultado. |
| Composición | El vínculo se combina con el `Marco` del levantamiento en un `Marco` nuevo (k'=kH·kL, θ'=θH+θL, origen'=H(origen L), H0'=H0L+Δh) sin cambiar geo-core. |
| «Georreferencia NO validada» | Frase obligatoria en `que_no_demuestra` de todo marco o paquete cuyo estado no sea EPSG_VALIDADO. |
| Tolerancias y mínimo de puntos | Datos del usuario con fuente (D7). Las pruebas usan FIXTURE; el sistema no trae valores por defecto. |
