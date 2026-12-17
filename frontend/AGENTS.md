# AGENTS.md — frontend

## Proyecto
SPA del POS genérico para comercios minoristas (React 18 + TypeScript `strict` + Vite + Zustand). Consume la API FastAPI bajo `/api` (contrato en `../backend/docs/architecture/API-CONTRACT.md`). En desarrollo, Vite hace de proxy de `/api` a `:8000`. En producción, FastAPI sirve el build desde `dist/`. El código está organizado por features (`src/features/<feature>/`), con una capa `src/shared/` mínima y `src/app/` para el router, el layout y los providers.

El desarrollo sigue **SDD en modo spec-anchored**: la spec acompaña al código y todo cambio empieza por la spec. Las fases y los prompts están en `docs/README.md`.

## Comandos
Todos se ejecutan desde `frontend/`.
- Ejecutar: `npm run dev` (http://localhost:5173). Necesita la base (`cd .. && docker compose up -d`) y el backend corriendo: desde `backend/`, `poetry run alembic upgrade head` y `poetry run python3 main.py`.
- Typecheck: `npm run typecheck`
- Build: `npm run build` (`tsc -b && vite build` → `dist/`)
- Tests: en el frontend no se agregan tests nuevos (constitución §10). La suite existente corre con `npm test`. Si la spec incluye backend, sus tests siguen `../backend/AGENTS.md` (`cd ../backend && poetry run pytest`).
- Lint/formato: [NECESITA ACLARACIÓN] no hay ESLint ni Prettier configurados.

## Estilo y convenciones
- TypeScript `strict`. Identificadores en inglés; textos de UI, comentarios y documentación en español.
- Componentes en `PascalCase.tsx`, con su `.css` al lado. Hooks en `useX.ts` y servicios HTTP en `xService.ts`. Los helpers puros van en `lib/`.
- Cada feature expone su API pública solo en `index.ts` y declara sus tipos en `types.ts`. Los tipos que comparten varios dominios van en `src/shared/types/`.
- Estilos con las variables CSS de la paleta (`:root` de `src/index.css`): índigo `--primary`, verde `--success` para total y cobro, rojo `--danger` para acciones destructivas.
- Montos y cantidades se manejan como `string` y se calculan con enteros escalados (`src/shared/lib/decimal.ts`). Las unidades fraccionables están en `src/shared/lib/units.ts`. Para fechas locales se usa `src/shared/lib/dates.ts`.
- Errores: se muestra el `detail` del backend. Si es una lista (422), se formatean sus `msg`.

## Reglas
- Antes de tocar código, leer `docs/constitution.md` y la spec activa (`docs/specs/NNN-<nombre>/`).
- Sin spec aprobada no hay código. Ante un requisito nuevo, actualizar primero `spec.md` y mostrar el diff.
- Trabajar una sola tarea de `tasks.md` por vez y parar al terminarla.
- El backend se toca solo desde una spec de la raíz (`../docs/specs/`, constitución §4), siguiendo `../backend/AGENTS.md`. Si hace falta un endpoint que la spec activa no contempla, parar y avisar.
- No agregar dependencias sin aprobación.
- No hacer commits ni `git push` salvo pedido explícito.
- Lo que no se pueda deducir de la spec, del contrato o del código se marca como `[NECESITA ACLARACIÓN]` y se pregunta.

## Referencias
- `docs/constitution.md`: principios innegociables.
- `docs/README.md`: mapa de la documentación, flujo SDD, prompts por fase y lista de specs.
- `../backend/docs/architecture/API-CONTRACT.md`: contrato REST, del que salen los tipos TS.
- `../backend/docs/architecture/SCHEMA-DB.md`: esquema de datos.
- `../backend/docs/architecture/README_ESTRUCTURE_BACKEND.md`: estructura del backend.

## Al terminar cualquier tarea
- `npm run typecheck` y `npm run build` en verde (y `poetry run pytest` desde `backend/` si la tarea tocó backend).
- Marcar la tarea como hecha en `tasks.md`.
- Si cambió el estado de una spec, actualizar su fila en `docs/README.md` (sección «Specs»).
- Si la tarea cambió endpoints, `../backend/docs/architecture/API-CONTRACT.md` tiene que quedar actualizado.
