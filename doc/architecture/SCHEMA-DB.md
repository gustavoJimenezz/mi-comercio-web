Documentación de cambios — Base de Datos POS

Actualización del esquema de base de datos para adaptar el punto de venta a distintos rubros manteniendo una estructura simple, trazable y con alcance acotado.

1. Catálogo y variantes (store_settings, products, product_variants)

store_settings: guarda business_mode (SIMPLE, VARIANTS, WEIGHTED) para que el frontend adapte formularios y etiquetas según el rubro sin duplicar tablas.

products: conserva los datos generales del producto (name, category_id, is_active). Se elimina track_stock porque todos los productos descuentan stock.

product_variants: representa la presentación vendible con su propio barcode (opcional), unit (UN, KG, LT, MT), current_cost, margin_percent, stock y min_stock.

Todo producto tiene al menos una variante (label = 'Estándar' por defecto).

stock, min_stock y sale_items.quantity pasan de INT a NUMERIC(12,3) para soportar unidades enteras y fracciones/pesos.

2. Ventas, pagos y rentabilidad (sale_payments, sale_items)

payment_methods y sale_payments: reemplazan la columna fija payment_method en sales y las columnas fijas de medios de pago en cash_closes. Permiten uno o más cobros por venta y aplican efectivo (CASH) por defecto si no se indica otro.

sale_items.cost_at_sale: guarda el costo unitario al momento de la venta junto con price_at_sale, preservando la ganancia histórica ante futuros cambios de costo.

3. Trazabilidad y borrado seguro (stock_movements, is_active, ON DELETE RESTRICT)

stock_movements: registra cada cambio de stock con variant_id, movement_type (SALE, SALE_CANCEL, RESTOCK, ADJUSTMENT), quantity_delta (+ o -), note opcional y created_at.

Soft delete: se incorpora is_active en products, product_variants y categories para desactivar registros sin borrar historial.

Restricción de borrado: se reemplazan cascadas destructivas por ON DELETE RESTRICT en tablas operativas e históricas para evitar pérdidas accidentales de datos.

4. Caja y usuarios (cash_closes.user_id)

Se vincula user_id a cash_closes para identificar quién abrió y operó la caja, asociando cada venta a su cash_close_id.

5. Fuera de alcance en esta etapa

Clientes y cuenta corriente: no se incluyen en este modelo.
Multi-sucursal y multi-caja: postergados para una etapa futura.


erDiagram
    store_settings {
        int id PK
        string business_mode "SIMPLE | VARIANTS | WEIGHTED"
        datetime updated_at
    }

    users {
        int id PK
        string name "VARCHAR(100)"
        enum role "user_role_enum"
        string pin_hash "VARCHAR(60) bcrypt"
        boolean is_active "default 1"
    }

    categories {
        int id PK
        string name UK "VARCHAR(100)"
        boolean is_active "default 1"
    }

    products {
        int id PK
        string name "VARCHAR(250) FULLTEXT"
        int category_id FK "nullable, ON DELETE SET NULL"
        boolean is_active "default 1 (soft delete)"
    }

    product_variants {
        int id PK
        int product_id FK "ON DELETE RESTRICT"
        string label "VARCHAR(150) default 'Estándar'"
        string barcode UK "VARCHAR(50) nullable"
        string unit "VARCHAR(10) default 'UN'"
        decimal current_cost "NUMERIC(12,2)"
        decimal margin_percent "NUMERIC(15,4)"
        decimal stock "NUMERIC(12,3) default 0.000"
        decimal min_stock "NUMERIC(12,3) default 0.000"
        boolean is_active "default 1 (soft delete)"
    }

    price_history {
        int id PK
        int variant_id FK "ON DELETE RESTRICT"
        decimal old_cost "NUMERIC(12,2)"
        decimal new_cost "NUMERIC(12,2)"
        datetime updated_at
    }

    stock_movements {
        int id PK
        int variant_id FK "ON DELETE RESTRICT"
        enum movement_type "SALE | SALE_CANCEL | RESTOCK | ADJUSTMENT"
        decimal quantity_delta "NUMERIC(12,3) (+ o -)"
        string note "VARCHAR(250) nullable"
        datetime created_at
    }

    payment_methods {
        int id PK
        string code UK "VARCHAR(30) CASH | DEBIT | TRANSFER..."
        string name "VARCHAR(80)"
        boolean is_active "default 1"
    }

    cash_closes {
        int id PK
        int user_id FK "usuario que abre/opera la caja"
        datetime opened_at
        datetime closed_at "nullable"
        decimal opening_amount "NUMERIC(12,2)"
        decimal closing_amount "nullable"
        decimal gross_profit_estimate "nullable"
        decimal total_cost_estimate "nullable"
    }

    cash_movements {
        int id PK
        int cash_close_id FK "ON DELETE RESTRICT"
        decimal amount "NUMERIC(12,2)"
        string description "VARCHAR(250)"
        datetime created_at
    }

    sales {
        char id PK "CHAR(36) UUID"
        int cash_close_id FK "ON DELETE RESTRICT"
        datetime timestamp
        decimal total_amount "NUMERIC(12,2) snapshot"
        boolean is_cancelled "default 0"
        datetime cancelled_at "nullable"
    }

    sale_payments {
        int id PK
        char sale_id FK "CHAR(36) ON DELETE RESTRICT"
        int payment_method_id FK "ON DELETE RESTRICT"
        decimal amount "NUMERIC(12,2)"
    }

    sale_items {
        int id PK
        char sale_id FK "CHAR(36) ON DELETE RESTRICT"
        int variant_id FK "ON DELETE RESTRICT"
        decimal quantity "NUMERIC(12,3)"
        decimal price_at_sale "NUMERIC(12,2) inmutable"
        decimal cost_at_sale "NUMERIC(12,2) inmutable"
    }

    categories |o--o{ products : "clasifica"
    products ||--|{ product_variants : "tiene presentaciones"
    product_variants ||--o{ price_history : "registra cambios de costo"
    product_variants ||--o{ stock_movements : "registra movimientos"
    product_variants ||--o{ sale_items : "se vende en"
    users ||--o{ cash_closes : "abre y opera"
    cash_closes ||--o{ sales : "agrupa"
    cash_closes ||--o{ cash_movements : "registra"
    sales ||--|{ sale_items : "contiene"
    sales ||--|{ sale_payments : "se cobra con"
    payment_methods ||--o{ sale_payments : "aplica en"
