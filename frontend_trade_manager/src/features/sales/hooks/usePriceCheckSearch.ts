/**
 * Búsqueda en tiempo real para "Consultar precio": los resultados se actualizan
 * mientras se escribe (debounce corto), sin depender de Enter. Solo consulta:
 * no elige ni agrega variantes al carrito.
 *
 * Las respuestas viejas se descartan con un contador de pedidos.
 */

import { useCallback, useEffect, useRef, useState, type KeyboardEvent } from 'react'
import { useDebounce } from '../../../shared/hooks/useDebounce'
import { ApiError } from '../../../shared/lib/httpClient'
import { catalogService } from '../services/catalogService'
import type { VariantResponse } from '../types'
import type { SearchStatus } from './useProductSearch'

const DEBOUNCE_MS = 200
const MIN_LIVE_QUERY = 2

function errorMessage(err: unknown): string {
  return err instanceof ApiError ? err.message : 'No se pudo buscar el producto.'
}

export function usePriceCheckSearch() {
  const [query, setQuery] = useState('')
  const [results, setResults] = useState<VariantResponse[]>([])
  /** Texto al que corresponden `results`. */
  const [resultsQuery, setResultsQuery] = useState('')
  const [highlighted, setHighlighted] = useState(-1)
  const [status, setStatus] = useState<SearchStatus>('idle')
  const [error, setError] = useState('')

  const requestRef = useRef(0)
  const debouncedQuery = useDebounce(query, DEBOUNCE_MS)

  useEffect(() => {
    if (debouncedQuery !== query) return
    const term = debouncedQuery.trim()
    if (term.length < MIN_LIVE_QUERY) {
      requestRef.current += 1
      setResults([])
      setResultsQuery('')
      setHighlighted(-1)
      setStatus('idle')
      setError('')
      return
    }
    const requestId = ++requestRef.current
    setStatus('loading')
    setError('')
    catalogService
      .search(term)
      .then((found) => {
        if (requestId !== requestRef.current) return
        setResults(found)
        setResultsQuery(term)
        setHighlighted(found.length > 0 ? 0 : -1)
        setStatus('ready')
      })
      .catch((err: unknown) => {
        if (requestId !== requestRef.current) return
        setStatus('error')
        setError(errorMessage(err))
      })
  }, [debouncedQuery, query])

  const handleKeyDown = useCallback(
    (e: KeyboardEvent<HTMLInputElement>) => {
      if (results.length === 0) return
      if (e.key === 'ArrowDown') {
        e.preventDefault()
        setHighlighted((h) => Math.min(h + 1, results.length - 1))
      } else if (e.key === 'ArrowUp') {
        e.preventDefault()
        setHighlighted((h) => Math.max(h - 1, 0))
      }
    },
    [results.length],
  )

  return {
    query,
    setQuery,
    results,
    resultsQuery,
    highlighted,
    setHighlighted,
    status,
    error,
    handleKeyDown,
  }
}
