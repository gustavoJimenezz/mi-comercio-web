/**
 * Modal de cobro (F4): total, medio de pago y, en efectivo, monto entregado y vuelto.
 * Enter confirma la venta, Esc cancela (el carrito queda intacto) y ↑/↓ cambian el medio de pago.
 */

import { useCallback, useEffect, useRef, type KeyboardEvent } from 'react'
import { Modal } from '../../../shared/components/Modal'
import { formatMoney } from '../../../shared/lib/format'
import { useCheckout, type CheckoutResult } from '../hooks/useCheckout'
import { focusSearchInput } from '../lib/searchFocus'

interface CheckoutModalProps {
  onClose: () => void
  /** Se llama tras registrar la venta (el carrito ya quedó vacío). */
  onSuccess: (result: CheckoutResult) => void
}

export function CheckoutModal({ onClose, onSuccess }: CheckoutModalProps) {
  const checkout = useCheckout(onSuccess)
  const { isCash, methodId } = checkout
  const receivedRef = useRef<HTMLInputElement>(null)
  const confirmRef = useRef<HTMLButtonElement>(null)

  // Al elegir medio: en efectivo se enfoca y selecciona el monto (para pisarlo al escribir);
  // en el resto, el botón de confirmar (Enter cobra el total exacto).
  useEffect(() => {
    if (methodId === null) return
    if (isCash) receivedRef.current?.select()
    else confirmRef.current?.focus()
  }, [isCash, methodId])

  const handleClose = useCallback(() => {
    onClose()
    focusSearchInput()
  }, [onClose])

  const handleKeyDown = (e: KeyboardEvent<HTMLFormElement>) => {
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault()
      checkout.cycleMethod(e.key === 'ArrowDown' ? 1 : -1)
    }
  }

  return (
    <Modal title="Confirmar venta" size="sm" onClose={checkout.submitting ? undefined : handleClose}>
      <form
        className="checkout"
        onKeyDown={handleKeyDown}
        onSubmit={(e) => {
          e.preventDefault()
          void checkout.confirm()
        }}
      >
        <div className="checkout-total">
          <span>Total a cobrar</span>
          <span className="checkout-total-amount">{formatMoney(checkout.total)}</span>
        </div>

        <div className="form-group">
          <span className="form-label">Medio de pago (↑/↓)</span>
          {checkout.methodsStatus === 'error' ? (
            <div className="msg msg-error">
              {checkout.methodsError}{' '}
              <button type="button" className="btn btn-sm btn-danger-ghost" onClick={() => void checkout.reloadMethods()}>
                Reintentar
              </button>
            </div>
          ) : (
            <div className="checkout-methods" role="radiogroup" aria-label="Medio de pago">
              {checkout.methods.length === 0 && <span className="checkout-hint">Cargando medios de pago…</span>}
              {checkout.methods.map((m) => (
                <button
                  key={m.id}
                  type="button"
                  role="radio"
                  aria-checked={m.id === methodId}
                  className={`btn btn-sm ${m.id === methodId ? 'btn-primary' : 'btn-secondary'}`}
                  onClick={() => checkout.selectMethod(m.id)}
                >
                  {m.name}
                </button>
              ))}
            </div>
          )}
        </div>

        {isCash && (
          <>
            <div className="form-group">
              <label className="form-label" htmlFor="checkout-received">Monto entregado ($)</label>
              <input
                id="checkout-received"
                ref={receivedRef}
                type="text"
                inputMode="decimal"
                className="input input-lg checkout-received"
                autoComplete="off"
                value={checkout.received}
                onChange={(e) => checkout.setReceived(e.target.value)}
              />
            </div>
            <div className={`checkout-change${checkout.insufficient ? ' is-insufficient' : ''}`}>
              <span>Vuelto</span>
              <span className="checkout-change-amount">
                {checkout.insufficient ? 'Monto insuficiente' : formatMoney(checkout.change)}
              </span>
            </div>
          </>
        )}

        {checkout.error && <div className="msg msg-error" role="alert">{checkout.error}</div>}

        <div className="checkout-actions">
          <button type="button" className="btn btn-secondary" disabled={checkout.submitting} onClick={handleClose}>
            Cancelar (Esc)
          </button>
          <button ref={confirmRef} type="submit" className="btn btn-success" disabled={!checkout.canConfirm}>
            {checkout.submitting ? 'Registrando…' : 'Confirmar venta (Enter)'}
          </button>
        </div>
      </form>
    </Modal>
  )
}
