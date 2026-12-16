# AGENTS.md — backend

## Proyecto
API del POS genérico para comercios minoristas en Argentina (Python 3.12+ + FastAPI + Pydantic v2 + SQLAlchemy 2.0 + MariaDB). Expone la API bajo `/api` (contrato en `../docs/architecture/API-CONTRACT.md`) y en producción sirve el build del frontend desde `../frontend/dist/`. Arquitectura hexagonal: `domain/` (modelos, servicios y puertos, sin dependencias externas), `application/use_cases/` (casos de uso que dependen solo de puertos) e `infrastructure/` (persistencia MariaDB, importadores, almacenamiento y web). El composition root es `infrastructure/web/app.py`. Detalle en `../docs/architecture/README_ESTRUCTURE_BACKEND.md`.

El desarrollo sigue **SDD en modo spec-anchored**, igual que el frontend: el backend no tiene specs propias; todo cambio entra por una spec de `../frontend/docs/specs/NNN-<nombre>/` que incluye sus RF, el plan por capa y las tareas (constitución del frontend §4). El flujo y los prompts están en `../frontend/docs/README.md`.
[NECESITA ACLARACIÓN] cómo se especifica un cambio que es solo de backend y no tiene UI asociada.

## Comandos
Salvo que se indique otra cosa, se ejecutan desde la raíz del repo (ahí están `pyproject.toml`, `alembic/` y `tests/`). Siempre `python3`, nunca `python`; scripts y módulos con `poetry run`.
- Instalar: `poetry install`
- Base de datos: `docker compose up -d mariadb`. Las variables van en `.env` (ver `.env.example`); la app no arranca si falta alguna obligatoria.
- Migraciones: `poetry run alembic upgrade head` antes de levantar el servidor. La app solo verifica que el esquema esté al día y no arranca si no lo está.
- Ejecutar: desde `backend/`, `poetry run python3 main.py` (desde la raíz: `poetry run python3 -m backend.main`; http://localhost:8000, docs en `/api/docs`). Con `POS_RELOAD=true` recarga al guardar.
- Tests: `poetry run pytest` (nunca `python -m pytest`). Cobertura: `poetry run pytest --cov` (exige 100 % en `backend/domain/`). Los tests de integración llevan la marca `integration` y necesitan `POS_TEST_DB_URL`.
- Lint/formato: [NECESITA ACLARACIÓN] no hay Ruff, Black ni mypy configurados.

## Estilo y convenciones
- Tipado estático con `typing` en todo el código. Identificadores en inglés; docstrings, comentarios, mensajes de error (`detail`) y documentación en español.
- Cada función nueva lleva docstring (formato Google).
- Dominio: clases Python puras, sin SQLAlchemy ni Pydantic. Los Value Objects (`Price`) son inmutables. Los puertos son `Protocol` en `domain/ports/`.
- Aplicación: un caso de uso por archivo en `application/use_cases/`. Recibe los puertos por constructor y lanza los errores de `errors.py`: `NotFoundError` → 404, `ConflictError` → 409, `ValueError` → 400/422. Los routers los traducen a HTTP.
- Infraestructura: tablas en `persistence/tables.py` y mapeo ORM **imperativo** en `persistence/mappings.py` (nunca declarativo). Los repositorios `mariadb_<x>_repository.py` implementan los puertos. Schemas Pydantic en `web/schemas.py`, routers en `web/routers/` e inyección en `web/dependencies.py`.
- Dinero: `decimal.Decimal` con `ROUND_HALF_UP`, nunca `float`. Las cantidades son `Decimal` de 3 decimales (`NUMERIC(12,3)`); las unidades fraccionables están en `domain/models/unit.py`. Montos y cantidades viajan como `string` en el JSON.
- Migraciones Alembic solo para MariaDB (sin ramas por dialecto), con id y archivo `NNNN_<descripcion>` encadenados por `down_revision`.

## Reglas de negocio
- **Precio y costo histórico inmutables:** `sale_items.price_at_sale` y `cost_at_sale` se fijan en el servidor al vender y nunca se recalculan. La rentabilidad usa `cost_at_sale`.
- **Venta atómica:** cabecera, ítems, pagos, descuento de stock y `stock_movements` en una sola transacción.
- **Stock solo vía movimientos:** todo cambio de `product_variants.stock` registra un `stock_movement` (SALE, SALE_CANCEL, RESTOCK, ADJUSTMENT).
- **Pagos mixtos:** `sum(sale_payments.amount) == sales.total_amount`. El vuelto no se persiste. Solo el medio `CASH` suma al efectivo esperado del arqueo.
- **Baja lógica:** productos, variantes, categorías y medios de pago se desactivan (`is_active = 0`). Las FK de historial son `ON DELETE RESTRICT`.
- **Servidor central:** MariaDB es la única base. `DATABASE_URL` es obligatoria y debe ser `mysql+pymysql://`.
- **Seguridad:** autenticación en dos capas (equipo autorizado con Google OIDC + sesión de usuario con PIN). Los permisos por rol se validan siempre en el servidor y la sesión vive en cookies `httpOnly`.

## Reglas
- Antes de tocar código, leer `../docs/architecture/README_ESTRUCTURE_BACKEND.md` y la spec activa.
- Sin spec aprobada no hay código. Ante un requisito nuevo, actualizar primero `spec.md` y mostrar el diff.
- Trabajar una sola tarea de `tasks.md` por vez y parar al terminarla.
- El dominio no importa nada de `application/` ni de `infrastructure/`. La aplicación depende solo de puertos.
- Un endpoint nuevo o modificado se documenta en `API-CONTRACT.md` antes de que el frontend lo consuma. Un cambio de esquema lleva su migración y actualiza `SCHEMA-DB.md`.
- No agregar dependencias sin aprobación.
- No hacer commits ni `git push` salvo pedido explícito. No invocar `/committing` por iniciativa propia.
- Si una instrucción contradice `../docs/architecture/`, consultar antes de proceder.
- Lo que no se pueda deducir de la spec, del contrato o del código se marca como `[NECESITA ACLARACIÓN]` y se pregunta.

## Referencias
- `../docs/architecture/README_ESTRUCTURE_BACKEND.md`: capas, anatomía de un caso de uso y dónde va cada cosa.
- `../docs/architecture/API-CONTRACT.md`: contrato REST.
- `../docs/architecture/SCHEMA-DB.md`: esquema de datos.
- `../docs/architecture/BUSCADOR-PRODUCTOS.md`: búsqueda de productos.
- `../frontend/docs/README.md`: flujo SDD, prompts por fase y lista de specs.
- `../frontend/docs/constitution.md`: principios innegociables (§4 rige el trabajo de backend dentro de una spec).

## Al terminar cualquier tarea
- `poetry run pytest` en verde (y `npm run typecheck` y `npm run build` desde `frontend/` si la tarea tocó frontend).
- Si la tarea tocó `domain/`, la cobertura sigue en 100 %.
- Marcar la tarea como hecha en `tasks.md`.
- Si cambió el estado de una spec, actualizar su fila en `../frontend/docs/README.md` (sección «Specs»).
- Si la tarea cambió endpoints, `../docs/architecture/API-CONTRACT.md` tiene que quedar actualizado; si cambió el esquema, también `../docs/architecture/SCHEMA-DB.md`.
