/** Mapeo automático de encabezados del archivo a campos destino de la importación. */

import type { ColumnMapping, ImportField } from '../types'

/** Campos destino en el orden en que se muestran. */
export const IMPORT_FIELDS: { field: ImportField; label: string; required: boolean; help?: string }[] = [
  { field: 'barcode', label: 'Código de barras', required: true },
  { field: 'name', label: 'Nombre', required: true, help: 'Solo se usa en productos nuevos.' },
  { field: 'net_cost', label: 'Costo', required: true },
  { field: 'sale_price', label: 'Precio de venta', required: false, help: 'Si es válido, define el margen.' },
  { field: 'margin_percent', label: 'Margen %', required: false },
  { field: 'category', label: 'Categoría', required: false },
  { field: 'stock', label: 'Stock', required: false, help: 'Stock final. Vacío: no se modifica.' },
  { field: 'min_stock', label: 'Stock mínimo', required: false },
  { field: 'unit', label: 'Unidad', required: false, help: 'Solo productos nuevos. Por defecto UN.' },
  { field: 'label', label: 'Variante', required: false, help: 'Solo productos nuevos. Por defecto «Estándar».' },
]

/** Encabezados conocidos por campo, ya normalizados. El orden define la prioridad. */
const SYNONYMS: Record<ImportField, string[]> = {
  barcode: ['codigo de barras', 'cod barras', 'barcode', 'ean', 'codigo', 'barcode / id'],
  name: ['descripcion', 'producto', 'nombre', 'articulo', 'name'],
  net_cost: ['precio costo', 'costo unit', 'costo unitario', 'costo', 'net_cost', 'cost_price'],
  sale_price: ['precio venta', 'precio de venta', 'venta', 'precio', 'sale_price'],
  margin_percent: ['margen', 'margen %', 'margin_percent'],
  category: ['departamento', 'categoria', 'rubro', 'category'],
  stock: ['existencia', 'stock', 'cantidad'],
  min_stock: ['inv minimo', 'stock minimo', 'minimo', 'min_stock'],
  unit: ['unidad', 'unit'],
  label: ['variante', 'presentacion', 'label'],
}

/** Minúsculas, sin tildes, sin notas tipo «(1)» ni puntuación sobrante. */
export function normalizeHeader(header: string): string {
  return header
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '')
    .toLowerCase()
    .replace(/\(\d+\)/g, '')
    .replace(/[.:*]/g, '')
    .replace(/\s+/g, ' ')
    .trim()
}

export function emptyMapping(): ColumnMapping {
  return Object.fromEntries(IMPORT_FIELDS.map(({ field }) => [field, ''])) as ColumnMapping
}

/** Asigna a cada campo la primera columna que coincide con sus sinónimos (cada columna, una sola vez). */
export function autoMap(columns: string[]): ColumnMapping {
  const mapping = emptyMapping()
  const used = new Set<string>()
  const normalized = columns.map((c) => ({ column: c, key: normalizeHeader(c) }))
  for (const { field } of IMPORT_FIELDS) {
    for (const synonym of SYNONYMS[field]) {
      const match = normalized.find((n) => n.key === synonym && !used.has(n.column))
      if (match) {
        mapping[field] = match.column
        used.add(match.column)
        break
      }
    }
  }
  return mapping
}
