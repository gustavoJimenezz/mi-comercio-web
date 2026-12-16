/**
 * Cierre de caja con confirmación (`POST /api/cash/close`).
 *
 * Al abrir se resincroniza el estado de caja (ej. ventas anuladas desde el historial u otra terminal).
 * Paso 1: muestra el efectivo esperado, pide el efectivo contado y previsualiza la diferencia.
 * Paso 2: muestra el arqueo y la rentabilidad calculados por el servidor; "Aceptar" resincroniza
 * el estado de caja, con lo que `CashGate` vuelve a exigir la apertura.
 * Enter confirma, Esc cancela (solo en el paso 1).
 */

import { Fragment, useEffect, useState, type FormEvent } from 'react'
import { Modal } from '../../../shared/components/Modal'
import { parseScaled, toDecimalString } from '../../../shared/lib/decimal'
import { formatMoney } from '../../../shared/lib/format'
import { ApiError } from '../../../shared/lib/httpClient'
import { useCashStore } from '../hooks/useCashStore'
import type { CashCloseResponse } from '../types'
import './CloseCashModal.css'

const MONEY_SCALE = 2

/** Monto del servidor (puede ser negativo) → centavos. `null` si no es numérico. */
function toSignedCents(amount: string): number | null {
  const value = amount.trim()
  const negative = value.startsWith('-')
  const cents = parseScaled(negative ? value.slice(1) : value, MONEY_SCALE)
  if (cents === null) return null
  return negative ? -cents : cents
}

/** Clase de color según el signo: verde si es ≥ 0 (sobrante), rojo si es negativo (faltante). */
function differenceClass(cents: number): string {
  return cents < 0 ? 'cash-close-negative' : 'cash-close-positive'
}

interface CloseCashModalProps {
  /** Cierra el modal sin cerrar la caja, o después de aceptar el resultado. */
  onClose: () => void
  /** Si hay productos en el carrito, se avisa antes de confirmar. */
  hasPendingItems?: boolean
}

export function CloseCashModal({ onClose, hasPendingItems = false }: CloseCashModalProps) {
  const state = useCashStore((s) => s.state)
  const close = useCashStore((s) => s.close)
  const refresh = useCashStore((s) => s.refresh)

  const expectedCash = state?.expected_cash ?? '0.00'
  const [amount, setAmount] = useState(expectedCash)
  const [amountEdited, setAmountEdited] = useState(false)
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [result, setResult] = useState<CashCloseResponse | null>(null)

  // Trae el efectivo esperado al día; el monto contado lo sigue mientras el usuario no lo edite.
  useEffect(() => {
    void refresh()
  }, [refresh])
  useEffect(() => {
    if (!amountEdited) setAmount(expectedCash)
  }, [expectedCash, amountEdited])

  const cents = parseScaled(amount, MONEY_SCALE)
  const expectedCents = toSignedCents(expectedCash)
  const previewDiff = cents !== null && expectedCents !== null ? cents - expectedCents : null

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    if (cents === null || submitting) return
    setError('')
    setSubmitting(true)
    try {
      setResult(await close(toDecimalString(cents, MONEY_SCALE)))
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'No se pudo cerrar la caja.')
      setSubmitting(false)
    }
  }

  const finish = () => {
    onClose()
    void refresh()
  }

  if (result) {
    const diffCents = toSignedCents(result.cash_difference) ?? 0
    return (
      <Modal title="Caja cerrada" size="sm" dismissible={false}>
        <dl className="cash-close-list">
          <dt>Ventas ({result.total_sales_count})</dt>
          <dd>{formatMoney(result.total_sales)}</dd>
          {result.totals_by_payment_method.map((m) => (
            <Fragment key={m.code}>
              <dt className="cash-close-sub">{m.name}</dt>
              <dd className="cash-close-sub">{formatMoney(m.total)}</dd>
            </Fragment>
          ))}
          <dt>Efectivo esperado</dt>
          <dd>{formatMoney(result.expected_cash)}</dd>
          <dt>Efectivo contado</dt>
          <dd>{formatMoney(result.closing_amount)}</dd>
          <dt>Diferencia</dt>
          <dd className={differenceClass(diffCents)}>{formatMoney(result.cash_difference)}</dd>
          <dt>Ganancia bruta</dt>
          <dd>{formatMoney(result.gross_profit)}</dd>
          <dt>Gastos</dt>
          <dd>{formatMoney(result.expenses_total)}</dd>
          <dt>Ganancia neta</dt>
          <dd className="cash-close-strong">{formatMoney(result.net_profit)}</dd>
        </dl>
        <button type="button" className="btn btn-primary btn-full btn-lg" autoFocus onClick={finish}>
          Aceptar (Enter)
        </button>
      </Modal>
    )
  }

  return (
    <Modal title="Cerrar caja" size="sm" onClose={onClose} dismissible={!submitting}>
      <form onSubmit={(e) => void submit(e)}>
        <p className="cash-close-hint">
          ¿Confirmás el cierre de la caja? Después de cerrarla hay que abrir una nueva para seguir vendiendo.
        </p>
        {hasPendingItems && (
          <div className="msg msg-error">Hay productos en el carrito sin cobrar.</div>
        )}
        <dl className="cash-close-list">
          <dt>Efectivo esperado</dt>
          <dd>{formatMoney(expectedCash)}</dd>
        </dl>
        <div className="form-group">
          <label className="form-label" htmlFor="cash-closing-amount">Efectivo contado ($)</label>
          <input
            id="cash-closing-amount"
            type="text"
            inputMode="decimal"
            className="input input-lg"
            autoComplete="off"
            autoFocus
            onFocus={(e) => e.target.select()}
            value={amount}
            onChange={(e) => {
              setAmountEdited(true)
              setAmount(e.target.value)
            }}
          />
        </div>
        {cents === null && <div className="msg msg-error">Monto inválido (hasta 2 decimales).</div>}
        {previewDiff !== null && (
          <p className="cash-close-diff">
            Diferencia:{' '}
            <strong className={differenceClass(previewDiff)}>
              {formatMoney(toDecimalString(previewDiff, MONEY_SCALE))}
            </strong>
            {previewDiff > 0 && ' (sobrante)'}
            {previewDiff < 0 && ' (faltante)'}
          </p>
        )}
        {error && <div className="msg msg-error" role="alert">{error}</div>}
        <div className="cash-close-actions">
          <button type="button" className="btn btn-secondary btn-lg" onClick={onClose} disabled={submitting}>
            Cancelar (Esc)
          </button>
          <button type="submit" className="btn btn-danger btn-lg" disabled={cents === null || submitting}>
            {submitting ? 'Cerrando…' : 'Cerrar caja (Enter)'}
          </button>
        </div>
      </form>
    </Modal>
  )
}
