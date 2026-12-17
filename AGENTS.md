# AGENTS.md — repositorio

## Proyecto
POS web genérico para comercios minoristas en Argentina. Monorepo con dos entornos:
- `backend/`: API en Python 3.12+ (FastAPI, SQLAlchemy 2.0, MariaDB), arquitectura hexagonal. Contexto en `backend/AGENTS.md`.
- `frontend/`: SPA en React 18 + TypeScript + Vite + Zustand. Contexto en `frontend/AGENTS.md`.

La base MariaDB de desarrollo se levanta desde la raíz (`docker-compose.yml`, variables en `.env`).

## SDD: qué carpeta usar
Cada entorno tiene su propio SDD spec-anchored. Elegir según lo que toca el cambio:
- Solo backend → `backend/docs/` (constitución, plantilla, specs y prompts).
- Solo frontend → `frontend/docs/`.
- Backend y frontend → `docs/` de la raíz (`docs/constitution.md`, `docs/README.md`).

## Comandos
- Base de datos: `docker compose up -d` (desde la raíz).
- Backend (desde `backend/`): `poetry install`, `poetry run alembic upgrade head`, `poetry run python3 main.py`, `poetry run pytest`.
- Frontend (desde `frontend/`): `npm install`, `npm run dev`, `npm run typecheck`, `npm run build`.

## Reglas
- Antes de tocar código, leer la constitución y el `AGENTS.md` del entorno, y la spec activa.
- Sin spec aprobada no hay código. Ante un requisito nuevo, actualizar primero `spec.md` y mostrar el diff.
- Trabajar una sola tarea de `tasks.md` por vez y parar al terminarla.
- En un cambio transversal, el backend y `backend/docs/architecture/API-CONTRACT.md` van antes que el frontend que los consume.
- No agregar dependencias sin aprobación. No hacer commits ni `git push` salvo pedido explícito.
- Si dos constituciones o `AGENTS.md` se contradicen, parar y consultar.
- Lo que no se pueda deducir de la spec, del contrato o del código se marca como `[NECESITA ACLARACIÓN]` y se pregunta.

## Referencias
- `docs/constitution.md` y `docs/README.md`: SDD transversal.
- `backend/docs/architecture/`: contrato REST, esquema, estructura del backend y búsqueda de productos.
- `backend/docs/README.md` y `frontend/docs/README.md`: SDD de cada entorno.

## Al terminar cualquier tarea
- Correr la verificación del entorno tocado: `poetry run pytest` (backend) y `npm run typecheck` + `npm run build` (frontend).
- Marcar la tarea como hecha en `tasks.md` y, si cambió el estado de la spec, actualizar su fila en el `README.md` de su carpeta de docs.
- Si cambiaron endpoints o el esquema, `API-CONTRACT.md` y `SCHEMA-DB.md` tienen que quedar actualizados.
