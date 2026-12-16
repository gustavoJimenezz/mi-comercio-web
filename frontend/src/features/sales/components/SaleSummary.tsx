/**
 * Resumen de la venta en curso: unidades, subtotal y total a pagar, derivados del carrito.
 */

import { formatMoney, formatQuantity } from '../../../shared/lib/format'
import { cartTotals, useCartStore } from '../hooks/useCartStore'

export function SaleSummary() {
  const items = useCartStore((state) => state.items)
  const totals = cartTotals(items)

  return (
    <section className="card sales-card sales-summary">
      <h2 className="sales-summary-title">Resumen de compra</h2>
      <p className="sales-summary-items">Ítems totales: {formatQuantity(totals.units)} unidades</p>

      <div className="sales-summary-row">
        <span>Subtotal</span>
        <span>{formatMoney(totals.total)}</span>
      </div>

      <div className="sales-summary-total">
        <span>Total a pagar</span>
        <span className="sales-summary-total-amount">{formatMoney(totals.total)}</span>
      </div>
    </section>
  )
}
