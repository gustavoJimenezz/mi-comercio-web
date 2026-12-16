/**
 * Acciones de la venta: consultar precio (F2), cobrar (F4) y cerrar o abrir caja (F9).
 * "Cobrar" se habilita solo cuando hay productos en el carrito. Si no hay caja abierta (el usuario
 * cerró la apertura sin abrirla), "Cerrar caja" pasa a ser "Abrir caja" y vuelve a mostrar la apertura.
 */

import { useCashStore } from '../../cash'
import { useCartStore } from '../hooks/useCartStore'

interface SaleActionsProps {
  /** Abre el modal "Consultar precio". */
  onPriceCheck: () => void
  /** Abre el modal de cobro. */
  onCheckout: () => void
  /** Abre la confirmación de cierre de caja. */
  onCloseCash: () => void
}

export function SaleActions({ onPriceCheck, onCheckout, onCloseCash }: SaleActionsProps) {
  const hasItems = useCartStore((state) => state.items.length > 0)
  const cashOpen = useCashStore((s) => s.state?.is_open ?? false)
  // Vuelve a consultar el estado: si la caja sigue cerrada, reaparece la apertura
  // (y si otra terminal ya la abrió, el panel queda habilitado).
  const refreshCash = useCashStore((s) => s.refresh)

  return (
    <section className="card sales-card sales-actions">
      <button
        type="button"
        className="btn btn-secondary btn-full btn-lg sales-action-btn"
        // mousedown con preventDefault: el buscador no pierde el foco antes de abrir el modal.
        onMouseDown={(e) => e.preventDefault()}
        onClick={onPriceCheck}
      >
        <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M20.59 13.41 13.42 20.58a2 2 0 0 1-2.83 0L2 12V2h10l8.59 8.59a2 2 0 0 1 0 2.82z" />
          <circle cx="7" cy="7" r="1.5" />
        </svg>
        [F2] Consultar precio
      </button>
      <button
        type="button"
        className="btn btn-success btn-full sales-checkout-btn"
        disabled={!hasItems}
        onClick={onCheckout}
      >
        [F4] Cobrar
      </button>
      <p className="sales-actions-hint">(Abre el modal para finalizar o cancelar la compra)</p>
      {cashOpen ? (
        <button
          type="button"
          className="btn btn-danger-ghost btn-full sales-close-cash-btn"
          onMouseDown={(e) => e.preventDefault()}
          onClick={onCloseCash}
        >
          [F9] Cerrar caja
        </button>
      ) : (
        <button
          type="button"
          className="btn btn-primary btn-full sales-close-cash-btn"
          onClick={() => void refreshCash()}
        >
          [F9] Abrir caja
        </button>
      )}
    </section>
  )
}
