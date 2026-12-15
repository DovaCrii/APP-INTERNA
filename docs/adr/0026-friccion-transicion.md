# ADR 0026 — Continuidad de la fricción en la banda de transición (motor hidráulico 1D)

- Estado: aceptado (2026-12-15, usuario; ficha O-5)
- Fecha: 2026-12-10
- Origen: hallazgo 1 de `docs/INFORME_ENCARGO5.md` (H1) y ficha H1b de Opus 5.5; autorización humana para tocar `hid-common-1`, `hydraulic-case-1` y sus fixtures.

## Contexto
En H1 la fricción de Darcy-Weisbach es f = 64/Re hasta `re_laminar_max` y Colebrook-White sobre ese valor. Con límites 2000/4000 (FIXTURE), f salta de ≈0,032 a ≈0,049 en Re = 2000 y h(Q) es discontinua. En redes malladas con tubos cerca del límite, Newton (GGA) oscila y sale NO_CONVERGIDO: medido en una red sintética de 1000 tubos con demandas por nodo de 1e-4 a 5e-4 m3/s (≈230 tubos en la banda), 100 iteraciones sin converger con tolerancia 1e-10 m3/s (3 semillas, reproducido en `test_h1b_convergencia.py`). Según la ficha, la amortiguación del paso no arregla la causa (la discontinuidad de h(Q)); el ejecutor no la probó.

## Decisión
- El método en la banda `re_laminar_max < Re < re_turbulento_min` es un dato declarado del caso: `parametros.friccion_transicion` = `{metodo, procedencia, fuente}` (`dato_metodo` en `hid-common-1`). Valores: `COLEBROOK_SIN_INTERPOLAR` (método de H1, f discontinua) y `HERMITE_CUBICA_RE`. Si falta, el resultado es NO_EVALUADO con motivo `METODO_TRANSICION_NO_DECLARADO`; en código el argumento `metodo_transicion` es obligatorio y no tiene valor por defecto.
- `HERMITE_CUBICA_RE`: cúbica de Hermite en Re entre 64/Re (en `re_laminar_max`: valor y pendiente) y Colebrook-White (en `re_turbulento_min`: valor y pendiente). Se construye solo con los límites declarados en el caso; ningún coeficiente fijo. Con `re_laminar_max >= re_turbulento_min` es CasoInvalido. Da f y df/dRe continuas, de modo que h(Q) es C1.
- Cada tubo en la banda emite una ADVERTENCIA `REGIMEN_TRANSICION` que nombra el método. La cúbica es una interpolación numérica: no modela la física de la transición.
- Diagnóstico: si el resultado es NO_CONVERGIDO, se agrega a `advertencias` el motivo `NO_CONVERGIDO_CERCA_LIMITE_REGIMEN` con el número de tubos cuyo Re (último iterado) está a menos de un ancho de banda (`re_turbulento_min - re_laminar_max`) de los límites. Es diagnóstico, no prueba de causa. `hydraulic-result-1` no cambia.

## Verificación hecha
- Con límites 2000/4000 y extremo Swamee-Jain, la cúbica coincide con el polinomio del manual de EPANET escrito a mano en la prueba (≤1e-9 relativo) cuando se usan las constantes del manual (0,86859; 0,00514215) y Y2 evaluado en Re = 4000. Con Swamee-Jain exacto la diferencia medida es ≤5e-6 relativa (solo por esas constantes redondeadas). Con Y2 evaluado en Re (lectura literal de la ficha) NO coincide (hasta ≈5,5e-3): el polinomio solo es la Hermite de sus extremos con Y2 constante; se anota como lectura probable del manual [E].
- Colebrook de `fluids` y Hardy Cross propio como oráculos; ver `server/tests/hidraulica/test_friccion.py` y `test_h1b_convergencia.py`.

## Consecuencias
- Los 3 casos fixture declaran `HERMITE_CUBICA_RE`; un caso sin el parámetro queda NO_EVALUADO (aditivo, sin romper el esquema).
- No se afirma que la red converja siempre, ni igualdad con EPANET (EPANET usa Swamee-Jain en el extremo turbulento), ni que la cúbica represente la física de la transición.
- Cuando existan datos reales, el método y los límites deben llevar fuente (`INFORMADO_PERSONA`, `REFERENCIA_PUBLICADA` o `ENSAYO`).
- Los hashes de resultado cambian respecto de H1 (cambia el caso y el método).

## Alternativas descartadas
- Regularización de la ley de pérdida a bajo flujo (p. ej. suavizar h(Q) cerca de Q = 0): según la ficha no ataca la discontinuidad en `re_laminar_max` [E].
- Relajación o amortiguación del paso de Newton: no corrige una h(Q) discontinua (según la ficha; no probada por el ejecutor).
- Churchill u otra fórmula única para todos los regímenes: descartada en la ficha; introduciría una correlación empírica adicional con coeficientes fijos en código, contraria a la regla de no tener coeficientes fijos [E].

## Fuentes
La ficha de Opus las verificó; el ejecutor no volvió a abrirlas en línea [NV por el ejecutor], salvo contraste numérico contra el polinomio del manual.
- Manual de EPANET, algoritmos de análisis: https://epanet-manual.readthedocs.io/en/latest/analysis_algorithms.html
- `hydcoeffs.c` e `hydsolver.c` de OpenWaterAnalytics/EPANET (coeficientes de pérdida y solver).
- `fluids`, `friction.py` (Colebrook, oráculo de las pruebas).
- pandapipes, `friction_factor_model.py`.
- WNTR, `constraint.py`.
- Elhay, S. y Simpson, A. R. (2011), sobre flujos cercanos a cero en la solución de redes de distribución (referencia de la ficha; cita bibliográfica completa NV).
