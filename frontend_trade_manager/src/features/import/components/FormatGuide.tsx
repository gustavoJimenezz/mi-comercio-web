/**
 * Guía del formato de la planilla a importar: hoja de ejemplo con aspecto de Excel,
 * qué significa cada columna, reglas generales y descarga de la planilla modelo
 * (`public/plantilla-importacion.xlsx`, mismos datos que el ejemplo).
 */

import './FormatGuide.css'

const TEMPLATE_URL = '/plantilla-importacion.xlsx'

/** Columnas de la planilla modelo, con su alineación en la hoja de ejemplo. */
const SHEET_COLUMNS: { header: string; numeric?: boolean }[] = [
  { header: 'Código de Barras' },
  { header: 'Descripción' },
  { header: 'Precio Costo', numeric: true },
  { header: 'Precio Venta', numeric: true },
  { header: 'Existencia', numeric: true },
  { header: 'Inv. Minimo', numeric: true },
  { header: 'Departamento' },
  { header: 'Unidad' },
]

/** Filas de ejemplo (iguales a las de la planilla modelo). */
const SHEET_ROWS: string[][] = [
  ['7790895643835', 'Ades Manzana 1L', '2.375,00', '3.400,00', '5', '3', 'bebidas', 'UN'],
  ['77983343', 'Marlboro box 10u', '3.255,00', '4.650,00', '12', '3', 'cigarrillos', 'UN'],
  ['7790710334535', 'Yerba CBSé 500g', '1.517,00', '2.170,00', '9', '3', 'despensa', 'UN'],
  ['2000001', 'Queso cremoso', '9.800,00', '14.000,00', '2,5', '1', 'fiambrería', 'KG'],
]

interface ColumnHelp {
  name: string
  required: boolean
  accepts: string
  empty: string
}

const COLUMN_HELP: ColumnHelp[] = [
  {
    name: 'Código de Barras',
    required: true,
    accepts: 'EAN-13, EAN-8 o un código interno. Identifica al producto: si ya existe se actualiza, si no se crea.',
    empty: 'La fila no se importa.',
  },
  {
    name: 'Descripción',
    required: true,
    accepts: 'Nombre del producto. Solo se usa al crear productos nuevos.',
    empty: 'La fila no se importa.',
  },
  {
    name: 'Precio Costo',
    required: true,
    accepts: 'Número mayor a 0, sin «$». Vale 1250.50 o 1.250,50.',
    empty: 'La fila no se importa (también si es 0).',
  },
  {
    name: 'Precio Venta',
    required: false,
    accepts: 'Precio final al público. Con él se calcula el margen y el precio queda exacto.',
    empty: 'Se usa el margen por defecto y se avisa. Igual si es menor al costo.',
  },
  {
    name: 'Existencia',
    required: false,
    accepts: 'Stock final que tiene que quedar (no lo que se suma). Decimales solo en unidades por peso o medida.',
    empty: 'El stock no se modifica (en productos nuevos queda en 0).',
  },
  {
    name: 'Inv. Minimo',
    required: false,
    accepts: 'Stock mínimo: por debajo, el producto aparece como stock bajo.',
    empty: 'No se modifica.',
  },
  {
    name: 'Departamento',
    required: false,
    accepts: 'Nombre de una categoría que ya exista (sin importar mayúsculas).',
    empty: 'Sin categoría. Si no existe, el producto también queda sin categoría.',
  },
  {
    name: 'Unidad',
    required: false,
    accepts: 'UN, KG, GR, LT, ML, MT, CM o M2. Solo se aplica a productos nuevos.',
    empty: 'UN (unidad).',
  },
]

/** Letra de columna de Excel (0 → A). */
const columnLetter = (index: number) => String.fromCharCode(65 + index)

export function FormatGuide() {
  return (
    <div className="format-guide">
      <div className="format-guide-head">
        <div>
          <h3 className="format-guide-title">Formato de la planilla</h3>
          <p className="format-guide-text">
            Una hoja con los encabezados en la fila 1 y un producto por fila, como en este ejemplo:
          </p>
        </div>
        <a className="btn btn-secondary" href={TEMPLATE_URL} download>
          Descargar planilla modelo
        </a>
      </div>

      <div className="xls" role="img" aria-label="Ejemplo de planilla de Excel con el formato esperado">
        <table className="xls-grid">
          <thead>
            <tr>
              <th className="xls-corner" />
              {SHEET_COLUMNS.map((_, i) => (
                <th key={i} className="xls-col">
                  {columnLetter(i)}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            <tr>
              <th className="xls-row">1</th>
              {SHEET_COLUMNS.map((col, i) => (
                <td key={col.header} className={`xls-header${i === 0 ? ' xls-active' : ''}`}>
                  {col.header}
                </td>
              ))}
            </tr>
            {SHEET_ROWS.map((row, r) => (
              <tr key={row[0]}>
                <th className="xls-row">{r + 2}</th>
                {row.map((value, c) => (
                  <td
                    key={c}
                    className={`xls-cell${SHEET_COLUMNS[c].numeric ? ' xls-num' : ''}${c === 0 ? ' xls-code' : ''}`}
                  >
                    {value}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
        <div className="xls-tabs">
          <span className="xls-tab">Productos</span>
        </div>
      </div>

      <table className="table format-guide-columns">
        <thead>
          <tr>
            <th>Columna</th>
            <th>Qué va</th>
            <th>Si está vacía</th>
          </tr>
        </thead>
        <tbody>
          {COLUMN_HELP.map((c) => (
            <tr key={c.name}>
              <td className="format-guide-name">
                {c.name}
                {c.required ? (
                  <span className="badge format-guide-required">Obligatoria</span>
                ) : (
                  <span className="badge format-guide-optional">Opcional</span>
                )}
              </td>
              <td>{c.accepts}</td>
              <td className="format-guide-empty">{c.empty}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <ul className="format-guide-rules">
        <li>
          El orden de las columnas no importa y los nombres se reconocen solos (también «Costo», «Cantidad»,
          «Categoría», «EAN»…). Después se pueden corregir a mano.
        </li>
        <li>Las columnas que sobran y las filas vacías se ignoran.</li>
        <li>Si un código de barras se repite, vale la última fila.</li>
        <li>
          Conviene que el código de barras esté como <strong>texto</strong> en Excel, para que no pierda ceros
          a la izquierda.
        </li>
        <li>Formatos: XLSX, XLS o CSV (UTF-8).</li>
        <li>Todo se aplica junto: si la importación falla, no se cambia nada.</li>
      </ul>
    </div>
  )
}
