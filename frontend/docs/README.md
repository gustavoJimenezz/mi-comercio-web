# Documentación del frontend (SDD)

El frontend se desarrolla con **Spec-Driven Development en modo spec-anchored**: la spec acompaña al código y todo cambio empieza por ella. Las plantillas de origen están en `../../samples/`.

## Flujo

Constitución → Contexto del agente → Spec → Clarificación → Plan → Tareas → Implementación (una tarea por vez) → Validación (typecheck + build + recorrido manual RF por RF) → Cambio (primero la spec, después el código).

## Mapa de la documentación

| Grupo | Dónde | Para qué |
|---|---|---|
| Constitución | `constitution.md` | Principios innegociables del frontend |
| Contexto del agente | `../AGENTS.md` (`../CLAUDE.md` solo lo importa) | Comandos, estilo, reglas y verificación al terminar |
| Plantilla de spec | `templates/spec.md` | Base para cada `specs/NNN-<nombre>/spec.md` |
| Specs | `specs/NNN-<nombre>/` | `spec.md` (QUÉ y POR QUÉ, RF en EARS), `plan.md` (CÓMO), `tasks.md` (solo si hay trabajo pendiente) |
| Contrato REST | `../../backend/docs/architecture/API-CONTRACT.md` | Fuente de los tipos TS. Si una spec cambia endpoints, se actualiza antes que el frontend |
| Paleta | `../src/index.css` (`:root`) | Variables CSS de colores y superficies |
| Esquema y backend | `../../backend/docs/architecture/SCHEMA-DB.md`, `../../backend/docs/architecture/README_ESTRUCTURE_BACKEND.md` | Tablas y estructura del backend |
| Regla de caja abierta | `specs/002-cobro-y-apertura-de-caja/spec.md` | La caja está abierta si y solo si `cash_closes.closed_at IS NULL` |

Los documentos narrativos de origen de las specs (`doc/*.md`, `doc/SDD/`) se eliminaron; quedan en el historial de git. Para el frontend, la fuente de verdad son las specs de esta carpeta.

## Specs

| Spec | Fuentes | Estado |
|---|---|---|
| `001-buscador-productos` | `backend/docs/architecture/BUSCADOR-PRODUCTOS.md` | Convertida (spec + plan) |
| `002-cobro-y-apertura-de-caja` | `doc/COBRO-Y-APERTURA-DE-CAJA.md`, `doc/sesion-caja-estado-abierto-cerrado.md` | Convertida (spec + plan) |
| `003-ganancia-diaria-y-movimientos-de-caja` | `doc/GANANCIA-DIARIA-Y-MOVIMIENTOS-DE-CAJA.md` | Convertida · «Ganancia por día» pendiente (`tasks.md`) |
| `004-historial-de-caja` | `doc/HISTORIAL-DE-CAJA-EN-PANEL-ADMIN.md` | Convertida (spec + plan) |
| `005-historial-de-ventas-y-anulacion` | `doc/HISTORIAL-DE-VENTAS-Y-ANULACION.md` | Convertida (spec + plan) |
| `006-autenticacion-en-dos-capas` | `doc/AUTENTICACION-EN-DOS-CAPAS.md` | Convertida (spec + plan) |
| `007-categorias` | `doc/CATEGORIAS-EN-PANEL-ADMIN.md` | Convertida (spec + plan) |
| `008-importacion-de-listas-de-precios` | `doc/IMPORTACION-DE-LISTAS-DE-PRECIOS.md` | Convertida (spec + plan) |
| `009-panel-admin-por-rol` | `doc/PANEL-ADMIN-POR-ROL.md` | Convertida (spec + plan) |
| `010-abm-de-usuarios` | `doc/SDD/ABM-DE-USUARIOS.md`, `doc/USUARIOS-EN-PANEL-ADMIN.md` | Convertida (spec + plan) |
| `011-avatar-de-usuario` | `doc/AVATAR-DE-USUARIO.md` | Convertida (spec + plan) |
| `012-editar-mi-perfil` | `doc/SDD/EDITAR-MI-PERFIL.md` | Convertida (spec + plan) |
| `013-editar-stock` | — | Implementada (spec + plan) · falta el recorrido manual |

Hay secciones ya entregadas que no tienen documento de origen ni spec: Inventario con variantes, Reponer stock, Cierre de caja y Consultar precio. Se documentan con su spec si se modifican. Los atajos del panel de venta (F2 Consultar precio, F4 Cobrar y F9 Cerrar/Abrir caja) y su aviso al pie están en la spec `002`.

Las secciones del backlog que todavía no tienen documento (venta con variantes, calendario, medios de pago, configuración, stock bajo, etc.) tendrán su spec cuando se encaren. La próxima spec nueva será la `014`.

## Prompts por fase

Reemplazá lo que va entre `<...>`. Conviene abrir una sesión nueva del agente en cada fase: todo queda en archivos.

### 1. Spec (entrevista)
```text
Quiero construir en el frontend: <funcionalidad en 1-2 frases>.
Lee docs/constitution.md y usa docs/templates/spec.md como plantilla. NO escribas código.
Hazme preguntas de una en una (máximo 6) sobre usuarios, casos límite, errores y
alcance. Al terminar, genera docs/specs/NNN-<nombre>/spec.md con todas las secciones:
RF numerados (RF-1, RF-2…) en notación EARS, casos límite, fuera de alcance,
criterios de finalización y dudas abiertas. Solo el QUÉ y el POR QUÉ, nunca el CÓMO.
```

### 2. Clarificación
```text
Revisa docs/specs/NNN-<nombre>/spec.md como un QA profesional, contrastándola con
docs/constitution.md y backend/docs/architecture/API-CONTRACT.md. Lista ambigüedades,
contradicciones, casos límite ausentes, RF no verificables en un recorrido manual,
endpoints que faltan en el contrato y conflictos con la constitución. Indica el RF afectado.
Solo detecta: no resuelvas ni edites la spec.
```
Después: «Resuelve estos puntos con mis respuestas: <respuestas>. Actualiza la spec, elimina las dudas resueltas y muéstrame el diff.»

### 3. Plan
```text
Lee docs/constitution.md y docs/specs/NNN-<nombre>/spec.md. NO escribas código.
Genera docs/specs/NNN-<nombre>/plan.md con: cambios de backend por capa si la spec
los incluye (dominio, aplicación, web, contrato), archivos del frontend por feature
(components, hooks, services, types, lib), endpoints que consume y sus tipos,
estado (Zustand o local), atajos de teclado, decisiones técnicas justificadas
(con la alternativa descartada). Indica qué RF cubre cada parte; ningún RF puede
quedar sin cubrir. Si algo choca con la constitución, detente y avísame.
```

### 4. Tareas
```text
Lee docs/specs/NNN-<nombre>/plan.md y genera docs/specs/NNN-<nombre>/tasks.md:
tareas T1…Tn de menos de 30 minutos, ordenadas por dependencia, cada una con
checkbox, los RF que cubre y una línea "Hecho cuando:" verificable. Al final,
comprueba que todos los RF aparecen en al menos una tarea.
```

### 5. Implementación (una vez por tarea)
```text
Lee AGENTS.md, docs/constitution.md y docs/specs/NNN-<nombre>/ (spec, plan y tareas).
Implementa SOLO la tarea Tn. Ejecuta npm run typecheck y npm run build (y poetry run
pytest si tocaste backend) y muéstrame el resultado. Marca Tn como hecha en tasks.md y PÁRATE: no empieces la siguiente.
```

### 6. Validación
```text
Recorre docs/specs/NNN-<nombre>/spec.md RF por RF: qué archivo lo implementa y qué
pasos manuales lo comprueban en la app. Preséntalo como tabla
(RF | implementación | pasos de verificación | resultado) y revisa los criterios de
finalización. Veredicto final: ¿spec cumplida? Si falta algo, lístalo sin arreglarlo.
```

### 7. Cambio
```text
Nuevo requisito: <X>. NO toques código.
Actualiza primero docs/specs/NNN-<nombre>/spec.md (RF nuevos en EARS con numeración
correlativa; ajusta casos límite y fuera de alcance) y muéstrame el diff. Cuando lo
apruebe, actualiza plan.md y tasks.md y seguimos con el prompt de implementación.
```
