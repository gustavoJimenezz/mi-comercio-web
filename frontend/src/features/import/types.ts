/** Tipos de la importación masiva (`backend/docs/architecture/API-CONTRACT.md` §11). */

/** `POST /api/import/preview`: columnas del archivo, primeras 100 filas y total de filas. */
export interface ImportPreviewResponse {
  columns: string[]
  preview: Record<string, string>[]
  total_rows: number
}

/** `POST /api/import` (202). */
export interface ImportStartResponse {
  detail: string
  filename: string
}

export type ImportState = 'idle' | 'running' | 'done' | 'error'

/** Error o advertencia de una fila del archivo. */
export interface ImportRowIssue {
  row_number: number
  barcode: string
  reason: string
}

/** `GET /api/import/status`. */
export interface ImportStatusResponse {
  state: ImportState
  inserted: number
  updated: number
  skipped: number
  error_count: number
  error_message: string | null
  errors: ImportRowIssue[]
  warnings: ImportRowIssue[]
}

/** Campos destino de `column_mapping`. */
export type ImportField =
  | 'barcode'
  | 'name'
  | 'net_cost'
  | 'sale_price'
  | 'margin_percent'
  | 'category'
  | 'stock'
  | 'min_stock'
  | 'unit'
  | 'label'

/** `{campo_destino: columna_del_archivo}`. Vacío = sin asignar. */
export type ColumnMapping = Record<ImportField, string>
