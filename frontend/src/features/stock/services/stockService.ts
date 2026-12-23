/** Llamadas HTTP del feature de stock: movimientos de stock. */

import { httpClient } from '../../../shared/lib/httpClient'
import type { RestockRequest, StockMovementResponse } from '../types'

/** Nota fija de las reposiciones hechas desde la pantalla de reposición rápida. */
export const RESTOCK_NOTE = 'Reposición rápida'

export const stockService = {
  /** Suma `quantity` (3 decimales, > 0) al stock con un movimiento `RESTOCK` (admin). */
  restock: (variantId: number, quantity: string) => {
    const body: RestockRequest = { movement_type: 'RESTOCK', quantity_delta: quantity, note: RESTOCK_NOTE }
    return httpClient.post<StockMovementResponse>(`/variants/${variantId}/stock-movements`, body)
  },
}
