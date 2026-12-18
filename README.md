# Mi Comercio — Punto de Venta

POS web genérico para comercios minoristas en Argentina (kiosco, almacén, verdulería, ferretería, indumentaria, etc.). Un servidor central atiende a varias cajas, y cada caja es un navegador.

**Incluye:** productos con variantes y unidades fraccionables (KG, LT, MT), pagos mixtos, stock auditado, historial de precios, arqueo y rentabilidad por caja, importación de listas de precios (CSV/XLSX/XLS) y autenticación en dos capas (equipo autorizado con Google + usuario con PIN).

**Stack:** Python 3.12, FastAPI, SQLAlchemy 2.0, MariaDB y Alembic en el backend. React 18, TypeScript, Vite y Zustand en el frontend.

## Estructura

```
backend/             # API en Python (proyecto Poetry), arquitectura hexagonal
  main.py            #   punto de entrada
  domain/ application/ infrastructure/
  alembic/           #   migraciones de la base
  tests/             #   tests (pytest)
  docs/              #   SDD del backend y docs/architecture/ (contrato de la API, esquema, estructura)
frontend/            # SPA en React + TypeScript (SDD en frontend/docs/)
docs/                # SDD de los cambios que tocan backend y frontend
docker-compose.yml   # MariaDB para desarrollo (variables en .env de la raíz)
```

## Puesta en marcha

Requisitos: Python 3.12 con Poetry, Node.js 20 o superior y Docker.

```bash
# Base de datos (desde la raíz del repo)
cp .env.example .env              # completar DB_ROOT_PASSWORD, DB_NAME=comercio-db, DB_USER, DB_PASSWORD y DB_PORT
docker compose up -d              # MariaDB (crea la base y el usuario de la app)

# Backend
cd backend
cp .env.example .env              # completar las variables; DATABASE_URL usa DB_USER, DB_PASSWORD, DB_PORT y comercio-db
poetry install
poetry run alembic upgrade head   # esquema y datos iniciales
poetry run python3 main.py        # API en http://localhost:8000/api (docs en /api/docs)

# Frontend (en otra terminal)
cd frontend && npm install && npm run dev   # http://localhost:5173 (proxy /api -> :8000)
```

- La base se llama `comercio-db`. El usuario de la app se crea solo al inicializar un volumen vacío; root queda para administrar y nunca va en `DATABASE_URL`.
- El backend no migra al arrancar: si el esquema no está en la última revisión, se detiene y pide correr `alembic upgrade head`. Detalle de las migraciones en [`backend/alembic/README`](backend/alembic/README).
- En producción, `npm run build` genera `frontend/dist/` y FastAPI lo sirve desde el mismo origen que la API.
- Producción (VPS con Docker, nginx, HTTPS y despliegue automático desde GitHub): el POS queda en `https://<dominio>/mi-comercio/` (la ruta base se configura en el servidor). Ver el runbook [`deploy/README.md`](deploy/README.md).
- La migración inicial crea el usuario `Administrador` (PIN `1234`, **cambiarlo antes de usar en producción**), la categoría `General`, los medios de pago Efectivo, Débito y Transferencia, y el modo de negocio `SIMPLE`.

## Comandos

| Comando | Acción |
|---------|--------|
| `cd backend && poetry run pytest` | Tests del backend |
| `cd frontend && npm run typecheck` | Verificación de tipos |
| `cd frontend && npm run build` | Typecheck y bundle en `frontend/dist/` |
| `cd frontend && npm test` | Tests del frontend (Vitest) |

Los logs se escriben en `~/.local/share/<comercio>/pos.log`, con rotación diaria y 7 días de historial. `<comercio>` es `POS_COMPANY_NAME` en minúsculas, sin acentos y con guiones (por defecto, `pos`). Para ver más detalle, usar `POS_LOG_LEVEL=DEBUG`.

## Atajos del panel de venta

`F2` Consultar precio · `F4` Cobrar · `F9` Cerrar/abrir caja · `Esc` Cerrar modales

## Documentación

- [`backend/docs/architecture/API-CONTRACT.md`](backend/docs/architecture/API-CONTRACT.md): endpoints, formatos, errores y autenticación.
- [`backend/docs/architecture/SCHEMA-DB.md`](backend/docs/architecture/SCHEMA-DB.md): tablas.
- [`backend/docs/architecture/README_ESTRUCTURE_BACKEND.md`](backend/docs/architecture/README_ESTRUCTURE_BACKEND.md): estructura del backend.
- [`docs/README.md`](docs/README.md): SDD de los cambios que tocan backend y frontend.
- [`backend/docs/README.md`](backend/docs/README.md): SDD del backend.
- [`frontend/docs/README.md`](frontend/docs/README.md): SDD del frontend, specs y su estado.
