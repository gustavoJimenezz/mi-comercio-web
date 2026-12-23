# Documentación del repositorio (SDD transversal)

Los cambios que tocan **backend y frontend a la vez** se desarrollan con **Spec-Driven Development en modo spec-anchored** desde esta carpeta. Cada entorno conserva su propio SDD para los cambios que lo afectan solo a él.

## Qué SDD usar

| El cambio toca… | Spec en | Constitución |
|---|---|---|
| Backend y frontend | `docs/specs/NNN-<nombre>/` | `docs/constitution.md` + la de cada entorno |
| Solo el backend | `backend/docs/specs/NNN-<nombre>/` | `backend/docs/constitution.md` |
| Solo el frontend | `frontend/docs/specs/NNN-<nombre>/` | `frontend/docs/constitution.md` |

Cada carpeta numera sus specs por separado.

## Flujo

Constitución → Contexto del agente → Spec → Clarificación → Plan → Tareas → Implementación (una tarea por vez; backend y contrato antes que frontend) → Validación (pytest + typecheck + build + recorrido manual) → Cambio (primero la spec, después el código).

## Mapa de la documentación

| Grupo | Dónde | Para qué |
|---|---|---|
| Constitución transversal | `constitution.md` | Principios de los cambios que tocan los dos entornos |
| Constituciones por entorno | `../backend/docs/constitution.md`, `../frontend/docs/constitution.md` | Reglas del código de cada entorno |
| Contexto del agente | `../AGENTS.md`, `../backend/AGENTS.md`, `../frontend/AGENTS.md` | Comandos, estilo y reglas de cada nivel |
| Plantilla de spec | `templates/spec.md` | Base para cada `specs/NNN-<nombre>/spec.md`, con RF `[BE]`, `[FE]` e `[INFRA]` |
| Specs | `specs/NNN-<nombre>/` | `spec.md` (QUÉ y POR QUÉ), `plan.md` (CÓMO, por entorno), `tasks.md` (solo si hay trabajo pendiente) |
| Contrato REST | `../backend/docs/architecture/API-CONTRACT.md` | Fuente de los tipos TS. Se actualiza antes que el frontend |
| Esquema y estructura | `../backend/docs/architecture/SCHEMA-DB.md`, `../backend/docs/architecture/README_ESTRUCTURE_BACKEND.md` | Tablas y capas del backend |
| Guía del servidor | `SERVIDOR.md` | Cómo está armado el VPS: carpeta, archivos de variables, alias `dc`, acceso SSH y firewalls |
| Certificado HTTPS | `CERTIFICADO-HTTPS.md` | Cómo se obtiene y se renueva el certificado de Let's Encrypt, con teoría y bibliografía |
| Deuda técnica | `DEUDA-TECNICA.md` | Decisiones postergadas a conciencia, con su riesgo y por dónde retomarlas |
| Producción `[INFRA]` | `../deploy/README.md` (runbook), `../deploy/`, `../Dockerfile`, `../.github/workflows/ci.yml` | Despliegue en el VPS, CI/CD y operación (spec 001) |

## Specs

| Spec | Estado |
|---|---|
| [`001-despliegue-vps-donweb`](specs/001-despliegue-vps-donweb/spec.md) | En implementación: 35 de 37 tareas hechas (fases A y B completas; fase C: T22 y T23 hechas, T24 y T25 eliminadas, T26 y T27 pendientes como deuda técnica) |

## Prompts por fase

Reemplazá lo que va entre `<...>`. Conviene abrir una sesión nueva del agente en cada fase: todo queda en archivos. Los prompts se ejecutan desde la raíz del repositorio.

### 1. Spec (entrevista)
```text
Quiero construir: <funcionalidad en 1-2 frases>. Toca backend y frontend.
Lee docs/constitution.md y usa docs/templates/spec.md como plantilla. NO escribas código.
Hazme preguntas de una en una (máximo 6) sobre usuarios, permisos, casos límite,
errores y alcance. Al terminar, genera docs/specs/NNN-<nombre>/spec.md con todas las
secciones: RF numerados (RF-1, RF-2…) en notación EARS y etiquetados [BE], [FE] o
[INFRA] (servidor, despliegue, CI),
impacto en contrato y esquema, casos límite, fuera de alcance, criterios de
finalización y dudas abiertas. Solo el QUÉ y el POR QUÉ, nunca el CÓMO.
```

### 2. Clarificación
```text
Revisa docs/specs/NNN-<nombre>/spec.md como un QA profesional, contrastándola con
docs/constitution.md, backend/docs/constitution.md, frontend/docs/constitution.md y
backend/docs/architecture/API-CONTRACT.md. Lista ambigüedades, contradicciones, casos
límite ausentes, RF [BE] que no se pueden verificar con un test, RF [FE] que no se
pueden verificar en un recorrido manual, RF [INFRA] que no se pueden verificar con un
comando, endpoints que faltan en el contrato y
conflictos con alguna constitución. Indica el RF afectado.
Solo detecta: no resuelvas ni edites la spec.
```
Después: «Resuelve estos puntos con mis respuestas: <respuestas>. Actualiza la spec, elimina las dudas resueltas y muéstrame el diff.»

### 3. Plan
```text
Lee docs/constitution.md, backend/docs/constitution.md, frontend/docs/constitution.md y
docs/specs/NNN-<nombre>/spec.md. NO escribas código.
Genera docs/specs/NNN-<nombre>/plan.md con una parte por entorno que toque:
- Backend por capa: dominio, aplicación, infraestructura, migración y cambios en
  API-CONTRACT.md y SCHEMA-DB.md, con los tests por RF [BE].
- Frontend por feature: components, hooks, services, types, lib; endpoints que
  consume y sus tipos; estado (Zustand o local); atajos de teclado.
- Infraestructura (si hay RF [INFRA]): archivos de deploy/, Dockerfile y CI, qué
  corre en el servidor y con qué permisos, y el comando que verifica cada RF [INFRA].
Agrega las decisiones técnicas justificadas (con la alternativa descartada). Indica qué
RF cubre cada parte; ningún RF puede quedar sin cubrir. Si algo choca con alguna
constitución, detente y avísame.
```

### 4. Tareas
```text
Lee docs/specs/NNN-<nombre>/plan.md y genera docs/specs/NNN-<nombre>/tasks.md:
tareas T1…Tn de menos de 30 minutos, etiquetadas [BE], [FE] o [INFRA] y ordenadas
por dependencia (backend y contrato antes que el frontend que los consume), cada una con
checkbox, los RF que cubre y una línea "Hecho cuando:" verificable. Al final,
comprueba que todos los RF aparecen en al menos una tarea.
```

### 5. Implementación (una vez por tarea)
```text
Lee AGENTS.md, docs/constitution.md, el AGENTS.md y la constitución del entorno de la
tarea, y docs/specs/NNN-<nombre>/ (spec, plan y tareas). Implementa SOLO la tarea Tn.
Si es [BE], ejecuta poetry run pytest desde backend/; si es [FE], npm run typecheck y
npm run build desde frontend/; si es [INFRA], los comandos de su "Hecho cuando:"
(bash -n, docker compose config, pruebas en contenedores; nunca contra producción).
Muéstrame el resultado, marca Tn como hecha en
tasks.md y PÁRATE: no empieces la siguiente.
```

### 6. Validación
```text
Recorre docs/specs/NNN-<nombre>/spec.md RF por RF y preséntalo como tabla
(RF | entorno | implementación | test o pasos manuales | resultado). Ejecuta
poetry run pytest (backend/) y npm run typecheck y npm run build (frontend/), revisa
el contrato, el esquema y los criterios de finalización. Veredicto final: ¿spec
cumplida? Si falta algo, lístalo sin arreglarlo.
```

### 7. Cambio
```text
Nuevo requisito: <X>. NO toques código.
Actualiza primero docs/specs/NNN-<nombre>/spec.md (RF nuevos en EARS, etiquetados y
con numeración correlativa; ajusta casos límite y fuera de alcance) y muéstrame el
diff. Cuando lo apruebe, actualiza plan.md y tasks.md y seguimos con el prompt de
implementación.
```
