---
paths:
  - "web-viewer/src/**"
  - "web-viewer/index.html"
  - "scripts/gen_visor_fx.py"
---
# Visor (ADR 0023)
- Reconstrucción por contrato: `docs/visor/CONTRATO_FUNCIONAL.md` es la especificación viva; estado máximo `VERIFICADA_AUTO`; las filas AMBIGUA se resuelven con usuarios, no con código.
- GLTFLoader sanea los nombres de nodo: la identidad sale de `extras.jej_id`.
- three-mesh-bvh reordena índices: usar `computeBoundsTree({ indirect: true })`.
- Sin CDN, `eval` ni `new Function` en el build (`e2e/sin-cdn.spec.ts`). UI en TS sin framework hasta que un spike decida otra cosa.
- Versiones fijadas: three 0.187.0, three-mesh-bvh 0.10.0 (`docs/VERSIONES.md`).
