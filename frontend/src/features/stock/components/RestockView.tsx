/**
 * Admin › Reponer stock: reposición rápida por código de barras.
 *
 * Se escanea o tipea el código y Enter: el producto se elige solo y el foco pasa a la cantidad.
 * Enter suma la cantidad (`RESTOCK`) y el foco vuelve al código para el siguiente producto.
 * Esc en la cantidad descarta el producto elegido.
 */

import { useEffect, useRef, useState, type FormEvent, type KeyboardEvent } from 'react'
import { parseScaled } from '../../../shared/lib/decimal'
import { formatTime } from '../../../shared/lib/dates'
import { formatQuantity } from '../../../shared/lib/format'
import { isFractionalUnit } from '../../../shared/lib/units'
import { addToStock, useRestock } from '../hooks/useRestock'
import './RestockView.css'

export function RestockView() {
  const [barcode, setBarcode] = useState('')
  const [quantity, setQuantity] = useState('')
  const barcodeRef = useRef<HTMLInputElement>(null)
  const quantityRef = useRef<HTMLInputElement>(null)
  const { variant, looking, saving, error, lastRecord, records, lookup, restock, clear } = useRestock()

  const fractional = variant ? isFractionalUnit(variant.unit) : false
  const quantityMilli = variant ? parseScaled(quantity, fractional ? 3 : 0) : null
  // Con escala 0 `parseScaled` devuelve unidades enteras: se pasan a milésimas.
  const milli = quantityMilli === null ? null : fractional ? quantityMilli : quantityMilli * 1000
  const validQuantity = milli !== null && milli > 0
  const previewStock = variant && validQuantity ? addToStock(variant.stock, milli) : null

  useEffect(() => {
    barcodeRef.current?.focus()
  }, [])

  // Al elegir un producto el foco pasa a la cantidad; al soltarlo, vuelve al código.
  useEffect(() => {
    if (variant) quantityRef.current?.focus()
    else barcodeRef.current?.focus()
  }, [variant])

  const handleLookup = async (e: FormEvent) => {
    e.preventDefault()
    const code = barcode.trim()
    if (!code) return
    setQuantity('')
    await lookup(code)
    setBarcode('')
  }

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
        <form className="restock-form" onSubmit={(e) => void handleLookup(e)}>
          <label className="form-label" htmlFor="restock-barcode">
            Código de barras
          </label>
          <input
            id="restock-barcode"
            ref={barcodeRef}
            type="text"
            inputMode="numeric"
            className="input input-lg restock-mono"
            placeholder="Escaneá o escribí el código y Enter"
            autoComplete="off"
            value={barcode}
            onChange={(e) => setBarcode(e.target.value)}
          />
        </form>

        {looking && <p className="restock-hint">Buscando…</p>}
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

        <p className="restock-hint">
          Solo se pueden reponer productos con código de barras. A los que no tienen, se les puede asignar uno
          desde Inventario.
        </p>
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
