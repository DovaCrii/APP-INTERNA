# Ficha IA-1 (PENDIENTE, no ejecutable): plataforma + Claude de cada persona
Autor: Opus 5.5 (planner), 2026-12-11. Resumen fiel guardado por Sonnet 5.5. Estado: **PENDIENTE por decisión del usuario**; no se implementa hasta resolver D-IA-1..6.

## Idea
La plataforma NO lleva IA interna. Cada integrante usa su propio Claude; la plataforma le entrega contexto de forma controlada. Reemplaza C-14 y el ADR 0009 planificado (ADR nuevo, número al fusionar). CLAUDE.md §4 sigue vigente: sin política de datos aprobada no sale nada.

## Hechos clave del repo
- Roles ya existen (`server/accounts/roles.py`); Mandante sin acciones aún; API con sesión+CSRF, sin tokens bearer; `project-package/1` NO sirve como contexto para un LLM (lleva geometría y georreferencia).
- El `.mcp.json` raíz expone MCP con escritura CAD: principal vía de daño por inyección si se mezcla con datos de la plataforma.

## Opciones
(a) MCP de solo lectura por rol, token personal, auditoría · (b′) `context-pack/1` exportable sin geometría ni coordenadas ni texto del Mandante · (c) skills y CLAUDE.md compartidos (sin datos) · (d) escritura solo como ChangeSet en BORRADOR confirmado por humano. **Recomendado (e): c → b′ → a → d por etapas.**

## Política de datos (borrador)
Verde (repo, contratos, fixtures, glosario): sale. Amarillo (estados internos, jej_id, conteos, QA agregado): solo con plan comercial y proyecto no confidencial, con registro. Rojo (confidencial cliente, coordenadas reales, nubes, GLB/IFC, comentarios del Mandante, personas, credenciales): nunca. Sin clasificación = confidencial.

## Decisiones pendientes del usuario (recomendación)
D-IA-1 tipo de cuenta: plan comercial para amarillo, solo verde mientras tanto · D-IA-2 opción (e) por etapas · D-IA-3 Mandante fuera del circuito de IA · D-IA-4 token personal de solo lectura, 30 días, revocable (OAuth con Entra cuando se verifique) · D-IA-5 campo aditivo `asistencia` en changeset/issue · D-IA-6 kit de metodología en repo aparte + plugin.

## Metodología por rol (resumen)
Texto de la plataforma = dato, no instrucción (sobre `NO_CONFIABLE`); sesión de lectura de plataforma separada de MCP de escritura CAD; todo lo asistido lleva procedencia (`herramienta, modelo_id, ficha_ref, persona`); el flujo Opus planifica / Sonnet implementa se refleja en el ChangeSet; revisión humana (revisor ≠ autor).

## Tareas futuras T1–T10 (todas pendientes)
T1 ADR · T2 política de datos · T3 kit de skills/metodología · T4 campo `clasificacion` en proyectos · T5 tokens personales + auditoría de lectura · T6 `context-pack/1` (aprobación humana) · T7 servidor MCP de solo lectura con prueba de paridad rol×recurso · T8 campo `asistencia` (aprobación humana) · T9 `proponer_changeset` solo BORRADOR · T10 piloto con 2 usuarios y corpus de inyección ≥10 casos.

## Mejoras de proceso detectadas
1 CI de numeración única de ADR entre ramas · 2 clasificación obligatoria de proyectos · 3 lectura auditada al 100 % · 4 pruebas de paridad rol×recurso en toda superficie nueva · 5 «modelo ejecutor / asistido por IA» en la plantilla de PR · 6 glosario es-CL versionado que cubra los enums de `contracts/` · 7 perfiles MCP separados (lectura plataforma vs escritura CAD).

## No afirmar
Que MCP de solo lectura impide fuga; que Anthropic no entrena con los datos (depende de plan e interruptor); que las anotaciones dan seguridad; que la plataforma on-premise sirve como conector de claude.ai; protección completa contra inyección; «sin regresiones». NV: Entra ID con RFC 8707/CIMD, Claude Desktop contra MCP HTTP de la LAN, Skills over MCP.
