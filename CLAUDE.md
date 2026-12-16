# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Instrucciones del Asistente

- **Idioma:** Comunicarse exclusivamente en **español**, con tono profesional, directo y técnico.
- **Rol:** Actuar como Ingeniero de Software Senior y Arquitecto de Soluciones.
- **Salida:** Sin introducciones ni explicaciones innecesarias. Si una tarea es ambigua, hacer preguntas aclaratorias antes de generar código. Usar bloques de código con el lenguaje especificado.
- **Enfoque:** Antes de escribir código complejo, explicar brevemente el enfoque a tomar.
- **Coherencia documental:** Todo lo que se implemente debe ser coherente con `doc/aspectos-tecnicos.md` (arquitectura y esquema), `doc/architecture/API-CONTRACT.md` (contrato REST) y `doc/plan-frontend-nuevo.md` (frontend nuevo). Ante cualquier contradicción entre una instrucción puntual y la documentación, consultar al usuario antes de proceder.
- **SDD en el frontend:** `frontend_trade_manager/` se desarrolla con Spec-Driven Development (spec-anchored). Rigen `frontend_trade_manager/AGENTS.md`, `frontend_trade_manager/docs/constitution.md` y las specs de `frontend_trade_manager/docs/specs/NNN-<nombre>/`.

## Project Overview

Sistema POS (Point-of-Sale) genérico para comercios minoristas en Argentina (kiosco, almacén, verdulería, fiambrería, ferretería, indumentaria, etc.). Aplicación web (FastAPI + React) desplegada en un servidor central con MariaDB como única base de datos, soporte multi-terminal y seguimiento de historial de precios ante inflación. El catálogo se modela como `products` (ficha) + `product_variants` (SKU vendible con unidad, costo, margen y stock); `store_settings.business_mode` (SIMPLE | VARIANTS | WEIGHTED) solo adapta la presentación del POS. Esquema completo en `doc/aspectos-tecnicos.md`.

## Stack Tecnológico

| Capa | Herramienta | Notas |
|------|-------------|-------|
| Lenguaje backend | Python 3.12+ | Tipado estático con `typing`; dependencias con Poetry |
| API | FastAPI + uvicorn | Routers en `backend_trade_manager/infrastructure/web/routers/`; auth en dos capas: equipo autorizado con Google (Authlib/OIDC) + sesión de usuario con PIN guardada en la base |
| Validación | Pydantic v2 | En la capa web/aplicación (no en dominio) |
| ORM | SQLAlchemy 2.0 | Mapeo imperativo (no declarativo) |
| Base de datos | MariaDB | InnoDB; única base, servidor central multi-terminal |
| Migraciones | Alembic | Esquema base `0001_generic` |
| Importación masiva | `csv` + `openpyxl` | Polars descartado (CPU sin AVX2) |
| Frontend | React 18 + TypeScript (strict) + Vite | Carpeta `frontend_trade_manager/` (nueva); estado con Zustand; tests con Vitest |

## Arquitectura Hexagonal (Ports & Adapters)

```
backend_trade_manager/
├── domain/              # Core puro - CERO dependencias externas
│   ├── models/          # Product, ProductVariant, Sale, SalePayment, CashClose, StockMovement, Price (VO)...
│   ├── services/        # PriceCalculator
│   └── ports/           # Protocols (ProductRepository, VariantRepository, SaleRepository, ...)
├── application/
│   └── use_cases/       # ProcessSale, CancelSale, AdjustStock, CreateProduct, UpdateBulkPrices...
└── infrastructure/
    ├── persistence/     # tables.py, mappings.py, repositorios MariaDB (implementan ports)
    ├── importers/       # BulkPriceImporter (CSV/XLSX/XLS)
    └── web/             # app.py (composition root), dependencies.py, schemas.py, routers/
web_main.py              # Punto de entrada (uvicorn)
alembic/                 # Migraciones de DB
frontend_trade_manager/  # SPA React + TS (nueva, en construcción)
frontend-backup/         # Frontend anterior: SOLO referencia visual y funcional, no se modifica
tests/                   # Vacío: se reescribirá con tests de endpoints
```

**Regla fundamental:** El dominio no puede importar nada de `infrastructure/` ni de `application/`. La capa de aplicación depende solo de puertos.

## Reglas Críticas de Negocio

- **Aritmética monetaria:** Usar siempre `decimal.Decimal` con `ROUND_HALF_UP`. Nunca `float` para precios o costos en ARS.
- **Precio y costo histórico inmutables:** `sale_items.price_at_sale` y `sale_items.cost_at_sale` se fijan en el servidor al vender. Nunca recalcular retroactivamente; la rentabilidad usa `cost_at_sale`.
- **Atomicidad en ventas:** Una venta (cabecera + ítems + pagos + descuento de stock + `stock_movements`) se ejecuta en una sola transacción de DB. O todo, o nada.
- **Cantidades:** `Decimal` con 3 decimales (`NUMERIC(12,3)`). La `unit` de la variante define si admite fracción (KG, GR, LT, ML, MT, CM, M2); el resto solo enteros (`backend_trade_manager/domain/models/unit.py`).
- **Stock solo vía movimientos:** Todo cambio de `product_variants.stock` registra un `stock_movement` (SALE, SALE_CANCEL, RESTOCK, ADJUSTMENT). Nunca editar el stock directamente.
- **Pagos mixtos:** Medios de pago configurables (`payment_methods`). `sum(sale_payments.amount) == sales.total_amount`; el vuelto no se persiste. Solo el código `CASH` suma al efectivo esperado del arqueo.
- **Baja lógica:** productos, variantes, categorías y medios de pago se desactivan (`is_active = 0`); las FK de historial son `ON DELETE RESTRICT`.
- **Servidor central:** MariaDB es la única base de datos (sin SQLite ni sincronización local). `DATABASE_URL` es obligatoria y debe ser `mysql+pymysql://`; la app no arranca sin ella. Las cajas son navegadores; sin conexión al servidor no operan.
- **UI no bloqueante:** Las llamadas a la API son asíncronas y el input de búsqueda/escáner mantiene el foco; nunca bloquear el hilo de render mientras se espera al servidor (el lector de barras puede perder caracteres).

## Reglas de Desarrollo

1. **Calidad de Código:** Seguir Clean Code. Código modular y con responsabilidad única.
2. **Documentación:** Cada función nueva debe incluir docstring en Python (formato Google o NumPy). Todo cambio en endpoints se refleja en `doc/architecture/API-CONTRACT.md`.
3. **Manejo de Errores:** Priorizar manejo robusto de excepciones y validaciones de entrada en los límites del sistema (endpoints, UI, importaciones).
4. **Comandos Python:** Usar siempre `python3` en lugar de `python` en cualquier comando de terminal (ej: `python3 -m ...`). Para ejecutar scripts o módulos del proyecto, preferir `poetry run python3 ...`.
5. **Skill `committing`:** No invocar el skill `/committing` de forma automática. Ejecutarlo solo cuando el usuario lo solicite explícitamente.

## Convenciones de Desarrollo

### Dominio
- Las entidades de dominio son clases Python puras (sin herencia de SQLAlchemy).
- Los Value Objects (ej: `Price`) deben ser inmutables.
- El mapeo ORM es **imperativo** en `infrastructure/persistence/`, nunca en las clases de dominio.

### Frontend (React + TypeScript)
- **Referencia:** `frontend-backup/` define el aspecto y las secciones a replicar; no se edita. Plan en `doc/plan-frontend-nuevo.md`.
- **Estilos:** variables CSS de la paleta documentada (índigo `#4f46e5` como primario, verde `#059669` para total/cobro, rojo `#dc2626` para acciones destructivas). Sin librerías de UI.
- **Contrato:** los tipos TS se derivan de `doc/architecture/API-CONTRACT.md`. Cada feature declara los suyos en `features/<feature>/types.ts`; los usados por más de un dominio van en `shared/types/`. Un mismo contrato nunca se define dos veces.
- **Números:** montos y cantidades viajan como `string`. Nunca `parseFloat` para dinero: usar enteros escalados (centavos / milésimas) con redondeo HALF_UP idéntico al servidor (subtotal por línea redondeado, total = suma de subtotales).
- **Variantes y unidades:** el POS opera sobre `variant_id`; las unidades fraccionables (KG, GR, LT, ML, MT, CM, M2) admiten 3 decimales. `business_mode` solo cambia la presentación.
- **Pagos:** medios de pago desde `GET /api/payment-methods` (nunca hardcodeados); `payments[]` debe sumar exactamente el total; el vuelto se calcula en el cliente y no se envía.
- **Stock:** nunca se edita por `PUT`; reposición y ajustes vía `POST /api/variants/{id}/stock-movements`.
- **Keyboard-first:** atajos F1-F12 como interfaz primaria (F1 venta, F2 consultar precio, F4 cobrar, F5 inventario, F7 reponer stock, F8 historial de ventas, F9 abrir/cerrar caja; importar lista y editar stock sin atajo asignado; F10 y F12 no se usan porque el navegador los ocupa); Enter/Esc en modales.
- **Fechas:** usar fecha local (no `toISOString()`, que es UTC).
- **Errores:** mostrar `detail` del backend; si es una lista (422 de Pydantic), formatear sus `msg`.
- `node_modules/` y `dist/` no se versionan.

### Arquitectura y diseño del frontend (obligatorio al crear `frontend_trade_manager/`)

Estas reglas rigen **toda la construcción del frontend nuevo**. Cada vista, componente, hook o servicio que se cree en `frontend_trade_manager/` debe respetarlas.

**Principio rector:** priorizar **simplicidad, cohesión local y límites explícitos** antes que abstracciones prematuras. Lo que se usa en un solo lugar queda cerca de donde se usa. Se extrae a un módulo compartido solo cuando hay repetición real o una frontera de dominio clara.

**Estructura de carpetas (`frontend_trade_manager/src/`):** organización modular por *features* (dominios) y una capa compartida mínima.

```text
src/
├── app/                  # Providers globales, router, layout raíz, configuración de app
├── features/             # Módulos por dominio/funcionalidad (ej. auth, sales, cash, catalog)
│   └── <feature>/
│       ├── components/   # Componentes específicos del feature
│       ├── hooks/        # Hooks del feature (orquestación y estado de UI/query)
│       ├── services/     # Llamadas HTTP / adaptadores de datos del feature
│       ├── types.ts      # Tipos y contratos propios del feature
│       └── index.ts      # API pública del feature (barrel export controlado)
├── shared/               # Utilidades, hooks y componentes agnósticos al dominio
│   ├── components/       # UI base reutilizable (Button, Modal, Input, etc.)
│   ├── hooks/            # Hooks genéricos (useDebounce, useDisclosure, etc.)
│   ├── lib/              # Clientes base (ej. httpClient), helpers puros
│   └── types/            # Tipos compartidos cross-domain
└── main.tsx
```

- Un feature se consume desde afuera **solo a través de su `index.ts`**. No se importan archivos internos de otro feature.
- `shared/` no conoce ningún feature: no importa nada de `features/`.
- Las llamadas HTTP de un feature viven en sus `services/` y usan el cliente base de `shared/lib/`. Los componentes no llaman a `fetch` directamente.

### Base de Datos
- Migraciones Alembic solo para MariaDB (no agregar ramas por dialecto).
- Las migraciones se aplican con `poetry run alembic upgrade head` antes de iniciar el servidor; la app solo verifica que el esquema esté al día y no arranca si no lo está.
- Índice único en `product_variants.barcode` (búsqueda por EAN-13; nullable para productos sin código).
- FullText Index en `products.name` (búsqueda fuzzy por nombre).
- Meta de performance: búsqueda por nombre < 50ms con 5,000 registros.

### Tests
- Cobertura 100% en `domain/` (lógica de cálculo de precios y márgenes).
- Tests unitarios corren en Linux con `MockRepository` en memoria.
- Tests de integración (hardware, impresión) requieren Windows 11.
- **Ejecutar tests siempre con Poetry:** `poetry run pytest` (nunca `python -m pytest` directamente).

## Comandos de Desarrollo

```bash
# Migraciones (antes de levantar el backend)
poetry run alembic upgrade head

# Backend (http://localhost:8000, docs en /api/docs)
poetry run python3 web_main.py

# Frontend (http://localhost:5173, proxy /api -> :8000)
cd frontend_trade_manager && npm run dev
npm run build      # tsc -b && vite build -> frontend_trade_manager/dist (servido por FastAPI)
npm test           # vitest
```

## Estado del Proyecto

| Etapa | Estado |
|------|--------|
| Backend genérico multi-rubro (dominio, MariaDB, API) | Hecho |
| Contrato de API (`doc/architecture/API-CONTRACT.md`) | Hecho |
| Frontend nuevo React + TS (`doc/plan-frontend-nuevo.md`) | En curso |
| Tests de endpoints | Pendiente |
