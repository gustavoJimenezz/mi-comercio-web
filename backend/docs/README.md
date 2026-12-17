# Documentación del backend (SDD)

El backend se desarrolla con **Spec-Driven Development en modo spec-anchored**: la spec acompaña al código y todo cambio empieza por ella. El código anterior a la adopción de SDD no tiene spec: su comportamiento lo definen el código, los tests y `architecture/`.

## Qué SDD usar

| El cambio toca… | Spec en | Constitución |
|---|---|---|
| Solo el backend | `backend/docs/specs/NNN-<nombre>/` | `backend/docs/constitution.md` |
| Backend y frontend | `docs/specs/NNN-<nombre>/` (raíz) | `docs/constitution.md` + la de cada entorno |
| Solo el frontend | `frontend/docs/specs/NNN-<nombre>/` | `frontend/docs/constitution.md` |

## Flujo

Constitución → Contexto del agente → Spec → Clarificación → Plan → Tareas → Implementación (una tarea por vez) → Validación (`pytest` + tabla RF → test) → Cambio (primero la spec, después el código).

## Mapa de la documentación

| Grupo | Dónde | Para qué |
|---|---|---|
| Constitución | `constitution.md` | Principios innegociables del backend |
| Contexto del agente | `../AGENTS.md` (`../CLAUDE.md` solo lo importa) | Comandos, estilo, reglas de negocio y verificación al terminar |
| Plantilla de spec | `templates/spec.md` | Base para cada `specs/NNN-<nombre>/spec.md` |
| Specs | `specs/NNN-<nombre>/` | `spec.md` (QUÉ y POR QUÉ, RF en EARS), `plan.md` (CÓMO, por capa), `tasks.md` (solo si hay trabajo pendiente) |
| Estructura | `architecture/README_ESTRUCTURE_BACKEND.md` | Capas, anatomía de un caso de uso y dónde va cada cosa |
| Contrato REST | `architecture/API-CONTRACT.md` | Endpoints, formatos, errores y autenticación. Se actualiza antes de que el frontend consuma un cambio |
| Esquema | `architecture/SCHEMA-DB.md` | Tablas y relaciones. Todo cambio de esquema lo actualiza junto con su migración |
| Búsqueda | `architecture/BUSCADOR-PRODUCTOS.md` | Búsqueda de productos |
| Migraciones | `../alembic/README` | Conexión, comandos y convenciones de Alembic |

## Specs

| Spec | Estado |
|---|---|
| — | Todavía no hay specs. La próxima será la `001`. |

## Prompts por fase

Reemplazá lo que va entre `<...>`. Conviene abrir una sesión nueva del agente en cada fase: todo queda en archivos. Los prompts se ejecutan desde `backend/`.

### 1. Spec (entrevista)
```text
Quiero cambiar en el backend: <cambio en 1-2 frases>.
Lee docs/constitution.md y usa docs/templates/spec.md como plantilla. NO escribas código.
Hazme preguntas de una en una (máximo 6) sobre actores, permisos, casos límite,
errores y alcance. Al terminar, genera docs/specs/NNN-<nombre>/spec.md con todas las
secciones: RF numerados (RF-1, RF-2…) en notación EARS, impacto en contrato y esquema,
casos límite, fuera de alcance, criterios de finalización y dudas abiertas.
Solo el QUÉ y el POR QUÉ, nunca el CÓMO.
```

### 2. Clarificación
```text
Revisa docs/specs/NNN-<nombre>/spec.md como un QA profesional, contrastándola con
docs/constitution.md, docs/architecture/API-CONTRACT.md y docs/architecture/SCHEMA-DB.md.
Lista ambigüedades, contradicciones, casos límite ausentes, RF que no se pueden
verificar con un test, códigos de error sin definir y conflictos con la constitución
o con el comportamiento actual del código. Indica el RF afectado.
Solo detecta: no resuelvas ni edites la spec.
```
Después: «Resuelve estos puntos con mis respuestas: <respuestas>. Actualiza la spec, elimina las dudas resueltas y muéstrame el diff.»

### 3. Plan
```text
Lee docs/constitution.md, docs/architecture/README_ESTRUCTURE_BACKEND.md y
docs/specs/NNN-<nombre>/spec.md. NO escribas código.
Genera docs/specs/NNN-<nombre>/plan.md con los cambios por capa: dominio (models,
services, ports), aplicación (use_cases, errores), infraestructura (tables, mappings,
repositorios, schemas, routers, dependencies), migración Alembic y cambios en
API-CONTRACT.md y SCHEMA-DB.md. Incluye los tests por RF (unitarios con repositorios
en memoria o de integración) y las decisiones técnicas justificadas (con la
alternativa descartada). Indica qué RF cubre cada parte; ningún RF puede quedar sin
cubrir. Si algo choca con la constitución, detente y avísame.
```

### 4. Tareas
```text
Lee docs/specs/NNN-<nombre>/plan.md y genera docs/specs/NNN-<nombre>/tasks.md:
tareas T1…Tn de menos de 30 minutos, ordenadas por dependencia (dominio → aplicación
→ infraestructura → contrato), cada una con checkbox, los RF que cubre y una línea
"Hecho cuando:" verificable con un test o un comando. Al final, comprueba que todos
los RF aparecen en al menos una tarea.
```

### 5. Implementación (una vez por tarea)
```text
Lee AGENTS.md, docs/constitution.md y docs/specs/NNN-<nombre>/ (spec, plan y tareas).
Implementa SOLO la tarea Tn con sus tests. Ejecuta poetry run pytest (y
poetry run pytest --cov si tocaste domain/) y muéstrame el resultado. Marca Tn como
hecha en tasks.md y PÁRATE: no empieces la siguiente.
```

### 6. Validación
```text
Recorre docs/specs/NNN-<nombre>/spec.md RF por RF: qué archivo lo implementa y qué
test lo comprueba. Preséntalo como tabla (RF | implementación | test | resultado),
ejecuta poetry run pytest --cov y revisa los criterios de finalización, el contrato
y el esquema. Veredicto final: ¿spec cumplida? Si falta algo, lístalo sin arreglarlo.
```

### 7. Cambio
```text
Nuevo requisito: <X>. NO toques código.
Actualiza primero docs/specs/NNN-<nombre>/spec.md (RF nuevos en EARS con numeración
correlativa; ajusta casos límite y fuera de alcance) y muéstrame el diff. Cuando lo
apruebe, actualiza plan.md y tasks.md y seguimos con el prompt de implementación.
```
