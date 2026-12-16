/**
 * Modal "Consultar precio" (F2): buscador en tiempo real con tabla de resultados.
 * Solo consulta (no modifica el carrito). Al cerrar, el foco vuelve al buscador principal.
 */

import { useCallback, useEffect } from 'react'
import { Modal } from '../../../shared/components/Modal'
import { formatMoney, formatQuantity } from '../../../shared/lib/format'
import { usePriceCheckSearch } from '../hooks/usePriceCheckSearch'
import { focusSearchInput } from '../lib/searchFocus'

const ROW_ID_PREFIX = 'price-check-row'

interface PriceCheckModalProps {
  onClose: () => void
}

export function PriceCheckModal({ onClose }: PriceCheckModalProps) {
  const search = usePriceCheckSearch()
  const { query, results, highlighted, status, error } = search
  const activeVariant = highlighted >= 0 ? results[highlighted] : undefined

  useEffect(() => {
    if (!activeVariant) return
    document
      .getElementById(`${ROW_ID_PREFIX}-${activeVariant.variant_id}`)
      ?.scrollIntoView({ block: 'nearest' })
  }, [activeVariant])

  const handleClose = useCallback(() => {
    onClose()
    focusSearchInput()
  }, [onClose])

  const term = query.trim()

  return (
    <Modal title="Consultar precio" size="md" onClose={handleClose}>
      <div className="sales-search-field">
        <input
          type="text"
          className="input input-lg sales-search-input"
          placeholder="Escanear código de barras o buscar por nombre o categoría…"
          aria-label="Consultar precio de producto"
          autoComplete="off"
          spellCheck={false}
          autoFocus
          value={query}
          onChange={(e) => search.setQuery(e.target.value)}
          onKeyDown={search.handleKeyDown}
        />
        {status === 'loading' && <span className="sales-search-spinner">Buscando…</span>}
      </div>

      <div className="price-check-results">
        <table className="table">
          <thead>
            <tr>
              <th>Producto</th>
              <th>Código</th>
              <th className="text-right">Stock</th>
              <th className="text-right">Precio</th>
            </tr>
          </thead>
          <tbody>
            {status === 'error' && (
              <tr>
                <td colSpan={4} className="table-empty price-check-error">{error}</td>
              </tr>
            )}
            {status !== 'error' && results.length === 0 && (
              <tr>
                <td colSpan={4} className="table-empty">
                  {status === 'ready' && term
                    ? `Sin resultados para “${search.resultsQuery}”.`
                    : 'Escribí al menos 2 caracteres o escaneá un código.'}
                </td>
              </tr>
            )}
            {status !== 'error' &&
              results.map((variant, index) => (
                <tr
                  key={variant.variant_id}
                  id={`${ROW_ID_PREFIX}-${variant.variant_id}`}
                  className={`price-check-row${index === highlighted ? ' is-highlighted' : ''}`}
                  onMouseEnter={() => search.setHighlighted(index)}
                >
                  <td>
                    <span className="sales-search-item-name">{variant.display_name}</span>
                    {variant.category_name && (
                      <span className="sales-search-item-category price-check-category">
                        {variant.category_name}
                      </span>
                    )}
                  </td>
                  <td className="price-check-barcode">{variant.barcode ?? '—'}</td>
                  <td className={`text-right price-check-stock${variant.is_low_stock ? ' is-low' : ''}`}>
                    {formatQuantity(variant.stock)} {variant.unit}
                  </td>
                  <td className="text-right price-check-price">{formatMoney(variant.current_price)}</td>
                </tr>
              ))}
          </tbody>
        </table>
      </div>
    </Modal>
  )
}
