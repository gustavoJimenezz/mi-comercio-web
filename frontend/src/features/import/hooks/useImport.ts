/**
 * Flujo de importación: archivo → vista previa con mapeo → importación en segundo plano → resultado.
 * Mientras el servidor procesa, consulta el estado cada segundo sin bloquear la UI.
 */

import { useCallback, useEffect, useRef, useState } from 'react'
import { ApiError } from '../../../shared/lib/httpClient'
import { autoMap, emptyMapping } from '../lib/autoMapping'
import { importService } from '../services/importService'
import type { ColumnMapping, ImportField, ImportPreviewResponse, ImportStatusResponse } from '../types'

export type ImportStep = 'idle' | 'preview' | 'running' | 'done'

const POLL_MS = 1000
const DEFAULT_MARGIN = '30'

function errorMessage(err: unknown, fallback: string): string {
  return err instanceof ApiError ? err.message : fallback
}

export function useImport() {
  const [step, setStep] = useState<ImportStep>('idle')
  const [file, setFile] = useState<File | null>(null)
  const [preview, setPreview] = useState<ImportPreviewResponse | null>(null)
  const [mapping, setMapping] = useState<ColumnMapping>(emptyMapping)
  const [globalMargin, setGlobalMargin] = useState(DEFAULT_MARGIN)
  const [categories, setCategories] = useState<string[]>([])
  const [status, setStatus] = useState<ImportStatusResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const timer = useRef<number | undefined>(undefined)
  const mounted = useRef(true)

  const stopPolling = useCallback(() => {
    window.clearTimeout(timer.current)
    timer.current = undefined
  }, [])

  /** Consulta el estado hasta que deja de estar `running`. */
  const poll = useCallback(async () => {
    try {
      const current = await importService.status()
      if (!mounted.current) return
      setStatus(current)
      if (current.state === 'running') {
        setStep('running')
        timer.current = window.setTimeout(() => void poll(), POLL_MS)
      } else {
        setStep('done')
      }
    } catch (err) {
      if (!mounted.current) return
      setError(errorMessage(err, 'No se pudo consultar el estado de la importación.'))
      // Un corte transitorio no debe abandonar la importación: se reintenta.
      timer.current = window.setTimeout(() => void poll(), POLL_MS * 3)
    }
  }, [])

  // Si al entrar ya hay una importación en curso (otra pestaña o navegación), se retoma.
  useEffect(() => {
    mounted.current = true
    importService
      .status()
      .then((current) => {
        if (mounted.current && current.state === 'running') {
          setStatus(current)
          setStep('running')
          void poll()
        }
      })
      .catch(() => undefined)
    return () => {
      mounted.current = false
      stopPolling()
    }
  }, [poll, stopPolling])

  const selectFile = useCallback(async (selected: File) => {
    setLoading(true)
    setError('')
    try {
      const [data, cats] = await Promise.all([
        importService.preview(selected),
        importService.listCategories().catch(() => []),
      ])
      setFile(selected)
      setPreview(data)
      setMapping(autoMap(data.columns))
      setCategories(cats.map((c) => c.name))
      setStep('preview')
    } catch (err) {
      setError(errorMessage(err, 'No se pudo leer el archivo.'))
    } finally {
      setLoading(false)
    }
  }, [])

  const setField = useCallback((field: ImportField, column: string) => {
    setMapping((prev) => ({ ...prev, [field]: column }))
  }, [])

  const start = useCallback(async () => {
    if (!file) return
    setLoading(true)
    setError('')
    try {
      await importService.start(file, mapping, globalMargin)
      setStatus(null)
      setStep('running')
      void poll()
    } catch (err) {
      setError(errorMessage(err, 'No se pudo iniciar la importación.'))
    } finally {
      setLoading(false)
    }
  }, [file, mapping, globalMargin, poll])

  const reset = useCallback(() => {
    stopPolling()
    setStep('idle')
    setFile(null)
    setPreview(null)
    setMapping(emptyMapping())
    setGlobalMargin(DEFAULT_MARGIN)
    setStatus(null)
    setError('')
  }, [stopPolling])

  return {
    step,
    file,
    preview,
    mapping,
    globalMargin,
    categories,
    status,
    loading,
    error,
    selectFile,
    setField,
    setGlobalMargin,
    start,
    reset,
  }
}
