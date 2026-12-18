/**
 * Importación de categorías desde Excel/CSV (`POST /api/import/categories`).
 * Muestra el formato esperado (hoja de ejemplo y planilla modelo `public/plantilla-categorias.xlsx`),
 * permite elegir el archivo y, al terminar, el resumen con las filas omitidas. Esc cierra.
 */

import { useState } from 'react'
import { Modal } from '../../../shared/components/Modal'
import { SpreadsheetSample } from '../../../shared/components/SpreadsheetSample'
import { errorMessage } from '../hooks/useInventory'
import { catalogAdminService } from '../services/catalogAdminService'
import type { CategoryImportResult } from '../types'
import './CategoryImportModal.css'

const TEMPLATE_URL = './plantilla-categorias.xlsx'

/** Filas de ejemplo (iguales a las de la planilla modelo). */
const SAMPLE_ROWS = [['Almacén'], ['Bebidas'], ['Cigarrillos'], ['Golosinas'], ['Lácteos']]

const ACCEPT = '.xlsx,.xls,.csv'

interface CategoryImportModalProps {
  /** Se llama tras una importación exitosa, para recargar la lista. */
  onImported: () => void
  onClose: () => void
}

export function CategoryImportModal({ onImported, onClose }: CategoryImportModalProps) {
  const [file, setFile] = useState<File | null>(null)
  const [importing, setImporting] = useState(false)
  const [error, setError] = useState('')
  const [result, setResult] = useState<CategoryImportResult | null>(null)

  const runImport = async () => {
    if (!file || importing) return
    setError('')
    setImporting(true)
    try {
      const response = await catalogAdminService.importCategories(file)
      setResult(response)
      onImported()
    } catch (err) {
      setError(errorMessage(err, 'No se pudo importar el archivo.'))
    } finally {
      setImporting(false)
    }
  }

  return (
    <Modal title="Importar categorías" size="md" onClose={onClose}>
      {result ? (
        <ImportSummary result={result} />
      ) : (
        <div className="category-import">
          <div className="category-import-format">
            <div className="category-import-sheet">
              <SpreadsheetSample
                columns={[{ header: 'Categoría' }]}
                rows={SAMPLE_ROWS}
                sheetName="Categorías"
                label="Ejemplo de planilla de Excel con una columna Categoría y un nombre por fila"
              />
            </div>
            <div className="category-import-help">
              <h3 className="category-import-subtitle">Formato del archivo</h3>
              <ul className="category-import-rules">
                <li>
                  Fila 1: el encabezado <strong>Categoría</strong> (también vale «Departamento», «Rubro» o «Nombre»).
                </li>
                <li>Desde la fila 2: una categoría por fila.</li>
                <li>
                  Si no hay columna con esos nombres, se usa la primera. Las demás columnas y las filas vacías se
                  ignoran: sirve también la planilla de productos.
                </li>
                <li>Las que ya existen no se duplican (no importan mayúsculas ni acentos); las dadas de baja se reactivan.</li>
                <li>Formatos: XLSX, XLS o CSV (UTF-8).</li>
              </ul>
              <a className="btn btn-secondary btn-sm category-import-template" href={TEMPLATE_URL} download>
                Descargar planilla modelo
              </a>
            </div>
          </div>

          <label className="form-label" htmlFor="category-import-file">
            Archivo
          </label>
          <input
            id="category-import-file"
            className="input"
            type="file"
            accept={ACCEPT}
            autoFocus
            onChange={(e) => {
              setError('')
              setFile(e.target.files?.[0] ?? null)
            }}
          />

          {error && (
            <div className="msg msg-error" role="alert">
              {error}
            </div>
          )}
        </div>
      )}

      <div className="inventory-modal-actions">
        {result ? (
          <button type="button" className="btn btn-primary" autoFocus onClick={onClose}>
            Cerrar
          </button>
        ) : (
          <>
            <button type="button" className="btn btn-secondary" onClick={onClose}>
              Cancelar
            </button>
            <button type="button" className="btn btn-primary" disabled={!file || importing} onClick={() => void runImport()}>
              {importing ? 'Importando…' : 'Importar'}
            </button>
          </>
        )}
      </div>
    </Modal>
  )
}

/** Resumen de la importación y tabla de filas omitidas. */
function ImportSummary({ result }: { result: CategoryImportResult }) {
  const stats = [
    { label: 'Nuevas', value: result.created },
    { label: 'Reactivadas', value: result.reactivated },
    { label: 'Ya existían', value: result.unchanged },
    { label: 'Omitidas', value: result.skipped.length },
  ]

  return (
    <div className="category-import">
      <div className="msg msg-success" role="status">
        Importación terminada. Se leyó la columna «{result.column}».
      </div>
      <div className="category-import-stats">
        {stats.map((s) => (
          <div key={s.label} className="category-import-stat">
            <span className="category-import-stat-value">{s.value}</span>
            <span className="category-import-stat-label">{s.label}</span>
          </div>
        ))}
      </div>
      {result.skipped.length > 0 && (
        <table className="table">
          <thead>
            <tr>
              <th className="text-right">Fila</th>
              <th>Nombre</th>
              <th>Motivo</th>
            </tr>
          </thead>
          <tbody>
            {result.skipped.map((s) => (
              <tr key={s.row_number}>
                <td className="text-right inventory-muted">{s.row_number}</td>
                <td>{s.name}</td>
                <td className="inventory-muted">{s.reason}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  )
}
