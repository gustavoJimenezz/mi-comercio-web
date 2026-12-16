/**
 * Alta / edición de un producto con sus variantes.
 *
 * - Margen por defecto 30 %. Costo o margen recalculan el precio; editar el precio recalcula el
 *   margen y se envía `final_price` para que el servidor fije el margen exacto.
 * - En edición el stock se muestra pero no se edita (va por movimientos de stock).
 * - Enter guarda, Esc cancela.
 */

import { useState, type FormEvent } from 'react'
import { Modal } from '../../../shared/components/Modal'
import { formatQuantity } from '../../../shared/lib/format'
import { UNIT_OPTIONS } from '../../../shared/lib/units'
import { errorMessage } from '../hooks/useInventory'
import {
  emptyProductDraft,
  newVariantDraft,
  productDraftFrom,
  setVariantField,
  validateProductDraft,
  type ProductDraft,
  type VariantDraft,
  type VariantField,
} from '../lib/productForm'
import type { Category, Product } from '../types'
import { VariantHelp } from './VariantHelp'
import './ProductFormModal.css'

interface ProductFormModalProps {
  /** `null` = alta. */
  product: Product | null
  categories: Category[]
  /** Guarda el borrador ya validado. Si lanza, el error se muestra en el modal. */
  onSave: (draft: ProductDraft) => Promise<void>
  onClose: () => void
}

export function ProductFormModal({ product, categories, onSave, onClose }: ProductFormModalProps) {
  const [draft, setDraft] = useState<ProductDraft>(() =>
    product ? productDraftFrom(product) : emptyProductDraft(),
  )
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)
  const isEdit = product !== null

  const updateVariant = (key: string, field: VariantField, value: string) =>
    setDraft((d) => ({
      ...d,
      variants: d.variants.map((v) => (v.key === key ? setVariantField(v, field, value) : v)),
    }))

  const addVariant = () => setDraft((d) => ({ ...d, variants: [...d.variants, newVariantDraft()] }))

  const removeVariant = (variant: VariantDraft) =>
    setDraft((d) => ({
      ...d,
      variants: d.variants.filter((v) => v.key !== variant.key),
      removedVariantIds: variant.original ? [...d.removedVariantIds, variant.original.id] : d.removedVariantIds,
    }))

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    if (saving) return
    const validation = validateProductDraft(draft)
    if (validation) {
      setError(validation)
      return
    }
    setError('')
    setSaving(true)
    try {
      await onSave(draft)
    } catch (err) {
      setError(errorMessage(err, 'No se pudo guardar el producto.'))
      setSaving(false)
    }
  }

  // Inputs numéricos como texto: aceptan coma decimal y no usan float.
  const numberInput = (v: VariantDraft, field: VariantField, label: string, className = '') => (
    <input
      className={`input product-form-num ${className}`}
      inputMode="decimal"
      aria-label={label}
      value={v[field]}
      onChange={(e) => updateVariant(v.key, field, e.target.value)}
    />
  )

  return (
    <Modal title={isEdit ? `Editar producto #${product.id}` : 'Nuevo producto'} size="lg" onClose={onClose}>
      <form className="product-form" onSubmit={submit} noValidate>
        <div className="product-form-scroll">
          <div className="product-form-row">
            <div className="form-group product-form-name">
              <label className="form-label" htmlFor="product-name">Nombre</label>
              <input
                id="product-name"
                className="input"
                autoFocus
                maxLength={250}
                value={draft.name}
                onChange={(e) => setDraft((d) => ({ ...d, name: e.target.value }))}
              />
            </div>
            <div className="form-group product-form-category">
              <label className="form-label" htmlFor="product-category">Categoría</label>
              <select
                id="product-category"
                className="input"
                value={draft.categoryId}
                onChange={(e) => setDraft((d) => ({ ...d, categoryId: e.target.value }))}
              >
                <option value="">Sin categoría</option>
                {categories.map((c) => (
                  <option key={c.id} value={c.id}>{c.name}</option>
                ))}
              </select>
            </div>
          </div>

          <div className="product-form-variants-header">
            <span className="form-label">Variantes</span>
            <button type="button" className="btn btn-secondary btn-sm" onClick={addVariant}>
              + Agregar variante
            </button>
          </div>

          <table className="table product-form-table">
            <thead>
              <tr>
                <th>Variante</th>
                <th>Código de barras</th>
                <th>Unidad</th>
                <th className="text-right">Costo ($)</th>
                <th className="text-right">Margen (%)</th>
                <th className="text-right">Precio ($)</th>
                <th className="text-right">Stock mín.</th>
                <th className="text-right">{isEdit ? 'Stock' : 'Stock inicial'}</th>
                <th aria-label="Quitar" />
              </tr>
            </thead>
            <tbody>
              {draft.variants.map((v) => (
                <tr key={v.key}>
                  <td>
                    <input
                      className="input"
                      aria-label="Variante"
                      maxLength={150}
                      placeholder="Estándar"
                      value={v.label}
                      onChange={(e) => updateVariant(v.key, 'label', e.target.value)}
                    />
                  </td>
                  <td>
                    <input
                      className="input product-form-mono"
                      aria-label="Código de barras"
                      maxLength={50}
                      placeholder="Sin código"
                      value={v.barcode}
                      onChange={(e) => updateVariant(v.key, 'barcode', e.target.value)}
                    />
                  </td>
                  <td>
                    <select
                      className="input product-form-unit"
                      aria-label="Unidad"
                      value={v.unit}
                      onChange={(e) => updateVariant(v.key, 'unit', e.target.value)}
                    >
                      {/* Conserva una unidad existente que no esté en la lista. */}
                      {[...new Set([...UNIT_OPTIONS, v.unit])].map((u) => (
                        <option key={u} value={u}>{u}</option>
                      ))}
                    </select>
                  </td>
                  <td>{numberInput(v, 'cost', 'Costo')}</td>
                  <td>{numberInput(v, 'margin', 'Margen')}</td>
                  <td>{numberInput(v, 'price', 'Precio final', 'product-form-price')}</td>
                  <td>{numberInput(v, 'minStock', 'Stock mínimo')}</td>
                  <td className="text-right">
                    {v.original ? (
                      <span className="product-form-stock">{formatQuantity(v.original.stock)}</span>
                    ) : (
                      numberInput(v, 'initialStock', 'Stock inicial')
                    )}
                  </td>
                  <td>
                    <button
                      type="button"
                      className="btn btn-danger-ghost btn-sm"
                      title="Quitar variante"
                      aria-label="Quitar variante"
                      disabled={draft.variants.length === 1}
                      onClick={() => removeVariant(v)}
                    >
                      ✕
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>

          {draft.removedVariantIds.length > 0 && (
            <p className="product-form-hint">
              Al guardar se darán de baja {draft.removedVariantIds.length} variante(s) quitada(s).
            </p>
          )}

          <VariantHelp />
        </div>

        {error && (
          <div className="msg msg-error" role="alert">
            {error}
          </div>
        )}

        <div className="inventory-modal-actions">
          <button type="button" className="btn btn-secondary" onClick={onClose}>
            Cancelar
          </button>
          <button type="submit" className="btn btn-primary" disabled={saving}>
            {saving ? 'Guardando…' : 'Guardar'}
          </button>
        </div>
      </form>
    </Modal>
  )
}
