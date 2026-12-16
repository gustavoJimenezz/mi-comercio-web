/**
 * Reposición rápida por código de barras: busca la variante, suma la cantidad con `RESTOCK`
 * y guarda en memoria las reposiciones de la sesión.
 */

import { useCallback, useRef, useState } from 'react'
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
  const [looking, setLooking] = useState(false)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [lastRecord, setLastRecord] = useState<RestockRecord | null>(null)
  const [records, setRecords] = useState<RestockRecord[]>([])
  const lastLookup = useRef(0)

  /** Busca el código exacto. Devuelve `true` si encontró la variante. Descarta respuestas viejas. */
  const lookup = useCallback(async (barcode: string): Promise<boolean> => {
    const code = barcode.trim()
    if (!code) return false
    const requestId = ++lastLookup.current
    setLooking(true)
    setError('')
    setLastRecord(null)
    try {
      const found = await stockService.getByBarcode(code)
      if (requestId !== lastLookup.current) return false
      setVariant(found)
      return true
    } catch (err) {
      if (requestId !== lastLookup.current) return false
      setVariant(null)
      const notFound = err instanceof ApiError && err.status === 404
      setError(notFound ? `No hay un producto activo con el código ${code}.` : errorMessage(err, 'No se pudo buscar el código.'))
      return false
    } finally {
      if (requestId === lastLookup.current) setLooking(false)
    }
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
    lastLookup.current++
    setVariant(null)
    setLooking(false)
    setError('')
  }, [])

  return { variant, looking, saving, error, lastRecord, records, lookup, restock, clear }
}
