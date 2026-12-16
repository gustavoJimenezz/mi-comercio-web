/**
 * Tabla de productos agregados a la venta en curso.
 * Cada línea permite ajustar la cantidad (−/+ o escribiéndola; decimales solo en
 * unidades fraccionables) y quitarla. Los botones no le roban el foco al buscador.
 */

import { useEffect, useState, type KeyboardEvent, type MouseEvent } from 'react'
import { formatMoney, formatQuantity } from '../../../shared/lib/format'
import { cartTotals, lineSubtotal, useCartStore } from '../hooks/useCartStore'
import { focusSearchInput } from '../lib/searchFocus'
import { isFractionalUnit } from '../../../shared/lib/units'
import type { CartItem } from '../types'

/** Evita que un clic en un botón saque el foco del buscador. */
function keepSearchFocus(e: MouseEvent) {
  e.preventDefault()
}

/** Cantidad para editar: "1.000" → "1", "0.350" → "0,35" (sin separador de miles). */
function editableQuantity(quantity: string): string {
  return formatQuantity(quantity).replace(/\./g, '')
}

function QuantityInput({ item }: { item: CartItem }) {
  const setQuantity = useCartStore((state) => state.setQuantity)
  const [draft, setDraft] = useState(() => editableQuantity(item.quantity))
  const [invalid, setInvalid] = useState(false)

  useEffect(() => {
    setDraft(editableQuantity(item.quantity))
    setInvalid(false)
  }, [item.quantity])

  const commit = (): boolean => {
    if (draft.trim() === editableQuantity(item.quantity)) return true
    const ok = setQuantity(item.variant_id, draft)
    setInvalid(!ok)
    return ok
  }

  const handleKeyDown = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Enter') {
      e.preventDefault()
      if (commit()) focusSearchInput()
    } else if (e.key === 'Escape') {
      e.preventDefault()
      setDraft(editableQuantity(item.quantity))
      setInvalid(false)
      focusSearchInput()
    }
  }

  const fractional = isFractionalUnit(item.unit)
  return (
    <input
      type="text"
      inputMode={fractional ? 'decimal' : 'numeric'}
      className={`input sales-cart-qty-input${invalid ? ' is-invalid' : ''}`}
      aria-label={`Cantidad de ${item.display_name}`}
      title={fractional ? 'Hasta 3 decimales' : 'Solo cantidades enteras'}
      value={draft}
      onChange={(e) => {
        setDraft(e.target.value)
        setInvalid(false)
      }}
      onKeyDown={handleKeyDown}
      onBlur={() => {
        if (!commit()) setDraft(editableQuantity(item.quantity))
      }}
    />
  )
}

function CartRow({ item }: { item: CartItem }) {
  const increment = useCartStore((state) => state.increment)
  const decrement = useCartStore((state) => state.decrement)
  const remove = useCartStore((state) => state.remove)

  return (
    <tr>
      <td className="sales-cart-barcode">{item.barcode ?? '—'}</td>
      <td>{item.display_name}</td>
      <td>
        <div className="sales-cart-qty">
          <button
            type="button"
            className="sales-cart-qty-btn"
            aria-label="Restar uno"
            onMouseDown={keepSearchFocus}
            onClick={() => decrement(item.variant_id)}
          >
            −
          </button>
          <QuantityInput item={item} />
          <button
            type="button"
            className="sales-cart-qty-btn"
            aria-label="Sumar uno"
            onMouseDown={keepSearchFocus}
            onClick={() => increment(item.variant_id)}
          >
            +
          </button>
          {isFractionalUnit(item.unit) && <span className="sales-cart-unit">{item.unit}</span>}
        </div>
      </td>
      <td className="text-right">{formatMoney(item.unit_price)}</td>
      <td className="text-right sales-cart-subtotal">{formatMoney(lineSubtotal(item))}</td>
      <td className="text-center">
        <button
          type="button"
          className="sales-cart-remove"
          aria-label={`Quitar ${item.display_name}`}
          title="Quitar"
          onMouseDown={keepSearchFocus}
          onClick={() => remove(item.variant_id)}
        >
          ✕
        </button>
      </td>
    </tr>
  )
}

export function CartTable() {
  const items = useCartStore((state) => state.items)
  const totals = cartTotals(items)

  return (
    <section className="card sales-card sales-cart">
      <h2 className="sales-card-title">Productos agregados</h2>
      <div className="sales-table-scroll">
        <table className="table">
          <thead>
            <tr>
              <th>Código</th>
              <th>Producto</th>
              <th className="text-center">Cantidad</th>
              <th className="text-right">P. unitario</th>
              <th className="text-right">Total</th>
              <th aria-label="Acciones" />
            </tr>
          </thead>
          <tbody>
            {items.length === 0 ? (
              <tr>
                <td colSpan={6} className="table-empty">
                  Sin productos. Escaneá un código o buscá por nombre.
                </td>
              </tr>
            ) : (
              items.map((item) => <CartRow key={item.variant_id} item={item} />)
            )}
          </tbody>
        </table>
      </div>
      <p className="sales-card-footer">
        {totals.lines} {totals.lines === 1 ? 'producto agregado' : 'productos agregados'} •{' '}
        {formatQuantity(totals.units)} unidades totales
      </p>
    </section>
  )
}
