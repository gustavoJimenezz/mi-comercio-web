/**
 * Tipos del feature de stock, derivados de `backend/docs/architecture/API-CONTRACT.md` (sección 7).
 * Las cantidades viajan como `string` con hasta 3 decimales.
 */

export type { VariantResponse } from '../../shared/types/variant'

/** Body de `POST /api/variants/{id}/stock-movements` para una reposición. */
export interface RestockRequest {
  movement_type: 'RESTOCK'
  /** Cantidad positiva a sumar. Solo enteros en unidades discretas. */
  quantity_delta: string
  note?: string
}

/** Respuesta 201 de `POST /api/variants/{id}/stock-movements`. */
export interface StockMovementResponse {
  id: number
  variant_id: number
  movement_type: 'SALE' | 'SALE_CANCEL' | 'RESTOCK' | 'ADJUSTMENT'
  quantity_delta: string
  note: string | null
  created_at: string
  /** Usuario que originó el movimiento (`null` si es anterior a la auditoría). */
  user_name: string | null
}

/** Reposición hecha en esta sesión de la pantalla (solo cliente). */
export interface RestockRecord {
  movementId: number
  displayName: string
  barcode: string | null
  unit: string
  /** Cantidad sumada (3 decimales). */
  quantity: string
  /** Stock resultante (3 decimales). */
  newStock: string
  createdAt: string
}
