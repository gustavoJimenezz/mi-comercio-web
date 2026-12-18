/**
 * Modelo del formulario de producto: borradores editables (todo `string`), validación
 * y conversión a los bodies del contrato (alta, edición de ficha y de variantes, ajuste de stock).
 */

import { parseScaled, toDecimalString } from '../../../shared/lib/decimal'
import { isFractionalUnit } from '../../../shared/lib/units'
import type {
  Product,
  ProductCreateRequest,
  ProductUpdateRequest,
  VariantAdmin,
  VariantCreateRequest,
  VariantUpdateRequest,
} from '../types'
import { DEFAULT_MARGIN, MARGIN_SCALE, MONEY_SCALE, marginFromPrice, priceFromMargin, trimMargin } from './pricing'

const QUANTITY_SCALE = 3
/** Valor que guarda el servidor cuando la variante no tiene nombre (producto de una sola variante). */
export const DEFAULT_VARIANT_LABEL = 'Estándar'
const MAX_NAME = 250
const MAX_LABEL = 150
const MAX_BARCODE = 50

/** Variante en edición. `original` es `null` si todavía no existe en el servidor. */
export interface VariantDraft {
  key: string
  original: VariantAdmin | null
  label: string
  barcode: string
  unit: string
  cost: string
  margin: string
  price: string
  minStock: string
  /** Solo se usa en variantes nuevas. */
  initialStock: string
  /** Stock final deseado; solo se usa en variantes existentes (spec 013). */
  stock: string
  /** True si el último campo editado fue el precio: se envía `final_price` en lugar del margen. */
  priceEdited: boolean
}

export interface ProductDraft {
  name: string
  /** Id de categoría como texto; `''` = sin categoría. */
  categoryId: string
  variants: VariantDraft[]
  /** Variantes existentes quitadas en el formulario (se dan de baja al guardar). */
  removedVariantIds: number[]
}

export type VariantField =
  | 'label'
  | 'barcode'
  | 'unit'
  | 'cost'
  | 'margin'
  | 'price'
  | 'minStock'
  | 'initialStock'
  | 'stock'

/** "12.000" → "12"; "0.350" → "0.35". Sin separador de miles, para que el input se pueda volver a leer. */
function trimQuantity(value: string): string {
  return value.includes('.') ? value.replace(/\.?0+$/, '') : value
}

let keySeq = 0
const nextKey = () => `v${++keySeq}`

/** Variante nueva con margen por defecto del 30 %. */
export function newVariantDraft(): VariantDraft {
  return {
    key: nextKey(),
    original: null,
    label: DEFAULT_VARIANT_LABEL,
    barcode: '',
    unit: 'UN',
    cost: '',
    margin: DEFAULT_MARGIN,
    price: '',
    minStock: '0',
    initialStock: '0',
    stock: '0',
    priceEdited: false,
  }
}

/** Borrador vacío para el alta, con una variante. */
export function emptyProductDraft(): ProductDraft {
  return { name: '', categoryId: '', variants: [newVariantDraft()], removedVariantIds: [] }
}

function variantDraftFrom(v: VariantAdmin): VariantDraft {
  return {
    key: nextKey(),
    original: v,
    label: v.label,
    barcode: v.barcode ?? '',
    unit: v.unit,
    cost: v.current_cost,
    margin: trimMargin(v.margin_percent),
    price: v.current_price,
    minStock: trimQuantity(v.min_stock),
    initialStock: '0',
    stock: trimQuantity(v.stock),
    priceEdited: false,
  }
}

/** Borrador para editar un producto existente (solo sus variantes activas). */
export function productDraftFrom(product: Product): ProductDraft {
  return {
    name: product.name,
    categoryId: product.category_id !== null ? String(product.category_id) : '',
    variants: product.variants.filter((v) => v.is_active).map(variantDraftFrom),
    removedVariantIds: [],
  }
}

/**
 * Aplica el cambio de un campo. Costo o margen recalculan el precio;
 * el precio recalcula el margen (si se puede: costo > 0 y precio ≥ costo).
 */
export function setVariantField(draft: VariantDraft, field: VariantField, value: string): VariantDraft {
  const next = { ...draft, [field]: value }
  if (field === 'cost' || field === 'margin') {
    next.price = priceFromMargin(next.cost, next.margin) ?? ''
    next.priceEdited = false
  } else if (field === 'price') {
    next.margin = trimMargin(marginFromPrice(next.cost, value) ?? draft.margin)
    next.priceEdited = true
  }
  return next
}

/** Normaliza una cantidad válida a 3 decimales. */
function quantity(value: string): string {
  return toDecimalString(parseScaled(value, QUANTITY_SCALE) ?? 0, QUANTITY_SCALE)
}

function validateQuantity(value: string, unit: string, label: string): string | null {
  const scaled = parseScaled(value, QUANTITY_SCALE)
  if (scaled === null) return `${label}: número no negativo con hasta 3 decimales.`
  if (!isFractionalUnit(unit) && scaled % 1000 !== 0) return `${label}: la unidad ${unit} solo admite enteros.`
  return null
}

function validateVariant(v: VariantDraft, index: number): string | null {
  const prefix = `Variante ${index + 1}`
  if (v.label.trim().length > MAX_LABEL) return `${prefix}: el nombre de la variante supera ${MAX_LABEL} caracteres.`
  if (v.barcode.trim().length > MAX_BARCODE) return `${prefix}: el código supera ${MAX_BARCODE} caracteres.`
  const cost = parseScaled(v.cost, MONEY_SCALE)
  if (cost === null) return `${prefix}: costo inválido (número no negativo, hasta 2 decimales).`
  if (v.priceEdited) {
    const price = parseScaled(v.price, MONEY_SCALE)
    if (price === null) return `${prefix}: precio inválido (número no negativo, hasta 2 decimales).`
    if (price < cost) return `${prefix}: el precio no puede ser menor al costo.`
    if (cost === 0 && price !== 0) return `${prefix}: con costo 0 el precio se define con el margen.`
  } else if (parseScaled(v.margin, MARGIN_SCALE) === null) {
    return `${prefix}: margen inválido (número no negativo, hasta 4 decimales).`
  }
  const minStockError = validateQuantity(v.minStock, v.unit, `${prefix} — stock mínimo`)
  if (minStockError) return minStockError
  if (v.original === null) return validateQuantity(v.initialStock, v.unit, `${prefix} — stock inicial`)
  return validateQuantity(v.stock, v.unit, `${prefix} — stock`)
}

/** Primer error del formulario, o `null` si es válido. */
export function validateProductDraft(draft: ProductDraft): string | null {
  const name = draft.name.trim()
  if (!name) return 'El nombre es obligatorio.'
  if (name.length > MAX_NAME) return `El nombre supera ${MAX_NAME} caracteres.`
  if (draft.variants.length === 0) return 'El producto necesita al menos una variante.'
  const barcodes = draft.variants.map((v) => v.barcode.trim()).filter((b) => b !== '')
  if (new Set(barcodes).size !== barcodes.length) return 'Hay códigos de barras repetidos entre las variantes.'
  for (const [i, v] of draft.variants.entries()) {
    const error = validateVariant(v, i)
    if (error) return error
  }
  return null
}

/** Precio o margen a enviar (el precio solo si el usuario lo editó). */
function pricing(v: VariantDraft): Pick<VariantCreateRequest, 'margin_percent' | 'final_price'> {
  return v.priceEdited
    ? { final_price: toDecimalString(parseScaled(v.price, MONEY_SCALE) ?? 0, MONEY_SCALE) }
    : { margin_percent: toDecimalString(parseScaled(v.margin, MARGIN_SCALE) ?? 0, MARGIN_SCALE) }
}

/** Body de alta de una variante (requiere un borrador validado). */
export function toVariantCreate(v: VariantDraft): VariantCreateRequest {
  return {
    label: v.label.trim() || DEFAULT_VARIANT_LABEL,
    barcode: v.barcode.trim() || null,
    unit: v.unit,
    current_cost: toDecimalString(parseScaled(v.cost, MONEY_SCALE) ?? 0, MONEY_SCALE),
    ...pricing(v),
    min_stock: quantity(v.minStock),
    initial_stock: quantity(v.initialStock),
  }
}

/** Body de `POST /api/products` (requiere un borrador validado). */
export function toProductCreate(draft: ProductDraft): ProductCreateRequest {
  return {
    name: draft.name.trim(),
    category_id: draft.categoryId ? Number(draft.categoryId) : null,
    variants: draft.variants.map(toVariantCreate),
  }
}

/** Cambios de la ficha respecto del producto original, o `null` si no hay. */
export function toProductUpdate(draft: ProductDraft, product: Product): ProductUpdateRequest | null {
  const body: ProductUpdateRequest = {}
  const name = draft.name.trim()
  if (name !== product.name) body.name = name
  const categoryId = draft.categoryId ? Number(draft.categoryId) : null
  if (categoryId !== product.category_id) {
    if (categoryId === null) body.clear_category = true
    else body.category_id = categoryId
  }
  return Object.keys(body).length > 0 ? body : null
}

const sameScaled = (a: string, b: string, scale: number) => parseScaled(a, scale) === parseScaled(b, scale)

/** Cambios de una variante existente respecto de su original, o `null` si no hay. */
export function toVariantUpdate(v: VariantDraft): VariantUpdateRequest | null {
  const original = v.original
  if (original === null) return null
  const body: VariantUpdateRequest = {}

  const label = v.label.trim() || DEFAULT_VARIANT_LABEL
  if (label !== original.label) body.label = label

  const barcode = v.barcode.trim()
  if (barcode !== (original.barcode ?? '')) {
    if (barcode === '') body.clear_barcode = true
    else body.barcode = barcode
  }

  if (v.unit !== original.unit) body.unit = v.unit

  const costChanged = !sameScaled(v.cost, original.current_cost, MONEY_SCALE)
  if (costChanged) body.current_cost = toDecimalString(parseScaled(v.cost, MONEY_SCALE) ?? 0, MONEY_SCALE)

  const priceChanged = v.priceEdited
    ? !sameScaled(v.price, original.current_price, MONEY_SCALE)
    : !sameScaled(v.margin, original.margin_percent, MARGIN_SCALE)
  if (costChanged || priceChanged) Object.assign(body, pricing(v))

  if (!sameScaled(v.minStock, original.min_stock, QUANTITY_SCALE)) body.min_stock = quantity(v.minStock)

  return Object.keys(body).length > 0 ? body : null
}

/**
 * Stock final a fijar con un `ADJUSTMENT` (3 decimales), o `null` si la variante es nueva
 * o su stock no cambió respecto del que tenía al abrir el modal (requiere un borrador validado).
 */
export function toStockAdjustment(v: VariantDraft): string | null {
  const original = v.original
  if (original === null) return null
  return sameScaled(v.stock, original.stock, QUANTITY_SCALE) ? null : quantity(v.stock)
}
