/**
 * Admin › Inventario: productos activos con sus variantes (una fila por variante, agrupadas por
 * producto), filtro local por nombre/variante/código/categoría, alta, edición y baja lógica.
 * En modo lectura (`readOnly`, usuarios sin rol admin) solo se busca y consulta: sin alta, edición ni baja.
 */

import { Fragment, useMemo, useState } from 'react'
import { formatMoney, formatQuantity } from '../../../shared/lib/format'
import { errorMessage, useInventory } from '../hooks/useInventory'
import { trimMargin } from '../lib/pricing'
import { DEFAULT_VARIANT_LABEL, type ProductDraft } from '../lib/productForm'
import type { Product } from '../types'
import { DeleteProductModal } from './DeleteProductModal'
import { ProductFormModal } from './ProductFormModal'
import './InventoryView.css'

/** Modal abierto: alta (`product: null`), edición o baja. */
type ModalState = { kind: 'form'; product: Product | null } | { kind: 'delete'; product: Product } | null

interface InventoryViewProps {
  /** Oculta el alta, la edición y la baja (el backend las reserva al rol admin). */
  readOnly?: boolean
}

export function InventoryView({ readOnly = false }: InventoryViewProps) {
  const columns = readOnly ? 9 : 10
  const { products, categories, status, error, saveProduct, deleteProduct } = useInventory()
  const [filter, setFilter] = useState('')
  const [modal, setModal] = useState<ModalState>(null)
  const [notice, setNotice] = useState<{ type: 'success' | 'error'; text: string } | null>(null)

  const categoryNames = useMemo(() => new Map(categories.map((c) => [c.id, c.name])), [categories])

  const rows = useMemo(() => {
    const term = filter.trim().toLowerCase()
    return products
      .map((p) => ({ product: p, variants: p.variants.filter((v) => v.is_active) }))
      .filter(({ product, variants }) => {
        if (variants.length === 0) return false
        if (!term) return true
        const category = product.category_id !== null ? categoryNames.get(product.category_id) ?? '' : ''
        const haystack = [product.name, category, ...variants.flatMap((v) => [v.label, v.barcode ?? ''])]
        return haystack.some((text) => text.toLowerCase().includes(term))
      })
  }, [products, filter, categoryNames])

  const handleSave = async (draft: ProductDraft) => {
    const product = modal?.kind === 'form' ? modal.product : null
    try {
      await saveProduct(draft, product)
    } catch (err) {
      // El alta es atómica: el error se muestra en el modal para corregir y reintentar.
      if (product === null) throw err
      // La edición son varios requests: parte pudo guardarse. Se cierra y se muestra la lista recargada.
      setModal(null)
      setNotice({
        type: 'error',
        text: `${errorMessage(err, 'No se pudo guardar el producto.')} Revisá qué cambios quedaron guardados.`,
      })
      return
    }
    setModal(null)
    setNotice({ type: 'success', text: product ? 'Producto actualizado.' : 'Producto creado.' })
  }

  const handleDelete = async (productId: number) => {
    await deleteProduct(productId)
    setModal(null)
    setNotice({ type: 'success', text: 'Producto dado de baja.' })
  }

  const openForm = (product: Product | null) => {
    setNotice(null)
    setModal({ kind: 'form', product })
  }

  return (
    <section className="inventory">
      <header className="inventory-header">
        <h2 className="inventory-title">Inventario</h2>
        <div className="inventory-toolbar">
          <input
            className="input inventory-search"
            placeholder="Buscar por nombre, variante, código o categoría…"
            aria-label="Buscar producto"
            value={filter}
            onChange={(e) => setFilter(e.target.value)}
          />
          {!readOnly && (
            <button type="button" className="btn btn-primary" onClick={() => openForm(null)}>
              + Nuevo producto
            </button>
          )}
        </div>
      </header>

      {error && (
        <div className="msg msg-error" role="alert">
          {error}
        </div>
      )}
      {notice && (
        <div className={`msg msg-${notice.type}`} role={notice.type === 'error' ? 'alert' : 'status'}>
          {notice.text}
        </div>
      )}

      <div className="card inventory-table-wrap">
        <table className="table">
          <thead>
            <tr>
              <th>Producto</th>
              <th>Categoría</th>
              <th>Variante</th>
              <th>Código</th>
              <th className="text-right">Costo</th>
              <th className="text-right">Margen</th>
              <th className="text-right">Precio</th>
              <th className="text-right">Stock</th>
              <th className="text-right">Mín.</th>
              {!readOnly && <th aria-label="Acciones" />}
            </tr>
          </thead>
          <tbody>
            {rows.length === 0 ? (
              <tr>
                <td colSpan={columns} className="table-empty">
                  {status === 'loading' ? 'Cargando…' : filter ? 'Sin resultados' : 'No hay productos cargados'}
                </td>
              </tr>
            ) : (
              rows.map(({ product, variants }, index) => {
                const span = variants.length
                const altClass = index % 2 === 1 ? 'inventory-row-alt' : ''
                const category = product.category_id !== null ? categoryNames.get(product.category_id) : undefined
                return (
                  <Fragment key={product.id}>
                    {variants.map((v, i) => (
                      <tr
                        key={v.id}
                        className={[altClass, i === span - 1 ? 'inventory-group-end' : ''].filter(Boolean).join(' ') || undefined}
                      >
                        {i === 0 && (
                          <>
                            <td rowSpan={span} className="inventory-product">{product.name}</td>
                            <td rowSpan={span}>
                              {category ? <span className="badge">{category}</span> : <span className="inventory-muted">—</span>}
                            </td>
                          </>
                        )}
                        <td>
                          {v.label === DEFAULT_VARIANT_LABEL ? <span className="inventory-muted">—</span> : v.label}
                        </td>
                        <td className="inventory-mono inventory-muted">{v.barcode ?? '—'}</td>
                        <td className="text-right inventory-mono">{formatMoney(v.current_cost)}</td>
                        <td className="text-right inventory-muted">{trimMargin(v.margin_percent).replace('.', ',')} %</td>
                        <td className="text-right inventory-mono inventory-price">{formatMoney(v.current_price)}</td>
                        <td className={`text-right inventory-stock ${v.is_low_stock ? 'inventory-low' : 'inventory-ok'}`}>
                          {formatQuantity(v.stock)} <span className="inventory-unit">{v.unit}</span>
                        </td>
                        <td className="text-right inventory-muted">{formatQuantity(v.min_stock)}</td>
                        {i === 0 && !readOnly && (
                          <td rowSpan={span} className="inventory-actions">
                            <button type="button" className="btn btn-secondary btn-sm" onClick={() => openForm(product)}>
                              Editar
                            </button>
                            <button
                              type="button"
                              className="btn btn-danger-ghost btn-sm"
                              title="Dar de baja"
                              onClick={() => {
                                setNotice(null)
                                setModal({ kind: 'delete', product })
                              }}
                            >
                              Borrar
                            </button>
                          </td>
                        )}
                      </tr>
                    ))}
                  </Fragment>
                )
              })
            )}
          </tbody>
        </table>
      </div>
      <div className="inventory-footer">
        {rows.length} producto{rows.length !== 1 ? 's' : ''}
      </div>

      {modal?.kind === 'form' && (
        <ProductFormModal
          product={modal.product}
          categories={categories}
          onSave={handleSave}
          onClose={() => setModal(null)}
        />
      )}
      {modal?.kind === 'delete' && (
        <DeleteProductModal product={modal.product} onConfirm={handleDelete} onClose={() => setModal(null)} />
      )}
    </section>
  )
}
