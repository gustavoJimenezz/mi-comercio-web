/**
 * Apertura de caja obligatoria para vender: sin caja abierta no se puede vender (`POST /api/sales` → 409).
 * Enter confirma. La "×" o Esc (`onDismiss`) cierran el modal sin abrir la caja.
 */

import { useState, type FormEvent } from 'react'
import { Modal } from '../../../shared/components/Modal'
import { parseScaled, toDecimalString } from '../../../shared/lib/decimal'
import { ApiError } from '../../../shared/lib/httpClient'
import { useCashStore } from '../hooks/useCashStore'

const MONEY_SCALE = 2

interface OpenCashModalProps {
  /** Sale sin abrir la caja (la "×" o Esc). */
  onDismiss: () => void
}

export function OpenCashModal({ onDismiss }: OpenCashModalProps) {
  const open = useCashStore((s) => s.open)
  const [amount, setAmount] = useState('0.00')
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  const cents = parseScaled(amount, MONEY_SCALE)

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    if (cents === null || submitting) return
    setError('')
    setSubmitting(true)
    try {
      await open(toDecimalString(cents, MONEY_SCALE))
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'No se pudo abrir la caja.')
      setSubmitting(false)
    }
  }

  return (
    <Modal title="Abrir caja" size="sm" onClose={onDismiss} dismissible={!submitting}>
      <form onSubmit={(e) => void submit(e)}>
        <p className="cash-open-hint">No hay una caja abierta. Ingresá el efectivo inicial para empezar a vender.</p>
        <div className="form-group">
          <label className="form-label" htmlFor="cash-opening-amount">Monto inicial ($)</label>
          <input
            id="cash-opening-amount"
            type="text"
            inputMode="decimal"
            className="input input-lg"
            autoComplete="off"
            autoFocus
            onFocus={(e) => e.target.select()}
            value={amount}
            onChange={(e) => setAmount(e.target.value)}
          />
        </div>
        {cents === null && <div className="msg msg-error">Monto inválido (hasta 2 decimales).</div>}
        {error && <div className="msg msg-error" role="alert">{error}</div>}
        <button type="submit" className="btn btn-primary btn-full btn-lg" disabled={cents === null || submitting}>
          {submitting ? 'Abriendo…' : 'Abrir caja (Enter)'}
        </button>
      </form>
    </Modal>
  )
}
