/**
 * Buscador / lector de código de barras del POS.
 * Busca por código, nombre, presentación o categoría (tolerante a errores) y
 * mantiene siempre el foco en el input para no perder caracteres del escáner.
 * Teclado: ↑/↓ mueven el resaltado, Enter elige (o busca el código), Esc limpia.
 */

import { useEffect } from 'react'
import { formatMoney, formatQuantity } from '../../../shared/lib/format'
import { useCartStore } from '../hooks/useCartStore'
import { useProductSearch } from '../hooks/useProductSearch'
import { SEARCH_INPUT_ID } from '../lib/searchFocus'
import type { VariantResponse } from '../types'

const LISTBOX_ID = 'product-search-results'

function optionId(variant: VariantResponse): string {
  return `${LISTBOX_ID}-${variant.variant_id}`
}

export function ProductSearch() {
  const addVariant = useCartStore((state) => state.addVariant)
  const search = useProductSearch({ onSelect: addVariant })
  const { inputRef, query, results, highlighted, status, error, open } = search

  const activeVariant = open && highlighted >= 0 ? results[highlighted] : undefined
  const term = query.trim()

  useEffect(() => {
    if (!activeVariant) return
    document.getElementById(optionId(activeVariant))?.scrollIntoView({ block: 'nearest' })
  }, [activeVariant])

  const showDropdown = open && term !== ''

  return (
    <section className="card sales-card sales-search">
      <h2 className="sales-card-title">Lector de código de barras / Buscador</h2>
      <div className="sales-search-field">
        <input
          ref={inputRef}
          id={SEARCH_INPUT_ID}
          type="text"
          className="input input-lg sales-search-input"
          placeholder="Escanear código de barras o buscar por nombre o categoría…"
          aria-label="Buscar producto"
          role="combobox"
          aria-autocomplete="list"
          aria-expanded={showDropdown}
          aria-controls={LISTBOX_ID}
          aria-activedescendant={activeVariant ? optionId(activeVariant) : undefined}
          autoComplete="off"
          spellCheck={false}
          autoFocus
          value={query}
          onChange={(e) => search.handleChange(e.target.value)}
          onKeyDown={search.handleKeyDown}
          onFocus={() => results.length > 0 && search.setOpen(true)}
          onBlur={() => search.setOpen(false)}
        />
        {status === 'loading' && <span className="sales-search-spinner">Buscando…</span>}

        {showDropdown && (
          <div className="sales-search-results">
            {status === 'error' && <p className="sales-search-message is-error">{error}</p>}
            {status === 'ready' && results.length === 0 && (
              <p className="sales-search-message">Sin resultados para “{search.resultsQuery}”.</p>
            )}
            {results.length > 0 && (
              <ul id={LISTBOX_ID} role="listbox" aria-label="Resultados de búsqueda">
                {results.map((variant, index) => (
                  <li
                    key={variant.variant_id}
                    id={optionId(variant)}
                    role="option"
                    aria-selected={index === highlighted}
                    className={`sales-search-item${index === highlighted ? ' is-highlighted' : ''}`}
                    // mousedown con preventDefault: el input no pierde el foco.
                    onMouseDown={(e) => e.preventDefault()}
                    onMouseEnter={() => search.setHighlighted(index)}
                    onClick={() => search.select(variant)}
                  >
                    <span className="sales-search-item-main">
                      <span className="sales-search-item-name">{variant.display_name}</span>
                      {variant.category_name && (
                        <span className="sales-search-item-category">{variant.category_name}</span>
                      )}
                    </span>
                    {variant.barcode && (
                      <span className="sales-search-item-barcode">{variant.barcode}</span>
                    )}
                    <span
                      className={`sales-search-item-stock${variant.is_low_stock ? ' is-low' : ''}`}
                    >
                      Stock: {formatQuantity(variant.stock)} {variant.unit}
                    </span>
                    <span className="sales-search-item-price">
                      {formatMoney(variant.current_price)}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
      </div>
    </section>
  )
}
