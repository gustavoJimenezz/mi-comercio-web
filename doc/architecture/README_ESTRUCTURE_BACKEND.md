## Arquitectura hexagonal

https://github.com/luizferreira-io/hexagonal-architecture-python-example

https://github.com/merrazeal/python-hexagonal-architecture-example

                    ┌─────────────────────────────────────────┐
                    │         MUNDO EXTERIOR                 │
                    │     (Cliente HTTP, Usuario, GUI)       │
                    └─────────────────┬───────────────────────┘
                                      │
                                      ▼
                    ┌─────────────────────────────────────────┐
                    │         INFRAESTRUCTURA                │
                    │      ADAPTADOR DE ENTRADA              │
                    │   FastAPI Router / endpoint            │
                    │   (Recibe petición HTTP)              │
                    └─────────────────┬───────────────────────┘
                                      │
                                      ▼
┌─────────────────────────────────────────────────────────────────────────┐
│                    CAPA DE APLICACIÓN                                  │
│                    ┌─────────────────────────────────────────┐         │
│                    │      PUERTO DE ENTRADA                  │         │
│                    │   Caso de uso: ProcessSale              │         │
│                    │   (application/use_cases/)             │         │
│                    └─────────────────┬───────────────────────┘         │
│                                      │                                 │
│                                      ▼                                 │
│                    ┌─────────────────────────────────────────┐         │
│                    │            DOMINIO                      │         │
│                    │   - Entidades: Product, Sale, User     │         │
│                    │   - Reglas de negocio                  │         │
│                    │   - Servicios de dominio              │         │
│                    │   (domain/models/, domain/services/)  │         │
│                    └─────────────────┬───────────────────────┘         │
│                                      │                                 │
│                    ┌─────────────────┴───────────────────────┐         │
│                    │      PUERTO DE SALIDA                  │         │
│                    │   ProductRepository                    │         │
│                    │   (domain/ports/)                     │         │
│                    └─────────────────┬───────────────────────┘         │
└──────────────────────────────────────┼──────────────────────────────────┘
                                       │
                                       ▼
                    ┌─────────────────────────────────────────┐
                    │         INFRAESTRUCTURA                │
                    │      ADAPTADOR DE SALIDA               │
                    │   MariaDBProductRepository             │
                    │   (Implementa ProductRepository        │
                    │    con SQLAlchemy)                    │
                    └─────────────────┬───────────────────────┘
                                      │
                                      ▼
                    ┌─────────────────────────────────────────┐
                    │         INFRAESTRUCTURA                │
                    │      BASE DE DATOS                     │
                    │        MariaDB                         │
                    └─────────────────────────────────────────┘


La arquitectura hexagonal es un patrón arquitectónico que establece una separación estricta entre el núcleo del sistema (`domain/` + `application/`) y los mecanismos externos (bases de datos, interfaces de usuario, servicios web, hardware). El objetivo es aislar la lógica de negocio de los detalles tecnológicos, permitiendo que el sistema sea independiente de la infraestructura.

El nombre "hexagonal" proviene de la representación visual donde el núcleo está rodeado por un hexágono que simboliza los puertos de entrada y salida, aunque no hay una relación literal con seis lados; simplemente representa un espacio interior (núcleo) y un espacio exterior (adaptadores).

ESTRUCTURA DE CAPAS
La arquitectura se organiza en tres capas concéntricas:

1. NÚCLEO (DOMAIN)

Contiene las entidades de negocio (Producto, Venta, Usuario)

Implementa las reglas de negocio puras

No tiene dependencias externas (ni ORM, ni frameworks, ni librerías de infraestructura)

Es código Python puro, testeable en aislamiento

2. CAPA DE APLICACIÓN (APPLICATION)

Contiene los casos de uso (Use Cases)

Orquesta el flujo de trabajo utilizando las entidades del dominio

Depende de los puertos (interfaces) definidos en dominio

No contiene lógica de negocio; solo coordina

3. INFRAESTRUCTURA (INFRASTRUCTURE)

Implementa los puertos definidos en el dominio

Contiene adaptadores concretos: bases de datos, APIs web, hardware, interfaces de usuario

Conoce al dominio y a la aplicación, pero el dominio no la conoce a ella 


### backend_trade_manager/infractucture
PROPÓSITO DE INFRASTRUCTURE EN ARQUITECTURA HEXAGONAL
En arquitectura hexagonal, `infrastructure` es la capa más externa. Contiene todas las implementaciones concretas que conectan el **núcleo** (`domain/` + `application/`) con el mundo exterior: bases de datos, API web, hardware e interfaces de usuario. Su propósito es implementar los puertos definidos en `domain/ports/` usando tecnologías específicas.

La infraestructura conoce a `domain/` y a `application/`, pero el núcleo no conoce a la infraestructura. Esto permite cambiar completamente la tecnología subyacente sin afectar la lógica de negocio. Por ejemplo, se puede reemplazar MariaDB por PostgreSQL o FastAPI por Django sin modificar ni una línea del código de negocio.


##### backend_trade_manager/infractucture/web/dependencies.py

##### dependencies.py
El módulo dependencies.py implementa el mecanismo de inyección de dependencias de FastAPI. Su propósito fundamental es resolver y proveer todas las instancias necesarias para que los endpoints de la API puedan ejecutar su lógica sin conocer los detalles de implementación de las dependencias que utilizan.

Centralizar la inyección de dependencias en este módulo mantiene la separación de capas característica de la arquitectura hexagonal. Los endpoints en routers/ solo conocen las interfaces definidas en domain/ports/ y los casos de uso en application/use_cases/, pero no saben cómo se implementan concretamente esas interfaces ni cómo se obtienen las instancias.

Si se decide cambiar la implementación de un repositorio, solo se modifica la función factory correspondiente en dependencies.py, y todos los endpoints que lo usan quedan automáticamente actualizados. De igual manera, si se cambia la forma de crear sesiones de base de datos, solo se toca get_session() y el cambio se propaga a todos los repositorios.

RELACIÓN CON EL ESTADO DE LA APLICACIÓN
La función get_session() obtiene session_factory de request.app.state, que es el estado compartido de la aplicación FastAPI. Este estado fue inicializado durante el evento lifespan en app.py, donde se configura y almacena la fábrica de sesiones. Este patrón permite que la misma instancia de fábrica se comparta entre todos los requests, mientras que cada request obtiene su propia sesión individual.

#### web/routers/
La carpeta routers/ contiene los endpoints HTTP de la API. Cada archivo agrupa endpoints relacionados por dominio funcional: autenticación, operaciones de punto de venta, administración de productos, caja, etc.


#### BulkPriceImporter
Este módulo implementa un adaptador de importación masiva que permite cargar listas de precios de proveedores desde archivos CSV o Excel (XLSX/XLS) y convertirlos en DTOs válidos para el caso de uso update_bulk_prices.

Pertenece a la capa de infrastructure/importers porque actúa como un adaptador de entrada que traduce datos provenientes de archivos externos (formato proveedor) al formato interno que entiende la aplicación. La lógica de negocio no sabe cómo se obtienen los datos, solo recibe los DTOs ya validados a través del caso de uso.

Este importador implementa el puerto de entrada definido por el caso de uso update_bulk_prices en application/use_cases/. El adaptador traduce el formato del archivo (CSV/Excel) al DTO interno ProductImportRow, que el caso de uso procesa. La capa de dominio no conoce la existencia de archivos ni formatos de proveedores; solo define la estructura de datos que espera mediante el DTO.

El desacoplamiento entre la lectura del archivo, el parsing, la validación y la aplicación de reglas de negocio permite reemplazar fácilmente el mecanismo de importación sin afectar la lógica central. Por ejemplo, se podría añadir soporte para JSON o Google Sheets simplemente implementando nuevos adaptadores que produzcan el mismo ImportSheet.



### backend_trade_manager/domain
PROPÓSITO: QUÉ ES EL NEGOCIO

`domain/` es el centro del sistema. Modela los conceptos del kiosco (producto, precio, venta, caja, usuario) y las **reglas que siempre deben cumplirse**, sin importar desde dónde se use: web, escritorio o un test.

**Regla de oro:** no importa nada de `application/` ni de `infrastructure/`, ni ningún framework (FastAPI, SQLAlchemy, Pydantic). Solo Python estándar: `dataclasses`, `decimal`, `typing`, `uuid`.

```
domain/
├── models/    → los "sustantivos" del negocio y sus invariantes
├── services/  → cálculos de negocio que no pertenecen a una sola entidad
└── ports/     → contratos (Protocol) de lo que el núcleo NECESITA del exterior
```

#### domain/models/ — Entidades y Value Objects

| Tipo | Qué lo identifica | ¿Mutable? | Ejemplos |
|---|---|---|---|
| **Entidad** | Tiene identidad (`id`): dos productos con el mismo nombre siguen siendo distintos | Sí | `Product`, `Sale`, `CashClose`, `User` |
| **Value Object** | Se define por su valor: `Price("100") == Price("100")` | **No** (`frozen=True`) | `Price`, `SaleItem` |

Cada modelo **se protege a sí mismo**: valida sus invariantes al crearse y en cada cambio.

- `Product.__post_init__`: rechaza barcode vacío, costo, margen o stock negativos.
- `Product.decrement_stock`: impide que el stock quede negativo.
- `Price.__init__`: redondea siempre con `ROUND_HALF_UP` a 2 decimales. La regla monetaria del proyecto está encapsulada en un único lugar.
- `SaleItem` es `frozen`: así se implementa la regla "`price_at_sale` es inmutable", porque no hay forma de modificarlo después de crearlo.

Un objeto de dominio nunca puede existir en un estado inválido.

#### domain/services/ — Servicios de dominio

Contiene lógica de negocio que **no es natural ubicar en una entidad**, porque opera sobre varios valores o es un cálculo independiente. Son clases sin estado.

- `PriceCalculator`: calcula precio de venta desde costo y margen, margen desde costo y precio, aumentos masivos y costo máximo para un precio objetivo.

Criterio: si la regla es "de un producto", va en `Product`; si es "un cálculo del negocio" usado por varios, va en `services/`.

#### domain/ports/ — Puertos de salida

Son `Protocol` que declaran **qué** necesita el núcleo del exterior, sin decir **cómo** se resuelve:

- `ProductRepository`, `SaleRepository`, `CashCloseRepository`, `UserRepository`, etc.
- `PrinterBase`: imprimir tickets sin saber si es ESC/POS, CUPS o nada.

Viven en `domain/` porque el **dueño del contrato es el núcleo**. La infraestructura se adapta al núcleo, nunca al revés.

Las implementaciones concretas no heredan del `Protocol`: lo cumplen por **tipado estructural**. Si la clase tiene los métodos con la misma firma, satisface el contrato.


### backend_trade_manager/application
PROPÓSITO: QUÉ HACE EL SISTEMA

`application/` contiene los **casos de uso**: cada acción que un usuario puede pedirle al sistema ("procesar una venta", "buscar producto por código", "cerrar caja", "importar lista de precios").

Un caso de uso **orquesta**: recibe datos, pide cosas a los puertos, usa las entidades del dominio y devuelve un resultado. Es el **puerto de entrada** del núcleo, lo que la infraestructura (routers) puede invocar.

**Regla de oro:** importa solo de `domain/`. No conoce HTTP, ni SQL, ni archivos.

#### Anatomía de un caso de uso

```python
class ProcessSale:
    def __init__(self, sale_repo: SaleRepository, product_repo: ProductRepository):
        # 1. Recibe PUERTOS por constructor (inyección de dependencias)
        ...

    def execute(self, cart, payment_method, cash_close_id=None) -> Sale:
        # 2. Un único método público que ejecuta la acción
        ...
```

- **Constructor:** recibe dependencias tipadas con puertos, nunca con clases concretas.
- **`execute()`:** el punto de entrada, con los datos del pedido como argumentos.

#### Ejemplo: ProcessSale

```
execute(cart, payment_method)
 │
 ├─ 1. Validar entrada          → ¿carrito vacío?
 ├─ 2. Validar reglas           → ¿stock suficiente?
 ├─ 3. Construir dominio        → SaleItem(price_at_sale=product.current_price)
 │                                 └─ el precio lo calcula Product/Price (dominio)
 ├─ 4. Crear entidad            → Sale(items, payment_method)
 │                                 └─ Sale valida "al menos un ítem" (dominio)
 └─ 5. Persistir vía puerto     → self._sale_repo.save(sale)
                                   └─ no sabe qué motor hay detrás (MariaDB en producción, memoria en tests)
```

El caso de uso **no calcula precios ni redondea**: le pide `current_price` a `Product`, que usa `Price`. Tampoco sabe cómo se hace la transacción atómica: delega en `SaleRepository.save`, y la infraestructura se encarga.

Como recibe los repositorios por constructor, se puede testear sin base de datos:

```python
class FakeRepo:
    def get_by_barcode(self, barcode):
        return Product(barcode="779", name="Coca", current_cost=Decimal("100"))

assert GetProductByCode(FakeRepo()).execute("779") is not None
```


### Cómo encajan domain y application

```
             application/  (qué HACE)                domain/  (qué ES)
         ┌──────────────────────────────┐   ┌─────────────────────────────┐
router ─►│ ProcessSale.execute()        │   │ models/                     │
         │   1. valida pedido           │──►│   Product.current_price     │
         │   2. arma Sale + SaleItem    │──►│   Sale, SaleItem (frozen)   │
         │   3. persiste                │   │   Price (ROUND_HALF_UP)     │
         │        │                     │   │ services/                   │
         └────────┼─────────────────────┘   │   PriceCalculator           │
                  │ usa                     │ ports/                      │
                  └────────────────────────►│   SaleRepository (Protocol) │
                                            └──────────────┬──────────────┘
                                                           │ implementa
                                            infrastructure/persistence/
```

### ¿En qué capa va cada cosa?

| Pregunta | Si la respuesta es sí, va en… |
|---|---|
| ¿Es una regla que **siempre** debe cumplirse? ("el precio no puede ser negativo") | `domain/models` |
| ¿Es un cálculo del negocio que usan varios? ("margen desde costo y precio") | `domain/services` |
| ¿Es algo que el núcleo **necesita** del exterior? ("guardar una venta") | `domain/ports` |
| ¿Es una **acción** que pide el usuario, con pasos? ("procesar venta") | `application/use_cases` |
| ¿Menciona HTTP, SQL, archivos, impresora o una librería externa? | `infrastructure/` |



### Escenario: El usuario escanea un producto en el POS.

Adaptador de entrada (FastAPI router):

Recibe GET /pos/product?barcode=7791234567890

Convierte el parámetro URL a un string

Llama al caso de uso GetProductByCode.execute(barcode)

Caso de uso (Application):

Recibe el código de barras

Solicita al ProductRepository que busque el producto

Si existe, lo devuelve; si no, lanza excepción

Nota: El caso de uso no sabe si el repositorio usa MariaDB, un repositorio en memoria o un archivo JSON

Puerto de salida (Domain/ports):

Interfaz ProductRepository define el método get_by_barcode(barcode)

El caso de uso depende de esta interfaz, no de la implementación

Adaptador de salida (Infrastructure):

MariaDBProductRepository implementa la interfaz

Ejecuta SQL: SELECT * FROM products WHERE barcode = ?

Convierte el resultado a un objeto Product del dominio

Retorna el objeto al caso de uso