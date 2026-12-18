/**
 * Admin › Reponer stock: reposición rápida.
 *
 * El buscador acepta el código de barras (escáner + Enter) o el nombre, la presentación o la
 * categoría, como el buscador del POS: muestra coincidencias mientras se escribe, ↑/↓ resaltan
 * y Enter o clic eligen. Al elegir, el foco pasa a la cantidad. Enter suma la cantidad
 * (`RESTOCK`) y el foco vuelve al buscador para el siguiente producto.
 * Esc en el buscador lo limpia; Esc en la cantidad descarta el producto elegido.
 */

import { useCallback, useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from 'react'
import { parseScaled } from '../../../shared/lib/decimal'
import { formatTime } from '../../../shared/lib/dates'
import { formatQuantity } from '../../../shared/lib/format'
import { isFractionalUnit } from '../../../shared/lib/units'
import { useProductSearch } from '../../sales'
import { addToStock, useRestock } from '../hooks/useRestock'
import type { VariantResponse } from '../types'
import './RestockView.css'

const LISTBOX_ID = 'restock-search-results'

function optionId(variant: VariantResponse): string {
  return `${LISTBOX_ID}-${variant.variant_id}`
}

export function RestockView() {
  const [quantity, setQuantity] = useState('')
  const quantityRef = useRef<HTMLInputElement>(null)
  const { variant, saving, error, lastRecord, records, select, restock, clear } = useRestock()

  const handleSelect = useCallback(
    (found: VariantResponse) => {
      setQuantity('')
      select(found)
    },
    [select],
  )
  const search = useProductSearch({ onSelect: handleSelect })
  const { inputRef: searchRef, query, results, highlighted, status, open } = search
  const activeResult = open && highlighted >= 0 ? results[highlighted] : undefined
  const showDropdown = open && query.trim() !== ''

  const fractional = variant ? isFractionalUnit(variant.unit) : false
  const quantityMilli = variant ? parseScaled(quantity, fractional ? 3 : 0) : null
  // Con escala 0 `parseScaled` devuelve unidades enteras: se pasan a milésimas.
  const milli = quantityMilli === null ? null : fractional ? quantityMilli : quantityMilli * 1000
  const validQuantity = milli !== null && milli > 0
  const previewStock = variant && validQuantity ? addToStock(variant.stock, milli) : null

  // Al elegir un producto el foco pasa a la cantidad; al soltarlo, vuelve al buscador.
  useEffect(() => {
    if (variant) quantityRef.current?.focus()
    else searchRef.current?.focus()
  }, [variant, searchRef])

  useEffect(() => {
    if (!activeResult) return
    document.getElementById(optionId(activeResult))?.scrollIntoView({ block: 'nearest' })
  }, [activeResult])

  const handleRestock = async (e: FormEvent) => {
    e.preventDefault()
    if (!validQuantity || milli === null) return
    if (await restock(milli)) setQuantity('')
  }

  const handleQuantityKeyDown = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Escape') {
      e.preventDefault()
      setQuantity('')
      clear()
    }
  }

  return (
    <section className="restock">
      <header className="restock-header">
        <h2 className="restock-title">Reponer stock</h2>
      </header>

      <div className="card restock-panel">
        <div className="restock-form">
          <label className="form-label" htmlFor="restock-search">
            Buscar producto
          </label>
          <div className="restock-search-field">
            <input
              id="restock-search"
              ref={searchRef}
              type="text"
              className="input input-lg restock-search-input"
              placeholder="Escaneá el código o buscá por nombre o categoría…"
              role="combobox"
              aria-autocomplete="list"
              aria-expanded={showDropdown}
              aria-controls={LISTBOX_ID}
              aria-activedescendant={activeResult ? optionId(activeResult) : undefined}
              autoComplete="off"
              spellCheck={false}
              value={query}
              onChange={(e) => search.handleChange(e.target.value)}
              onKeyDown={search.handleKeyDown}
              onFocus={() => results.length > 0 && search.setOpen(true)}
              onBlur={() => search.setOpen(false)}
            />
            {status === 'loading' && <span className="restock-search-spinner">Buscando…</span>}

            {showDropdown && (
              <div className="restock-search-results">
                {status === 'error' && <p className="restock-search-message is-error">{search.error}</p>}
                {status === 'ready' && results.length === 0 && (
                  <p className="restock-search-message">Sin resultados para “{search.resultsQuery}”.</p>
                )}
                {results.length > 0 && (
                  <ul id={LISTBOX_ID} role="listbox" aria-label="Resultados de búsqueda">
                    {results.map((result, index) => (
                      <li
                        key={result.variant_id}
                        id={optionId(result)}
                        role="option"
                        aria-selected={index === highlighted}
                        className={`restock-search-item${index === highlighted ? ' is-highlighted' : ''}`}
                        // mousedown con preventDefault: el input no pierde el foco.
                        onMouseDown={(e) => e.preventDefault()}
                        onMouseEnter={() => search.setHighlighted(index)}
                        onClick={() => search.select(result)}
                      >
                        <span className="restock-search-item-main">
                          <span className="restock-search-item-name">{result.display_name}</span>
                          {result.category_name && (
                            <span className="restock-search-item-category">{result.category_name}</span>
                          )}
                        </span>
                        {result.barcode && <span className="restock-search-item-barcode">{result.barcode}</span>}
                        <span className={`restock-search-item-stock${result.is_low_stock ? ' is-low' : ''}`}>
                          Stock: {formatQuantity(result.stock)} {result.unit}
                        </span>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            )}
          </div>
        </div>

        {error && (
          <div className="msg msg-error" role="alert">
            {error}
          </div>
        )}
        {lastRecord && !variant && (
          <div className="msg msg-success" role="status">
            ✓ {lastRecord.displayName}: +{formatQuantity(lastRecord.quantity)} {lastRecord.unit} (stock:{' '}
            {formatQuantity(lastRecord.newStock)})
          </div>
        )}

        {variant && (
          <form className="restock-selected" onSubmit={(e) => void handleRestock(e)}>
            <div className="restock-product">
              <span className="restock-product-name">{variant.display_name}</span>
              <span className="restock-product-meta">
                <span className="restock-mono">{variant.barcode}</span>
                {variant.category_name && ` · ${variant.category_name}`} · {variant.unit}
              </span>
              <span className="restock-product-stock">
                Stock actual:{' '}
                <strong className={variant.is_low_stock ? 'restock-low' : ''}>
                  {formatQuantity(variant.stock)} {variant.unit}
                </strong>
                {variant.is_low_stock && <span className="badge restock-badge-low">Stock bajo</span>}
              </span>
            </div>

            <div className="restock-quantity">
              <label className="form-label" htmlFor="restock-quantity">
                Cantidad a sumar ({fractional ? 'hasta 3 decimales' : 'unidades enteras'})
              </label>
              <input
                id="restock-quantity"
                ref={quantityRef}
                type="text"
                inputMode={fractional ? 'decimal' : 'numeric'}
                className="input input-lg restock-mono"
                autoComplete="off"
                value={quantity}
                onChange={(e) => setQuantity(e.target.value)}
                onKeyDown={handleQuantityKeyDown}
              />
              {quantity.trim() !== '' && !validQuantity && (
                <span className="restock-invalid">
                  {fractional ? 'Ingresá una cantidad mayor a 0 (hasta 3 decimales).' : 'Ingresá un número entero mayor a 0.'}
                </span>
              )}
              {previewStock && (
                <span className="restock-preview">
                  Stock: {formatQuantity(variant.stock)} → <strong>{formatQuantity(previewStock)}</strong> {variant.unit}
                </span>
              )}
            </div>

            <div className="restock-actions">
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => {
                  setQuantity('')
                  clear()
                }}
              >
                Cancelar (Esc)
              </button>
              <button type="submit" className="btn btn-success" disabled={!validQuantity || saving}>
                {saving ? 'Guardando…' : 'Sumar stock (Enter)'}
              </button>
            </div>
          </form>
        )}

      </div>

      <div className="card restock-history">
        <h3 className="restock-history-title">Reposiciones de esta sesión</h3>
        <table className="table">
          <thead>
            <tr>
              <th>Hora</th>
              <th>Producto</th>
              <th>Código</th>
              <th className="text-right">Sumado</th>
              <th className="text-right">Stock nuevo</th>
            </tr>
          </thead>
          <tbody>
            {records.length === 0 ? (
              <tr>
                <td colSpan={5} className="table-empty">
                  Todavía no repusiste stock en esta sesión.
                </td>
              </tr>
            ) : (
              records.map((r) => (
                <tr key={r.movementId}>
                  <td className="restock-mono">{formatTime(r.createdAt)}</td>
                  <td>{r.displayName}</td>
                  <td className="restock-mono restock-muted">{r.barcode ?? '—'}</td>
                  <td className="text-right restock-mono restock-added">
                    +{formatQuantity(r.quantity)} {r.unit}
                  </td>
                  <td className="text-right restock-mono">
                    {formatQuantity(r.newStock)} {r.unit}
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </section>
  )
}
