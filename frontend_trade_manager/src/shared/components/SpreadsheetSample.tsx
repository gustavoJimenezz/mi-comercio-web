/**
 * Hoja de cálculo de ejemplo con aspecto de Excel (encabezados de columna A, B, C…, números de fila,
 * encabezados en la fila 1 y pestaña de hoja). Se usa para mostrar el formato esperado de un archivo.
 */

import './SpreadsheetSample.css'

export interface SpreadsheetColumn {
  header: string
  /** Alinea a la derecha (números). */
  numeric?: boolean
  /** Fuente monoespaciada (códigos). */
  code?: boolean
}

interface SpreadsheetSampleProps {
  columns: SpreadsheetColumn[]
  rows: string[][]
  sheetName: string
  /** Descripción accesible de la imagen. */
  label: string
}

/** Letra de columna de Excel (0 → A). */
const columnLetter = (index: number) => String.fromCharCode(65 + index)

export function SpreadsheetSample({ columns, rows, sheetName, label }: SpreadsheetSampleProps) {
  return (
    <div className="xls" role="img" aria-label={label}>
      <table className="xls-grid">
        <thead>
          <tr>
            <th className="xls-corner" />
            {columns.map((_, i) => (
              <th key={i} className="xls-col">
                {columnLetter(i)}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          <tr>
            <th className="xls-row">1</th>
            {columns.map((col, i) => (
              <td key={col.header} className={`xls-header${i === 0 ? ' xls-active' : ''}`}>
                {col.header}
              </td>
            ))}
          </tr>
          {rows.map((row, r) => (
            <tr key={r}>
              <th className="xls-row">{r + 2}</th>
              {row.map((value, c) => (
                <td
                  key={c}
                  className={`xls-cell${columns[c]?.numeric ? ' xls-num' : ''}${columns[c]?.code ? ' xls-code' : ''}`}
                >
                  {value}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      <div className="xls-tabs">
        <span className="xls-tab">{sheetName}</span>
      </div>
    </div>
  )
}
