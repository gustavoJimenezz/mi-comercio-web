/**
 * Orquesta el buscador del POS: búsqueda en vivo con debounce, lector de código
 * de barras (Enter) y navegación del desplegable con teclado.
 *
 * Nunca bloquea el input: las respuestas viejas se descartan con un contador de
 * pedidos, así el escáner no pierde caracteres mientras se espera al servidor.
 */

import { useCallback, useEffect, useRef, useState, type KeyboardEvent } from 'react'
import { useDebounce } from '../../../shared/hooks/useDebounce'
import { ApiError } from '../../../shared/lib/httpClient'
import { catalogService } from '../services/catalogService'
import type { VariantResponse } from '../types'

const DEBOUNCE_MS = 250
const MIN_LIVE_QUERY = 2
const DIGITS_ONLY = /^\d+$/

export type SearchStatus = 'idle' | 'loading' | 'ready' | 'error'

interface UseProductSearchOptions {
  /** Se invoca al elegir una variante (Enter, clic o código exacto del escáner). */
  onSelect?: (variant: VariantResponse) => void
}

function errorMessage(err: unknown): string {
  return err instanceof ApiError ? err.message : 'No se pudo buscar el producto.'
}

export function useProductSearch({ onSelect }: UseProductSearchOptions = {}) {
  const [query, setQuery] = useState('')
  const [results, setResults] = useState<VariantResponse[]>([])
  /** Texto al que corresponden `results` (evita elegir resultados viejos con Enter). */
  const [resultsQuery, setResultsQuery] = useState('')
  const [highlighted, setHighlighted] = useState(-1)
  const [status, setStatus] = useState<SearchStatus>('idle')
  const [error, setError] = useState('')
  const [open, setOpen] = useState(false)

  const inputRef = useRef<HTMLInputElement>(null)
  const requestRef = useRef(0)
  const debouncedQuery = useDebounce(query, DEBOUNCE_MS)

  const reset = useCallback(() => {
    requestRef.current += 1
    setQuery('')
    setResults([])
    setResultsQuery('')
    setHighlighted(-1)
    setStatus('idle')
    setError('')
    setOpen(false)
  }, [])

  const select = useCallback(
    (variant: VariantResponse) => {
      onSelect?.(variant)
      reset()
      inputRef.current?.focus()
    },
    [onSelect, reset],
  )

  /** Busca `term` y muestra los resultados si sigue siendo el pedido vigente. */
  const runSearch = useCallback(async (term: string, requestId: number) => {
    const found = await catalogService.search(term)
    if (requestId !== requestRef.current) return null
    setResults(found)
    setResultsQuery(term)
    setHighlighted(found.length > 0 ? 0 : -1)
    setStatus('ready')
    setOpen(true)
    return found
  }, [])

  // Búsqueda en vivo al dejar de escribir (solo cuando el texto debounced es el actual).
  useEffect(() => {
    if (debouncedQuery !== query) return
    const term = debouncedQuery.trim()
    if (term.length < MIN_LIVE_QUERY) {
      setResults([])
      setResultsQuery('')
      setStatus('idle')
      setOpen(false)
      return
    }
    const requestId = ++requestRef.current
    setStatus('loading')
    setError('')
    runSearch(term, requestId).catch((err: unknown) => {
      if (requestId !== requestRef.current) return
      setStatus('error')
      setError(errorMessage(err))
      setOpen(true)
    })
  }, [debouncedQuery, query, runSearch])

  /**
   * Enter: elige el resaltado si los resultados son del texto actual; si no,
   * busca ya (sin esperar el debounce). Solo dígitos = escáner: primero código exacto.
   */
  const submit = useCallback(async () => {
    const term = query.trim()
    if (!term) return
    if (open && resultsQuery === term && highlighted >= 0 && results[highlighted]) {
      select(results[highlighted])
      return
    }

    const requestId = ++requestRef.current
    setStatus('loading')
    setError('')
    try {
      if (DIGITS_ONLY.test(term)) {
        try {
          const exact = await catalogService.getByBarcode(term)
          if (requestId === requestRef.current) select(exact)
          return
        } catch (err) {
          if (!(err instanceof ApiError && err.status === 404)) throw err
        }
      }
      const found = await runSearch(term, requestId)
      if (found?.length === 1) select(found[0])
    } catch (err) {
      if (requestId !== requestRef.current) return
      setStatus('error')
      setError(errorMessage(err))
      setOpen(true)
    }
  }, [query, open, resultsQuery, highlighted, results, select, runSearch])

  const handleChange = useCallback((value: string) => {
    // Invalida pedidos en curso: sus resultados ya no corresponden al texto.
    requestRef.current += 1
    setQuery(value)
  }, [])

  const handleKeyDown = useCallback(
    (e: KeyboardEvent<HTMLInputElement>) => {
      switch (e.key) {
        case 'ArrowDown':
          if (results.length === 0) return
          e.preventDefault()
          setOpen(true)
          setHighlighted((h) => Math.min(h + 1, results.length - 1))
          break
        case 'ArrowUp':
          if (results.length === 0) return
          e.preventDefault()
          setHighlighted((h) => Math.max(h - 1, 0))
          break
        case 'Enter':
          e.preventDefault()
          void submit()
          break
        case 'Escape':
          e.preventDefault()
          reset()
          break
      }
    },
    [results.length, submit, reset],
  )

  return {
    inputRef,
    query,
    results,
    resultsQuery,
    highlighted,
    status,
    error,
    open,
    setOpen,
    setHighlighted,
    handleChange,
    handleKeyDown,
    select,
  }
}
