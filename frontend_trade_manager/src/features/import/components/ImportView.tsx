/**
 * Admin › Importar lista de precios (CSV, XLSX o XLS).
 *
 * 1. Se elige el archivo (con una guía del formato y planilla modelo) y el servidor devuelve
 *    columnas y primeras filas.
 * 2. Las columnas se asignan solas por nombre (se pueden corregir) y se ve una vista previa.
 * 3. Enter importa en segundo plano; al terminar se muestran totales, errores y advertencias.
 * Esc vuelve al inicio desde la vista previa o el resultado.
 */

import { useEffect, useMemo, useRef, type ChangeEvent } from 'react'
import { IMPORT_FIELDS } from '../lib/autoMapping'
import { useImport } from '../hooks/useImport'
import { FormatGuide } from './FormatGuide'
import type { ImportRowIssue } from '../types'
import './ImportView.css'

const PREVIEW_ROWS = 10
const MARGIN_PATTERN = /^\d{1,4}([.,]\d{1,2})?$/

export function ImportView() {
  const imp = useImport()
  const { step, preview, mapping, globalMargin, categories, status, loading, error } = imp
  const fileRef = useRef<HTMLInputElement>(null)

  const missingRequired = IMPORT_FIELDS.filter((f) => f.required && !mapping[f.field])
  const marginValid = globalMargin.trim() === '' || MARGIN_PATTERN.test(globalMargin.trim())
  const canImport = step === 'preview' && missingRequired.length === 0 && marginValid && !loading
  const mappedFields = IMPORT_FIELDS.filter((f) => mapping[f.field])

  /** Valores de la columna de categoría (en la vista previa) que no existen como categoría activa. */
  const unknownCategories = useMemo(() => {
    const column = mapping.category
    if (!preview || !column) return []
    const known = new Set(categories.map((c) => c.trim().toLowerCase()))
    const values = new Set(
      preview.preview.map((row) => (row[column] ?? '').trim()).filter((v) => v !== ''),
    )
    return [...values].filter((v) => !known.has(v.toLowerCase())).sort()
  }, [preview, mapping.category, categories])

  useEffect(() => {
    if (step === 'idle') fileRef.current?.focus()
  }, [step])

  // Enter importa desde la vista previa; Esc vuelve al inicio.
  const { start, reset } = imp
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement | null)?.tagName
      if (e.key === 'Escape' && (step === 'preview' || step === 'done')) {
        e.preventDefault()
        reset()
      } else if (e.key === 'Enter' && canImport && tag !== 'SELECT' && tag !== 'BUTTON') {
        e.preventDefault()
        void start()
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [step, canImport, start, reset])

  const handleFile = (e: ChangeEvent<HTMLInputElement>) => {
    const selected = e.target.files?.[0]
    e.target.value = ''
    if (selected) void imp.selectFile(selected)
  }

  return (
    <section className="import">
      <header className="import-header">
        <h2 className="import-title">Importar lista de precios</h2>
        {imp.file && step !== 'idle' && <span className="import-file">{imp.file.name}</span>}
      </header>

      {error && (
        <div className="msg msg-error" role="alert">
          {error}
        </div>
      )}

      {step === 'idle' && (
        <>
          <div className="card import-panel">
            <p className="import-intro">
              Cargá o actualizá muchos productos de una vez desde una planilla de Excel o un CSV (por ejemplo, la
              lista de un proveedor). Antes de importar vas a ver una vista previa y podés corregir qué columna es
              cada dato.
            </p>
            <label className="form-label" htmlFor="import-file">
              Archivo (CSV, XLSX o XLS)
            </label>
            <input
              id="import-file"
              ref={fileRef}
              type="file"
              accept=".csv,.xlsx,.xls"
              className="input"
              disabled={loading}
              onChange={handleFile}
            />
            {loading && <p className="import-hint">Leyendo archivo…</p>}
          </div>
          <div className="card">
            <FormatGuide />
          </div>
        </>
      )}

      {step === 'preview' && preview && (
        <>
          <div className="card import-panel">
            <h3 className="import-subtitle">Columnas</h3>
            <div className="import-mapping">
              {IMPORT_FIELDS.map(({ field, label, required, help }) => (
                <div key={field} className="import-field">
                  <label className="form-label" htmlFor={`map-${field}`}>
                    {label}
                    {required && <span className="import-required"> *</span>}
                  </label>
                  <select
                    id={`map-${field}`}
                    className={`input${required && !mapping[field] ? ' import-missing' : ''}`}
                    value={mapping[field]}
                    onChange={(e) => imp.setField(field, e.target.value)}
                  >
                    <option value="">(sin asignar)</option>
                    {preview.columns.map((c) => (
                      <option key={c} value={c}>
                        {c}
                      </option>
                    ))}
                  </select>
                  {help && <span className="import-hint">{help}</span>}
                </div>
              ))}
              <div className="import-field">
                <label className="form-label" htmlFor="import-margin">
                  Margen por defecto %
                </label>
                <input
                  id="import-margin"
                  type="text"
                  inputMode="decimal"
                  className={`input${marginValid ? '' : ' import-missing'}`}
                  value={globalMargin}
                  onChange={(e) => imp.setGlobalMargin(e.target.value)}
                />
                <span className="import-hint">Para filas sin precio de venta, o con precio menor al costo.</span>
              </div>
            </div>

            {missingRequired.length > 0 && (
              <div className="msg msg-error">
                Falta asignar: {missingRequired.map((f) => f.label).join(', ')}.
              </div>
            )}
            {unknownCategories.length > 0 && (
              <div className="import-warning">
                Estas categorías no existen y esos productos quedarán sin categoría:{' '}
                <strong>{unknownCategories.join(', ')}</strong>. Podés crearlas antes desde Categorías.
              </div>
            )}

            <div className="import-actions">
              <button type="button" className="btn btn-secondary" onClick={reset}>
                Cancelar (Esc)
              </button>
              <button type="button" className="btn btn-primary" disabled={!canImport} onClick={() => void start()}>
                {loading ? 'Iniciando…' : `Importar ${preview.total_rows} filas (Enter)`}
              </button>
            </div>
          </div>

          <details className="card import-format-details">
            <summary>Ver formato esperado</summary>
            <FormatGuide />
          </details>

          <div className="card import-table-card">
            <h3 className="import-subtitle import-table-title">
              Vista previa ({Math.min(PREVIEW_ROWS, preview.total_rows)} de {preview.total_rows} filas)
            </h3>
            <table className="table">
              <thead>
                <tr>
                  {mappedFields.map((f) => (
                    <th key={f.field}>{f.label}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {preview.preview.slice(0, PREVIEW_ROWS).map((row, i) => (
                  <tr key={i}>
                    {mappedFields.map((f) => (
                      <td key={f.field}>{row[mapping[f.field]] || <span className="import-muted">—</span>}</td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}

      {step === 'running' && (
        <div className="card import-panel">
          <p className="import-running">Importando… No cierres esta pantalla hasta que termine.</p>
        </div>
      )}

      {step === 'done' && status && (
        <>
          {status.state === 'error' ? (
            <div className="msg msg-error" role="alert">
              La importación falló y no se aplicó ningún cambio: {status.error_message}
            </div>
          ) : (
            <>
              {status.error_message && <div className="import-warning">{status.error_message}</div>}
              <div className="import-totals">
                <Total label="Nuevos" value={status.inserted} tone="success" />
                <Total label="Actualizados" value={status.updated} tone="primary" />
                <Total label="Sin cambios" value={status.skipped} tone="muted" />
                <Total label="Con error" value={status.error_count} tone={status.error_count ? 'danger' : 'muted'} />
              </div>
            </>
          )}
          <IssuesTable title="Errores (filas no importadas)" issues={status.errors} total={status.error_count} tone="danger" />
          <IssuesTable title="Advertencias (filas importadas)" issues={status.warnings} tone="warning" />
          <div className="import-actions">
            <button type="button" className="btn btn-primary" onClick={reset}>
              Importar otro archivo (Esc)
            </button>
          </div>
        </>
      )}
    </section>
  )
}

function Total({ label, value, tone }: { label: string; value: number; tone: string }) {
  return (
    <div className={`card import-total import-total-${tone}`}>
      <span className="import-total-label">{label}</span>
      <span className="import-total-value">{value}</span>
    </div>
  )
}

function IssuesTable({
  title,
  issues,
  total,
  tone,
}: {
  title: string
  issues: ImportRowIssue[]
  total?: number
  tone: 'danger' | 'warning'
}) {
  if (issues.length === 0) return null
  const hidden = (total ?? issues.length) - issues.length
  return (
    <div className="card import-table-card">
      <h3 className={`import-subtitle import-table-title import-tone-${tone}`}>
        {title}: {total ?? issues.length}
      </h3>
      <table className="table">
        <thead>
          <tr>
            <th className="text-right">Fila</th>
            <th>Código</th>
            <th>Motivo</th>
          </tr>
        </thead>
        <tbody>
          {issues.map((issue, i) => (
            <tr key={`${issue.row_number}-${i}`}>
              <td className="text-right import-mono">{issue.row_number}</td>
              <td className="import-mono">{issue.barcode || '—'}</td>
              <td>{issue.reason}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {hidden > 0 && <p className="import-hint import-table-title">Y {hidden} más.</p>}
    </div>
  )
}
