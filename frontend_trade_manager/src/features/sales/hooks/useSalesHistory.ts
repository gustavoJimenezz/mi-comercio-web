/**
 * Historial de ventas de un día (estado local de la vista de administración) y anulación.
 * Tras anular se refresca el estado de caja, para que el cierre ya no cuente la venta.
 */

import { useCallback, useRef, useState } from 'react'
import type { SupervisorAuth } from '../../auth'
import { useCashStore } from '../../cash'
import { ApiError } from '../../../shared/lib/httpClient'
import { salesService } from '../services/salesService'
import type { SaleHistoryItem } from '../types'

type LoadStatus = 'loading' | 'ready' | 'error'

/** Mensaje del backend (`detail`) o el texto por defecto. */
export function salesErrorMessage(err: unknown, fallback: string): string {
  return err instanceof ApiError ? err.message : fallback
}

export function useSalesHistory() {
  const [sales, setSales] = useState<SaleHistoryItem[]>([])
  const [status, setStatus] = useState<LoadStatus>('loading')
  const [error, setError] = useState('')
  const lastRequest = useRef(0)
  const currentDate = useRef('')
  const refreshCash = useCashStore((s) => s.refresh)

  /** Carga las ventas del día; descarta respuestas de consultas anteriores. */
  const load = useCallback(async (date: string) => {
    const requestId = ++lastRequest.current
    currentDate.current = date
    setStatus('loading')
    setError('')
    try {
      const result = await salesService.listByDate(date)
      if (requestId !== lastRequest.current) return
      setSales(result)
      setStatus('ready')
    } catch (err) {
      if (requestId !== lastRequest.current) return
      setSales([])
      setError(salesErrorMessage(err, 'No se pudo cargar el historial de ventas.'))
      setStatus('error')
    }
  }, [])

  /** Anula la venta, recarga el día y resincroniza la caja. Propaga `ApiError` si falla. */
  const cancel = useCallback(
    async (saleId: string, supervisor?: SupervisorAuth) => {
      await salesService.cancel(saleId, supervisor)
      await Promise.all([load(currentDate.current), refreshCash()])
    },
    [load, refreshCash],
  )

  return { sales, status, error, load, cancel }
}
