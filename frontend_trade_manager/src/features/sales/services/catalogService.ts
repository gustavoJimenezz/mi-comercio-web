/** Llamadas HTTP de consulta del catálogo para el POS (`/api/products`). */

import { httpClient } from '../../../shared/lib/httpClient'
import type { VariantResponse } from '../types'

export const catalogService = {
  /** Variantes por código, nombre, presentación o categoría (tolerante a errores, máx. 50). */
  search: (query: string) =>
    httpClient.get<VariantResponse[]>(`/products/search?q=${encodeURIComponent(query)}`),

  /** Variante activa con ese código exacto. 404 si no existe. */
  getByBarcode: (barcode: string) =>
    httpClient.get<VariantResponse>(`/products/barcode/${encodeURIComponent(barcode)}`),
}
