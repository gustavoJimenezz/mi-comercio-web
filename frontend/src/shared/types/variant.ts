/**
 * Tipos de variante compartidos entre features, derivados de `backend/docs/architecture/API-CONTRACT.md`.
 * Montos y cantidades viajan como `string`.
 */

/** Variante tal como la usa el POS (`VariantResponse`): búsqueda, venta y reposición de stock. */
export interface VariantResponse {
  variant_id: number
  product_id: number
  product_name: string
  /** Nombre del producto, más " — label" si la variante no es "Estándar". */
  display_name: string
  label: string
  barcode: string | null
  /** `UN`, `KG`, `LT`, … */
  unit: string
  /** Precio de venta por unidad de medida (2 decimales). */
  current_price: string
  /** Stock con 3 decimales. */
  stock: string
  is_low_stock: boolean
  category_id: number | null
  category_name: string | null
}
