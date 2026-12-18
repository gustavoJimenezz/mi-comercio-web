/**
 * Tipos del catálogo de administración, derivados de `backend/docs/architecture/API-CONTRACT.md` §6, §7 (ajuste de stock), §8 y §11 (categorías).
 * Montos y cantidades viajan como `string` (nunca `number`).
 */

/** Categoría (`GET /api/categories`). */
export interface Category {
  id: number
  name: string
  is_active: boolean
}

/** Fila omitida en la importación de categorías. */
export interface CategoryImportSkipped {
  row_number: number
  name: string
  reason: string
}

/** Respuesta de `POST /api/import/categories`. */
export interface CategoryImportResult {
  /** Columna del archivo de la que se leyeron los nombres. */
  column: string
  created: number
  reactivated: number
  unchanged: number
  skipped: CategoryImportSkipped[]
}

/** Variante con datos de administración (`VariantAdminResponse`). */
export interface VariantAdmin {
  id: number
  product_id: number
  label: string
  barcode: string | null
  unit: string
  /** 2 decimales. */
  current_cost: string
  /** 2 decimales. */
  current_price: string
  /** 4 decimales. */
  margin_percent: string
  /** 3 decimales. */
  stock: string
  /** 3 decimales. */
  min_stock: string
  is_low_stock: boolean
  is_active: boolean
}

/** Producto con todas sus variantes, incluidas las dadas de baja (`ProductResponse`). */
export interface Product {
  id: number
  name: string
  category_id: number | null
  is_active: boolean
  variants: VariantAdmin[]
}

/** Variante en el alta (`POST /api/products` y `POST /api/products/{id}/variants`). */
export interface VariantCreateRequest {
  label: string
  barcode: string | null
  unit: string
  current_cost: string
  /** Se ignora si viene `final_price`. Default del servidor: `"30"`. */
  margin_percent?: string
  /** Si viene, el servidor calcula el margen a partir de él. */
  final_price?: string | null
  min_stock: string
  /** Se registra como movimiento `RESTOCK` ("Stock inicial"). */
  initial_stock: string
}

/** Body de `POST /api/products`. */
export interface ProductCreateRequest {
  name: string
  category_id: number | null
  variants: VariantCreateRequest[]
}

/** Body de `PUT /api/products/{id}`. `clear_category` tiene prioridad sobre `category_id`. */
export interface ProductUpdateRequest {
  name?: string
  category_id?: number | null
  clear_category?: boolean
}

/**
 * Body de `POST /api/variants/{id}/stock-movements` para fijar el stock final (admin).
 * El servidor calcula el delta. La respuesta no se usa.
 */
export interface StockAdjustmentRequest {
  movement_type: 'ADJUSTMENT'
  /** Stock final, `>= 0`, 3 decimales. Solo enteros en unidades discretas. */
  target_stock: string
}

/** Body de `PUT /api/variants/{id}`. El stock no se edita acá: va por `StockAdjustmentRequest`. */
export interface VariantUpdateRequest {
  label?: string
  barcode?: string
  clear_barcode?: boolean
  unit?: string
  current_cost?: string
  margin_percent?: string
  final_price?: string | null
  min_stock?: string
}
