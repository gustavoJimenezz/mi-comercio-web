# Mi Comercio — Punto de Venta

POS web genérico para comercios minoristas en Argentina (kiosco, almacén, verdulería, ferretería, indumentaria, etc.). Un servidor central atiende a varias cajas, y cada caja es un navegador.

**Incluye:** productos con variantes y unidades fraccionables (KG, LT, MT), pagos mixtos, stock auditado, historial de precios, arqueo y rentabilidad por caja, importación de listas de precios (CSV/XLSX/XLS) y autenticación en dos capas (equipo autorizado con Google + usuario con PIN).

**Stack:** Python 3.12, FastAPI, SQLAlchemy 2.0, MariaDB y Alembic en el backend. React 18, TypeScript, Vite y Zustand en el frontend.

## Estructura

```
backend/             # API en Python, arquitectura hexagonal (domain / application / infrastructure)
frontend/            # SPA en React + TypeScript
alembic/             # Migraciones de la base
docs/architecture/   # Contrato de la API, esquema de la base y estructura del backend
tests/               # Tests del backend (pytest)
backend/main.py      # Punto de entrada del backend (dentro de backend/)
docker-compose.yml   # MariaDB para desarrollo
```

## Puesta en marcha

Requisitos: Python 3.12 con Poetry, Node.js 20 o superior y Docker.

```bash
cp .env.example .env              # completar las variables (ver comentarios en el archivo)
poetry install
docker compose up -d              # MariaDB
poetry run alembic upgrade head   # esquema y datos iniciales
(cd backend && poetry run python3 main.py)   # API en http://localhost:8000/api (docs en /api/docs)

cd frontend && npm install && npm run dev   # http://localhost:5173 (proxy /api -> :8000)
```

- El backend no migra al arrancar: si el esquema no está en la última revisión, se detiene y pide correr `alembic upgrade head`.
- En producción, `npm run build` genera `frontend/dist/` y FastAPI lo sirve desde el mismo origen que la API.
- La migración inicial crea el usuario `Administrador` (PIN `1234`, **cambiarlo antes de usar en producción**), la categoría `General`, los medios de pago Efectivo, Débito y Transferencia, y el modo de negocio `SIMPLE`.

## Comandos

| Comando | Acción |
|---------|--------|
| `poetry run pytest` | Tests del backend |
| `cd frontend && npm run typecheck` | Verificación de tipos |
| `cd frontend && npm run build` | Typecheck y bundle en `frontend/dist/` |
| `cd frontend && npm test` | Tests del frontend (Vitest) |

Los logs se escriben en `~/.local/share/kiosco-pos/pos.log`, con rotación diaria y 7 días de historial. Para ver más detalle, usar `POS_LOG_LEVEL=DEBUG`.

## Atajos del panel de venta

`F2` Consultar precio · `F4` Cobrar · `F9` Cerrar/abrir caja · `Esc` Cerrar modales

## Documentación

- [`docs/architecture/API-CONTRACT.md`](docs/architecture/API-CONTRACT.md): endpoints, formatos, errores y autenticación.
- [`docs/architecture/SCHEMA-DB.md`](docs/architecture/SCHEMA-DB.md): tablas.
- [`docs/architecture/README_ESTRUCTURE_BACKEND.md`](docs/architecture/README_ESTRUCTURE_BACKEND.md): estructura del backend.
- [`frontend/docs/README.md`](frontend/docs/README.md): flujo SDD del frontend, specs y su estado.
