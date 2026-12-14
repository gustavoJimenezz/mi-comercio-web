# Trade Manager — Punto de Venta

Sistema POS (punto de venta) genérico para comercios minoristas en Argentina: kiosco, almacén, verdulería, fiambrería, ferretería, indumentaria, etc.

Es una aplicación web: un servidor central (FastAPI + MariaDB) atiende a varias cajas, y cada caja es un navegador. Incluye:

- Catálogo de productos con **variantes** (talle, color, presentación) y unidades fraccionables (KG, LT, MT…) para la venta por peso o medida.
- **Pagos mixtos** con medios de pago configurables.
- Stock auditado con movimientos (venta, anulación, reposición, ajuste).
- Historial de precios ante la inflación.
- Arqueo de caja con efectivo esperado y rentabilidad por caja.
- Importación masiva de listas de precios desde CSV, XLSX o XLS.
- Interfaz pensada para teclado (F1–F12).

`store_settings.business_mode` (`SIMPLE`, `VARIANTS` o `WEIGHTED`) solo adapta la presentación al rubro. La lógica es la misma para todos.

---

## Estructura del repositorio

```
backend_trade_manager/    # Backend Python (arquitectura hexagonal)
│   ├── domain/           #   Modelos, servicios y puertos (sin dependencias externas)
│   ├── application/      #   Casos de uso
│   └── infrastructure/   #   Persistencia MariaDB, importadores y API web (FastAPI)
frontend_trade_manager/   # Frontend nuevo: React 18 + TypeScript + Vite (en construcción)
frontend-backup/          # Frontend anterior: solo referencia visual y funcional
alembic/                  # Migraciones de la base de datos (esquema base 0001_generic)
doc/                      # Documentación técnica
web_main.py               # Punto de entrada del backend (uvicorn)
docker-compose.yml        # MariaDB para desarrollo
```

## Documentación

| Documento | Contenido |
|-----------|-----------|
| [`doc/aspectos-tecnicos.md`](doc/aspectos-tecnicos.md) | Arquitectura, esquema de base de datos (ER) y reglas de negocio |
| [`doc/architecture/API-CONTRACT.md`](doc/architecture/API-CONTRACT.md) | Contrato de la API REST: endpoints, formatos y errores |
| [`doc/architecture/SCHEMA-DB.md`](doc/architecture/SCHEMA-DB.md) | Descripción de las tablas |
| [`doc/architecture/README_ESTRUCTURE_BACKEND.md`](doc/architecture/README_ESTRUCTURE_BACKEND.md) | Estructura del backend |
| [`doc/plan-frontend-nuevo.md`](doc/plan-frontend-nuevo.md) | Plan del frontend nuevo: paleta, aspecto y secciones |

La documentación interactiva de la API (OpenAPI) queda en `http://localhost:8000/api/docs` con el backend levantado.

---

## Stack

| Capa | Herramienta |
|------|-------------|
| Backend | Python 3.12+, FastAPI, uvicorn, Pydantic v2 |
| Persistencia | SQLAlchemy 2.0 (mapeo imperativo), MariaDB, Alembic |
| Importación | `csv` + `openpyxl` |
| Frontend | React 18, TypeScript (strict), Vite, Zustand, Vitest |

---

## Modo desarrollo

### 1. Requisitos

```bash
# Python y Poetry
sudo apt install python3.12 python3-pip pipx
pipx install poetry
poetry install

# Node.js 20+ (para el frontend) y Docker (para MariaDB)
```

### 2. Variables de entorno (`.env`)

```bash
DB_ROOT_PASSWORD=root
DB_NAME=kiosco_pos
DB_PORT=3306
DATABASE_URL="mysql+pymysql://root:root@localhost:3306/kiosco_pos"
SECRET_KEY="cambiar-en-produccion"
```

| Variable | Obligatoria | Default | Uso |
|----------|-------------|---------|-----|
| `DATABASE_URL` | sí | — | Conexión a MariaDB (`mysql+pymysql://`). Sin ella la app no arranca |
| `SECRET_KEY` | en producción | `dev-secret-change-in-production` | Firma de la cookie de sesión |
| `POS_HOST` / `POS_PORT` | no | `127.0.0.1` / `8000` | Dirección del servidor |
| `POS_WORKERS` | no | `1` | Workers de uvicorn |
| `POS_RELOAD` | no | `false` | Recarga automática en desarrollo (fuerza 1 worker) |
| `POS_LOG_LEVEL` | no | `INFO` | Nivel de log |

### 3. Base de datos

```bash
docker compose up -d                 # levanta MariaDB (contenedor mariadb-pos)
poetry run alembic upgrade head      # aplica el esquema (repetir si hay migraciones nuevas)
```

> El backend **no** aplica migraciones al arrancar. Solo verifica que el esquema esté en la última revisión; si no lo está, se detiene y pide ejecutar `poetry run alembic upgrade head`. Así se evita que varios workers migren en paralelo.

### 4. Backend

```bash
poetry run python3 web_main.py
```

- API: `http://localhost:8000/api`
- Docs: `http://localhost:8000/api/docs`

### 5. Frontend

```bash
cd frontend_trade_manager
npm install
npm run dev          # http://localhost:5173 (proxy /api -> :8000)
```

| Comando | Acción |
|---------|--------|
| `npm run dev` | Servidor de desarrollo con hot-reload |
| `npm run build` | Typecheck + bundle en `frontend_trade_manager/dist/` |
| `npm run typecheck` | Solo verificación de tipos |
| `npm test` | Tests con Vitest |

En producción, FastAPI sirve el bundle de `frontend_trade_manager/dist/` desde el mismo origen que la API.

---

## Credenciales por defecto

`alembic upgrade head` carga estos datos iniciales:

| Dato | Valor |
|------|-------|
| Usuario | `Administrador` (rol admin), PIN `1234` |
| Categoría | `General` |
| Medios de pago | `CASH` (Efectivo), `DEBIT` (Débito), `TRANSFER` (Transferencia) |
| Modo de negocio | `SIMPLE` |

> **Importante:** cambiar el PIN del administrador antes de usar el sistema en producción.

---

## Logs

El backend escribe un log con rotación diaria (7 días de historial):

```bash
tail -f ~/.local/share/kiosco-pos/pos.log
POS_LOG_LEVEL=DEBUG poetry run python3 web_main.py   # más detalle
```

---

## Tests

La suite anterior se eliminó y se va a reescribir con tests de endpoints.

```bash
poetry run pytest                       # backend
cd frontend_trade_manager && npm test   # frontend
```

---

## Atajos de teclado (frontend nuevo)

| Tecla | Acción |
|-------|--------|
| `F1` | Venta |
| `F2` | Historial de ventas |
| `F4` / `F12` | Cobrar |
| `F5` | Inventario |
| `F6` | Editar stock |
| `F7` | Reponer stock |
| `F9` | Importar lista de precios |
| `F10` | Caja |
| `Enter` / `Esc` | Confirmar / cancelar en los modales |

---

## Estado del proyecto

| Etapa | Estado |
|-------|--------|
| Backend genérico multi-rubro (dominio, MariaDB, API) | Hecho |
| Contrato de API | Hecho |
| Frontend nuevo (React + TS) | En curso: proyecto base creado |
| Tests de endpoints | Pendiente |
