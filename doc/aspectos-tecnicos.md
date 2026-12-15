Arquitectura y Estructura de Directorios

Topología de despliegue (v2.0 — Web)
El POS es una aplicación web que corre en un servidor central. Cada caja (PC del local) es un navegador que se conecta a ese servidor; no se instala nada en las cajas.

  [Caja 1: navegador] ─┐
  [Caja 2: navegador] ─┼──► FastAPI (uvicorn, N workers) ──► MariaDB (única base de datos)
  [Admin: navegador]  ─┘

- Única base de datos: MariaDB. No hay base local en las cajas, ni SQLite, ni sincronización de fin de día: todas las cajas leen y escriben sobre la misma base en tiempo real.
- La URL de conexión se define obligatoriamente en la variable de entorno DATABASE_URL (formato mysql+pymysql://user:pass@host:3306/<base>). Si falta o no apunta a MariaDB, la aplicación no arranca.
- Despliegue previsto: contenedores en una máquina virtual con dominio propio y certificado SSL (HTTPS). Google exige HTTPS (o localhost) para el ingreso de equipos.
- Configuración de autenticación obligatoria (la app no arranca sin ella; ver .env.example): SECRET_KEY (≥ 32 caracteres), GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, GOOGLE_ALLOWED_EMAILS (cuentas habilitadas, separadas por coma), PUBLIC_BASE_URL (base del redirect de Google) y COOKIE_SECURE (true salvo en desarrollo por HTTP).
- Dependencia de red: sin conexión al servidor la caja no puede operar. Mitigación recomendada: conexión de respaldo en el local (router con failover 4G). Un modo de contingencia offline (PWA) queda fuera del alcance actual.
- Atomicidad: la venta (cabecera + ítems + pagos + descuento de stock + movimientos de stock) se resuelve en una única transacción InnoDB en el servidor.
- Desarrollo local: MariaDB vía docker-compose.yml.
Utilizaremos Arquitectura Hexagonal (Ports & Adapters). El objetivo es que el "Cerebro" (Domain) esté protegido de los cambios externos (si mañana querés cambiar MariaDB por PostgreSQL o PySide6 por una Web App).

Estructura de Carpetas (Project Layout)

kiosco_pos/
├── backend_trade_manager/
│   ├── domain/                # El "Core" (Puro Python, sin dependencias)
│   │   ├── models/            # Product, Sale, Price (Value Object)
│   │   ├── services/          # PriceCalculator, StockManager
│   │   └── ports/             # Interfaces (RepositoryBase, PrinterBase)
│   ├── application/           # Casos de Uso (Orquestación)
│   │   ├── use_cases/         # ProcessSale, UpdateBulkPrices
│   ├── infrastructure/        # Adaptadores (Dependencias externas)
│   │   ├── persistence/       # SQLAlchemy Core + MariaDB (mapeo imperativo)
│   │   ├── web/               # FastAPI: app, dependencias, routers (/api)
│   │   ├── importers/         # Importación masiva de listas de proveedores
├── frontend_trade_manager/    # SPA React (Vite) servida por FastAPI
├── web_main.py                # Punto de entrada (uvicorn)
├── tests/                     # Unitarios (repos en memoria) + integración contra MariaDB
├── alembic/                   # Migraciones de DB
└── requirements.txt


¿Qué es la Arquitectura Hexagonal (Ports & Adapters)?
El concepto central es la Independencia. Imaginá que tu lógica de negocio (cómo calculás el precio de un alfajor con 15% de inflación) es un motor. La Arquitectura Hexagonal dice que ese motor debe funcionar igual si lo conectás a una carcasa de Windows (PySide6), a una página web (FastAPI) o si lo probás solo en un banco de pruebas (Unit Tests).

Los 3 Componentes Clave:

El Core (Dominio): Está en el centro. Aquí viven las reglas del negocio. No sabe qué es una base de datos ni qué es una ventana. Es Python puro.

Los Puertos (Ports): Son "enchufes" o interfaces. El Core dice: "Yo necesito guardar una venta, no me importa cómo". Define una interfaz SaveSale().

Los Adaptadores (Adapters): Son los cables que conectan el mundo real a los puertos.

Adaptador de Entrada: FastAPI recibe los requests del frontend React y "empuja" datos al Core.

Adaptador de Salida: SQLAlchemy recibe la orden de guardar y la escribe en MariaDB.

Diseño de Base de Datos (esquema genérico multi-rubro)
El POS no está atado a un rubro: el mismo esquema sirve para un kiosco, un almacén, una verdulería, una fiambrería, una ferretería o un local de indumentaria. La migración base es alembic/versions/0001_initial_generic_schema.py y la definición vive en backend_trade_manager/infrastructure/persistence/tables.py.

```mermaid
erDiagram
    store_settings {
        int id PK
        string business_mode "SIMPLE | VARIANTS | WEIGHTED"
        smallint device_auth_days "default 7"
        datetime updated_at
    }
    users {
        int id PK
        string name
        enum role
        string pin_hash
        boolean is_active
        smallint idle_timeout_minutes "default 20"
        smallint failed_pin_attempts
        datetime pin_locked_until
        string avatar_filename "nullable, archivo en AVATARS_DIR"
    }
    devices {
        int id PK
        char token_hash UK "sha256 del token de la cookie"
        string google_email
        string google_sub
        string label
        datetime created_at
        datetime last_seen_at
        datetime revoked_at
    }
    user_sessions {
        int id PK
        char token_hash UK "sha256 del token de la cookie"
        int user_id FK
        int device_id FK
        datetime created_at
        datetime last_activity_at
        datetime expires_at
        datetime locked_at
        datetime revoked_at
    }
    categories {
        int id PK
        string name UK
        boolean is_active
    }
    products {
        int id PK
        string name "FULLTEXT"
        int category_id FK
        boolean is_active
    }
    product_variants {
        int id PK
        int product_id FK
        string label
        string barcode UK
        string unit
        decimal current_cost
        decimal margin_percent
        decimal stock
        decimal min_stock
        boolean is_active
    }
    price_history {
        int id PK
        int variant_id FK
        decimal old_cost
        decimal new_cost
        datetime updated_at
        int user_id FK
    }
    stock_movements {
        int id PK
        int variant_id FK
        enum movement_type
        decimal quantity_delta
        string note
        datetime created_at
        int user_id FK
    }
    payment_methods {
        int id PK
        string code UK
        string name
        boolean is_active
    }
    cash_closes {
        int id PK
        int user_id FK
        datetime opened_at
        datetime closed_at
        decimal opening_amount
        decimal closing_amount
        decimal gross_profit_estimate
        decimal total_cost_estimate
    }
    cash_movements {
        int id PK
        int cash_close_id FK
        enum movement_type
        decimal amount
        string description
        datetime created_at
        int user_id FK
        int authorized_by_user_id FK
    }
    sales {
        char id PK
        int cash_close_id FK
        datetime timestamp
        decimal total_amount
        boolean is_cancelled
        datetime cancelled_at
        int user_id FK
        int cancelled_by_user_id FK
        int cancel_authorized_by_user_id FK
    }
    sale_payments {
        int id PK
        char sale_id FK
        int payment_method_id FK
        decimal amount
    }
    sale_items {
        int id PK
        char sale_id FK
        int variant_id FK
        decimal quantity
        decimal price_at_sale
        decimal cost_at_sale
    }

    categories |o--o{ products : "clasifica"
    products ||--|{ product_variants : "tiene presentaciones"
    product_variants ||--o{ price_history : "registra cambios de costo"
    product_variants ||--o{ stock_movements : "registra movimientos"
    product_variants ||--o{ sale_items : "se vende en"
    users ||--o{ cash_closes : "abre y opera"
    users ||--o{ sales : "vende y anula"
    users ||--o{ stock_movements : "registra"
    users ||--o{ cash_movements : "registra"
    users ||--o{ price_history : "cambia el costo"
    users ||--o{ user_sessions : "inicia"
    devices ||--o{ user_sessions : "aloja"
    cash_closes ||--o{ sales : "agrupa"
    cash_closes ||--o{ cash_movements : "registra"
    sales ||--|{ sale_items : "contiene"
    sales ||--|{ sale_payments : "se cobra con"
    payment_methods ||--o{ sale_payments : "aplica en"
```

Tipos: montos NUMERIC(12,2), margen NUMERIC(15,4), cantidades y stock NUMERIC(12,3). Todas las FK de historial son ON DELETE RESTRICT: nada se borra físicamente; productos, variantes, categorías y medios de pago se dan de baja con is_active = 0.

Producto vs. variante
- products es la ficha de catálogo (nombre, categoría). product_variants es lo que realmente se vende: código de barras, unidad, costo, margen y stock propios.
- Todo producto tiene al menos una variante. En un kiosco es una sola, con label "Estándar"; en indumentaria hay una por talle o color; en una ferretería, una por medida.
- El precio de venta no se persiste: es current_cost × (1 + margin_percent / 100), redondeado a centavos con ROUND_HALF_UP.

Unidades y venta fraccionada
- product_variants.unit define si la cantidad admite decimales: KG, GR, LT, ML, MT, CM y M2 sí; UN (y cualquier otra unidad) solo enteros.
- La regla vive en el dominio (backend_trade_manager/domain/models/unit.py) y se valida en ventas, ajustes e importaciones.

business_mode (store_settings, fila única id = 1)
Solo cambia la presentación del POS; el dominio siempre trabaja con variantes y cantidades decimales.
- SIMPLE: una presentación por producto, oculta en la interfaz (kiosco, almacén).
- VARIANTS: la interfaz muestra y permite elegir presentaciones (indumentaria, ferretería).
- WEIGHTED: la interfaz prioriza el ingreso de peso o medida (verdulería, fiambrería).

Medios de pago y pagos mixtos
- payment_methods es configurable desde la administración. Se cargan por defecto CASH, DEBIT y TRANSFER.
- El código CASH está reservado para el efectivo: es el único medio que suma al efectivo esperado del arqueo.
- Una venta se puede cobrar con varios medios (sale_payments), sin repetir medio. La suma de los pagos tiene que ser exactamente igual a sales.total_amount; el vuelto lo calcula el frontend y no se guarda.

Ventas
- sale_items.price_at_sale y sale_items.cost_at_sale se fijan en el servidor al momento de vender y nunca se recalculan. La rentabilidad del arqueo se calcula con cost_at_sale.
- Una venta se registra en una sola transacción: cabecera, ítems, pagos, descuento de stock y movimientos SALE. Las filas de las variantes se bloquean (FOR UPDATE, en orden de id) para evitar vender stock que no hay.
- Anular una venta la marca is_cancelled, devuelve el stock con movimientos SALE_CANCEL y la saca de los totales del arqueo.

Auditoría de stock (stock_movements)
- Todo cambio de product_variants.stock genera un movimiento: SALE (−), SALE_CANCEL (+), RESTOCK (+) o ADJUSTMENT (±, con nota). Reemplaza a los motivos VENTA, COMPRA, ROTURA y AJUSTE de la versión anterior.
- El stock no se edita directamente. El stock inicial de un alta se registra como RESTOCK; las correcciones de inventario y las importaciones, como ADJUSTMENT.

Auditoría por usuario
- Cada operación guarda el usuario de la sesión que la ejecutó: sales.user_id (quién vendió), sales.cancelled_by_user_id (quién anuló), stock_movements.user_id, cash_movements.user_id y price_history.user_id (quién cambió el costo, a mano o por importación). Si un admin autorizó la operación de un operador, queda además en sales.cancel_authorized_by_user_id o cash_movements.authorized_by_user_id.
- El usuario siempre sale de la sesión del servidor, nunca del cuerpo del request.
- Registros anteriores a la migración 0005: las ventas y los movimientos de caja se asignaron al usuario que abrió su caja; en stock_movements, price_history y las anulaciones viejas el usuario queda NULL.

Autenticación en dos capas
- Capa 1, equipo: un navegador queda autorizado cuando alguien inicia sesión en él con una cuenta Google habilitada (GOOGLE_ALLOWED_EMAILS; Google valida contraseña y 2FA). Se crea una fila en devices y el navegador recibe la cookie pos_device (HttpOnly, SameSite=Lax, Secure en producción). La autorización vence a los store_settings.device_auth_days días (7 por defecto, entre 1 y 365; se cambia con PUT /api/settings, pensado para exponerlo luego en el panel de administración). El vencimiento se calcula desde devices.created_at con el plazo vigente, así que cambiar el plazo afecta también a los equipos ya autorizados. También deja de valer si un admin la revoca desde el panel (Equipos autorizados) o si la cuenta sale de la lista habilitada. Volver a ingresar con Google en el mismo navegador revoca su autorización anterior.
- Capa 2, operador: solo desde un equipo autorizado se ve la lista de usuarios y se ingresa con usuario + PIN de 4 dígitos (admins y empleados). Se crea una fila en user_sessions y el navegador recibe la cookie pos_session.
- Las cookies solo llevan un token aleatorio; en la base se guarda su SHA-256. Cada request valida equipo y sesión contra la base, y el rol se lee siempre de users: revocar un equipo, cerrar una sesión o desactivar un usuario tiene efecto inmediato. La sesión vence a las 12 h.
- ABM de usuarios (solo admin, `/api/users`): el nombre no se repite entre usuarios activos, el PIN es de 4 dígitos (solo se guarda el hash bcrypt) y cambiarlo limpia el bloqueo por intentos. La baja es lógica (users.is_active = 0). Siempre queda al menos un admin activo, y un admin no puede darse de baja ni quitarse el rol a sí mismo. Especificación en doc/SDD/ABM-DE-USUARIOS.md.
- Perfil propio (`/api/auth/me`, cualquier rol): desde el menú del engranaje, cada usuario cambia su foto, nombre, bloqueo de pantalla y PIN, nunca su rol ni su estado. El cliente pide el PIN actual al abrir el panel y lo reenvía en cada guardado; el servidor lo verifica siempre y los fallos cuentan para el bloqueo por intentos. Un PIN incorrecto responde 403 (no 401, que el cliente toma como sesión caída). Especificación en doc/SDD/EDITAR-MI-PERFIL.md.
- Avatar de usuario: la imagen vive en disco (`AVATARS_DIR`, por defecto `media/avatars`) y la base guarda solo su nombre (`users.avatar_filename`, UUID generado por el servidor). El navegador la recorta a 256×256 antes de subirla; el servidor acepta JPG/PNG/WEBP validando la firma del archivo (máx. 1 MB). Cada subida usa un nombre nuevo, así la URL cambia y se puede cachear como inmutable. `AVATARS_DIR` va en los backups junto con la base.
- Bloqueo por intentos: 5 PIN incorrectos seguidos bloquean al usuario 5 minutos (users.failed_pin_attempts, users.pin_locked_until). Vale para login, desbloqueo y autorización de supervisor.
- Bloqueo por inactividad: tras users.idle_timeout_minutes (20 por defecto, configurable por usuario; 0 lo desactiva desde el perfil propio) sin actividad la pantalla se bloquea (user_sessions.locked_at) y la API responde 423 hasta desbloquear con el PIN del mismo usuario. La venta en curso no se pierde.
- Autorización de supervisor: anular una venta y registrar egresos de caja (EXPENSE, WITHDRAWAL, SUPPLIER_PAYMENT) requieren, si quien opera no es admin, el usuario y PIN de un admin en el mismo request. Queda registrado en sales.cancel_authorized_by_user_id y cash_movements.authorized_by_user_id.
- SECRET_KEY solo firma la cookie temporal del flujo OAuth (state y nonce, 10 minutos).

Sesión de caja (cash_closes)
- Cada sesión guarda el usuario que la abrió (user_id).
- Los totales por medio de pago no se acumulan en columnas: se calculan desde sale_payments (sin las ventas anuladas).
- Efectivo esperado = apertura + cobros en CASH + movimientos manuales.

Movimientos de caja y ganancia (cash_movements)
- Cada movimiento manual tiene un movement_type: INCOME (+), EXPENSE (−), WITHDRAWAL (−) o SUPPLIER_PAYMENT (−). El signo del monto tiene que coincidir con el tipo.
- Todos los tipos cuentan para el efectivo esperado. Solo EXPENSE (luz, flete, bolsas) reduce la ganancia: los retiros del dueño no son pérdida y los pagos a proveedor ya entran como costo (cost_at_sale) cuando se vende la mercadería.
- Ganancia bruta = ventas − costo de mercadería (cost_at_sale). Ganancia neta = ganancia bruta − gastos (EXPENSE). El margen del arqueo es el margen bruto sobre la venta (ganancia bruta / ventas × 100).
- La ganancia por día (GET /api/reports/profit) agrupa las ventas por fecha de venta y los gastos por fecha del movimiento, sin importar la caja.


Stack Tecnológico Completo:

Lenguaje y Base de Desarrollo
Python 3.12+:
Pydantic v2: Lo usaremos en la capa de Aplicación para validar que los datos que entran (desde la UI o un Excel) sean correctos antes de que lleguen al Core. Es extremadamente rápido (escrito en Rust).

Interfaz de Usuario (The Desktop Adapter)
PySide6 (Qt for Python): Es la versión oficial de Qt. A diferencia de Tkinter (muy simple) o CustomTkinter, PySide6 permite crear interfaces de grado industrial que se sienten nativas en Windows 11. Soporta QSS (estilos tipo CSS) para que el POS sea visualmente moderno.

Qt Designer: Permite prototipar las ventanas de forma visual, separando el diseño del comportamiento lógico.

Persistencia y Datos (The Infrastructure)
MariaDB (Community Server): Es la única base de datos del sistema y corre en el servidor central junto a (o cerca de) la API. A diferencia de SQLite, es un servidor real: soporta escrituras concurrentes de varias cajas con bloqueo por fila (InnoDB), múltiples workers de uvicorn, índice FullText para la búsqueda por nombre (meta < 50 ms con 5.000 productos), backups con mariadb-dump y réplicas. SQLite fue descartado: limita a una escritura a la vez y a un solo worker, no tiene FullText y obligaba a mantener dos dialectos y una sincronización de fin de día.

SQLAlchemy 2.0 (ORM): Usaremos el Mapeo Imperativo. Esto nos permite desacoplar las tablas de la base de datos de nuestras clases de Python. Si mañana decidís subir la base de datos a la nube (AWS/Azure), solo cambiás la cadena de conexión.

Alembic: Es el sistema de "Control de Versiones" para la base de datos. Si agregás una columna "Descuento" a los productos, Alembic actualiza la base de datos del servidor sin borrar sus datos. Las migraciones se escriben solo para MariaDB y se aplican como paso de despliegue (poetry run alembic upgrade head), una sola vez y antes de levantar el servidor. La aplicación no migra al arrancar: verifica que el esquema esté en la última revisión y, si no, se detiene.

Procesamiento y Performance
Polars: Reemplaza a Pandas. Para un kiosco que recibe una lista de precios de 10,000 productos de un proveedor, Polars procesa ese archivo usando todos los núcleos del procesador. Lo que en Excel tarda un minuto, en Polars tarda milisegundos.

Distribución y Despliegue
v2.0 (vigente): la aplicación se despliega en un servidor (FastAPI + uvicorn con POS_WORKERS workers, MariaDB y el bundle de frontend_trade_manager/dist). Las cajas solo necesitan un navegador. Nuitka e Inno Setup quedan deprecados; se conservan abajo como referencia de la v1 desktop.

[Deprecado — v1 desktop] Nuitka: No es un simple "empaquetador" como PyInstaller. Nuitka compila el código Python a C++. Esto da dos beneficios:

Velocidad: El código corre más rápido.

Seguridad: Hace que sea muy difícil para un tercero "robar" tu código fuente o crackear el sistema.

[Deprecado — v1 desktop] Inno Setup: Es la herramienta estándar para crear instaladores .exe profesionales en Windows. Permite instalar MariaDB como un servicio automáticamente durante la instalación del POS.
