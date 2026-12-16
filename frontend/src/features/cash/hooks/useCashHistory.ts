/**
 * Consultas del historial de caja (estado local de la vista de administración):
 * listado por rango de fechas y movimientos manuales de una caja.
 */

import { useCallback, useEffect, useRef, useState } from 'react'
import { ApiError } from '../../../shared/lib/httpClient'
import { cashService } from '../services/cashService'
import type { CashHistoryItem, CashMovement } from '../types'

type LoadStatus = 'loading' | 'ready' | 'error'

function errorMessage(err: unknown, fallback: string): string {
  return err instanceof ApiError ? err.message : fallback
}

/** Cajas del rango consultado. `search` descarta respuestas de consultas anteriores. */
export function useCashHistory() {
  const [closes, setCloses] = useState<CashHistoryItem[]>([])
  const [status, setStatus] = useState<LoadStatus>('loading')
  const [error, setError] = useState('')
  const lastRequest = useRef(0)

  const search = useCallback(async (start: string, end: string) => {
    const requestId = ++lastRequest.current
    setStatus('loading')
    setError('')
    try {
      const result = await cashService.history(start, end)
      if (requestId !== lastRequest.current) return
      setCloses(result)
      setStatus('ready')
    } catch (err) {
      if (requestId !== lastRequest.current) return
      setCloses([])
      setError(errorMessage(err, 'No se pudo cargar el historial de caja.'))
      setStatus('error')
    }
  }, [])

  return { closes, status, error, search }
}

/** Movimientos manuales de una caja, cargados al montar o al cambiar de caja. */
export function useCashMovements(cashCloseId: number) {
  const [movements, setMovements] = useState<CashMovement[]>([])
  const [status, setStatus] = useState<LoadStatus>('loading')
  const [error, setError] = useState('')

  useEffect(() => {
    let cancelled = false
    setStatus('loading')
    setError('')
    cashService
      .movements(cashCloseId)
      .then((result) => {
        if (cancelled) return
        setMovements(result)
        setStatus('ready')
      })
      .catch((err: unknown) => {
        if (cancelled) return
        setMovements([])
        setError(errorMessage(err, 'No se pudieron cargar los movimientos.'))
        setStatus('error')
      })
    return () => {
      cancelled = true
    }
  }, [cashCloseId])

  return { movements, status, error }
}
