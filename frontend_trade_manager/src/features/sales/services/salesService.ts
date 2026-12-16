/** Llamadas HTTP de `/api/sales`. */

import { httpClient } from '../../../shared/lib/httpClient'
import type { SupervisorAuth } from '../../auth'
import type { SaleCreateRequest, SaleCreatedResponse, SaleHistoryItem } from '../types'

export const salesService = {
  /** Registra la venta en una sola transacción. 409 sin caja abierta; 422 por stock, pagos o cantidades. */
  create: (body: SaleCreateRequest) => httpClient.post<SaleCreatedResponse>('/sales', body),

  /** Ventas del día (`YYYY-MM-DD`) con productos y pagos, de la más reciente a la más antigua. */
  listByDate: (date: string) =>
    httpClient.get<SaleHistoryItem[]>(`/sales?${new URLSearchParams({ date }).toString()}`),

  /**
   * Anula una venta de la caja abierta y repone el stock. 409 si ya está anulada o es de una caja cerrada.
   * Un operador necesita `supervisor` (admin + PIN): 401 PIN incorrecto, 403 falta o no es admin, 429 bloqueado.
   */
  cancel: (saleId: string, supervisor?: SupervisorAuth) =>
    httpClient.post<void>(`/sales/${encodeURIComponent(saleId)}/cancel`, { supervisor: supervisor ?? null }),
}
