/** Llamadas HTTP de la importación masiva: `/api/import` y las categorías para validar el mapeo. */

import { httpClient } from '../../../shared/lib/httpClient'
import type { Category } from '../../catalog'
import type { ColumnMapping, ImportPreviewResponse, ImportStartResponse, ImportStatusResponse } from '../types'

/** Valor que el backend interpreta como columna no asignada. */
const UNASSIGNED = '(sin asignar)'

export const importService = {
  /** Columnas y primeras filas del archivo, sin importar nada (admin). */
  preview: (file: File) => {
    const form = new FormData()
    form.append('file', file)
    return httpClient.postForm<ImportPreviewResponse>('/import/preview', form)
  },

  /** Inicia la importación en segundo plano (admin). 409 si ya hay una en curso. */
  start: (file: File, mapping: ColumnMapping, globalMargin: string) => {
    const form = new FormData()
    form.append('file', file)
    const payload = Object.fromEntries(
      Object.entries(mapping).map(([field, column]) => [field, column || UNASSIGNED]),
    )
    form.append('column_mapping', JSON.stringify(payload))
    if (globalMargin.trim()) form.append('global_margin', globalMargin.trim().replace(',', '.'))
    return httpClient.postForm<ImportStartResponse>('/import', form)
  },

  /** Estado de la importación en curso o de la última (admin). */
  status: () => httpClient.get<ImportStatusResponse>('/import/status'),

  /** Categorías activas, para avisar qué departamentos del archivo no existen. */
  listCategories: () => httpClient.get<Category[]>('/categories'),
}
