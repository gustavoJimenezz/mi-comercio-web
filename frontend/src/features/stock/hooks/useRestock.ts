/**
 * Reposición rápida: guarda la variante elegida en el buscador, suma la cantidad con `RESTOCK`
 * y guarda en memoria las reposiciones de la sesión.
 */

import { useCallback, useState } from 'react'
import { parseScaled, toDecimalString } from '../../../shared/lib/decimal'
import { ApiError } from '../../../shared/lib/httpClient'
import { stockService } from '../services/stockService'
import type { RestockRecord, VariantResponse } from '../types'

const QUANTITY_SCALE = 3

/** Mensaje del backend (`detail`) o el texto por defecto. */
function errorMessage(err: unknown, fallback: string): string {
  return err instanceof ApiError ? err.message : fallback
}

/** Stock (texto con 3 decimales, puede ser negativo) + milésimas → texto con 3 decimales. */
export function addToStock(stock: string, quantityMilli: number): string | null {
  const value = stock.trim()
  const negative = value.startsWith('-')
  const milli = parseScaled(negative ? value.slice(1) : value, QUANTITY_SCALE)
  if (milli === null) return null
  return toDecimalString((negative ? -milli : milli) + quantityMilli, QUANTITY_SCALE)
}

export function useRestock() {
  const [variant, setVariant] = useState<VariantResponse | null>(null)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [lastRecord, setLastRecord] = useState<RestockRecord | null>(null)
  const [records, setRecords] = useState<RestockRecord[]>([])

  /** Elige la variante a reponer (desde el buscador) y limpia los mensajes previos. */
  const select = useCallback((found: VariantResponse) => {
    setVariant(found)
    setError('')
    setLastRecord(null)
  }, [])

  /** Suma `quantityMilli` (> 0) a la variante elegida. Devuelve `true` si se registró. */
  const restock = useCallback(
    async (quantityMilli: number): Promise<boolean> => {
      if (!variant || saving || quantityMilli <= 0) return false
      setSaving(true)
      setError('')
      try {
        const quantity = toDecimalString(quantityMilli, QUANTITY_SCALE)
        const movement = await stockService.restock(variant.variant_id, quantity)
        const record: RestockRecord = {
          movementId: movement.id,
          displayName: variant.display_name,
          barcode: variant.barcode,
          unit: variant.unit,
          quantity,
          newStock: addToStock(variant.stock, quantityMilli) ?? variant.stock,
          createdAt: movement.created_at,
        }
        setRecords((prev) => [record, ...prev])
        setLastRecord(record)
        setVariant(null)
        return true
      } catch (err) {
        setError(errorMessage(err, 'No se pudo reponer el stock.'))
        return false
      } finally {
        setSaving(false)
      }
    },
    [variant, saving],
  )

  /** Descarta la variante elegida y el mensaje de error. */
  const clear = useCallback(() => {
    setVariant(null)
    setError('')
  }, [])

  return { variant, saving, error, lastRecord, records, select, restock, clear }
}
