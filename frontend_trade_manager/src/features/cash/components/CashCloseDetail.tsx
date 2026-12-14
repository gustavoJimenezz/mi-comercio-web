/**
 * Detalle de una caja del historial: horarios, ventas por medio de pago, rentabilidad,
 * conciliación de efectivo y movimientos manuales (`GET /api/cash/movements/{id}`), con el
 * usuario que abrió la caja y el que registró cada movimiento.
 * Los montos calculados (efectivo esperado, diferencia, ganancias) vienen del servidor.
 */

import { useEffect, type ReactNode } from 'react'
import { formatMoney } from '../../../shared/lib/format'
import { useCashMovements } from '../hooks/useCashHistory'
import { formatDate, formatDateTime, formatTime } from '../../../shared/lib/dates'
import { isNegative, signClass } from '../lib/format'
import type { CashHistoryItem, CashMovementType } from '../types'
import './CashCloseDetail.css'

const MOVEMENT_LABELS: Record<CashMovementType, string> = {
  INCOME: 'Ingreso',
  EXPENSE: 'Gasto',
  WITHDRAWAL: 'Retiro',
  SUPPLIER_PAYMENT: 'Pago a proveedor',
}

interface CashCloseDetailProps {
  close: CashHistoryItem
  /** Vuelve al listado (botón o Esc). */
  onBack: () => void
}

/** Monto formateado o "—" si es `null`. */
function money(amount: string | null): string {
  return amount !== null ? formatMoney(amount) : '—'
}

/** Monto con signo explícito: "+$ 100,00" / "-$ 50,00". */
function signedMoney(amount: string): string {
  return isNegative(amount) ? formatMoney(amount) : `+${formatMoney(amount)}`
}

interface RowProps {
  label: string
  children: ReactNode
  className?: string
}

function Row({ label, children, className = '' }: RowProps) {
  return (
    <div className={`cash-detail-row ${className}`}>
      <span>{label}</span>
      <span className="cash-history-mono">{children}</span>
    </div>
  )
}

export function CashCloseDetail({ close, onBack }: CashCloseDetailProps) {
  const { movements, status, error } = useCashMovements(close.id)
  const cashTotal = close.totals_by_payment_method.find((t) => t.code === 'CASH')?.total ?? '0.00'

  useEffect(() => {
    const handleKeyDown = (e: globalThis.KeyboardEvent) => {
      if (e.key === 'Escape') onBack()
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [onBack])

  return (
    <section className="cash-detail">
      <header className="cash-detail-header">
        <button type="button" className="btn btn-secondary" onClick={onBack}>
          ← Volver al listado
        </button>
        <div className="cash-detail-heading">
          <h2 className="cash-detail-title">Caja #{close.id}</h2>
          <span className="cash-detail-subtitle">
            {formatDate(close.opened_at)}{' '}
            <span className={`badge ${close.is_open ? 'cash-history-badge-open' : ''}`}>
              {close.is_open ? 'Abierta' : 'Cerrada'}
            </span>
          </span>
        </div>
      </header>

      <div className="cash-detail-grid">
        <div className="card cash-detail-section">
          <h3 className="cash-detail-section-title">Horarios</h3>
          <Row label="Abierta por">{close.user_name ?? '—'}</Row>
          <Row label="Apertura">{formatDateTime(close.opened_at)}</Row>
          <Row label="Cierre">{formatDateTime(close.closed_at)}</Row>
        </div>

        <div className="card cash-detail-section">
          <h3 className="cash-detail-section-title">Ventas por medio de pago</h3>
          {close.totals_by_payment_method.length === 0 ? (
            <p className="cash-detail-hint">Sin ventas cobradas.</p>
          ) : (
            close.totals_by_payment_method.map((t) => (
              <Row key={t.code} label={t.name}>
                {formatMoney(t.total)}
              </Row>
            ))
          )}
          <Row label="Total ventas" className="cash-detail-row-total">
            {formatMoney(close.total_sales)}
          </Row>
        </div>

        <div className="card cash-detail-section">
          <h3 className="cash-detail-section-title">Rentabilidad</h3>
          {close.is_open ? (
            <p className="cash-detail-hint">Disponible al cerrar la caja.</p>
          ) : (
            <>
              <Row label="Total vendido">{formatMoney(close.total_sales)}</Row>
              <Row label="(−) Costo de mercadería" className="cash-detail-row-muted">
                {money(close.total_cost_estimate)}
              </Row>
              <Row label="(=) Ganancia bruta" className={signClass(close.gross_profit)}>
                {money(close.gross_profit)}
              </Row>
              <Row label="(−) Gastos" className="cash-detail-row-muted">
                {money(close.expenses_total)}
              </Row>
              <Row label="(=) Ganancia neta" className={`cash-detail-row-total ${signClass(close.net_profit)}`}>
                {money(close.net_profit)}
              </Row>
              <Row label="Margen sobre ventas" className="cash-detail-row-muted">
                {close.margin_percent !== null ? `${close.margin_percent.replace('.', ',')} %` : '—'}
              </Row>
            </>
          )}
        </div>

        <div className="card cash-detail-section">
          <h3 className="cash-detail-section-title">Conciliación de efectivo</h3>
          <Row label="Monto inicial">{formatMoney(close.opening_amount)}</Row>
          <Row label="(+) Ventas en efectivo">{formatMoney(cashTotal)}</Row>
          <Row label="(±) Movimientos manuales" className={isNegative(close.movements_total) ? 'cash-history-negative' : ''}>
            {signedMoney(close.movements_total)}
          </Row>
          <Row label="(=) Efectivo esperado" className="cash-detail-row-total">
            {formatMoney(close.expected_cash)}
          </Row>
          <Row label="Efectivo contado">{money(close.closing_amount)}</Row>
          {close.cash_difference !== null && (
            <Row label="Diferencia" className={signClass(close.cash_difference)}>
              {signedMoney(close.cash_difference)} {isNegative(close.cash_difference) ? 'Faltante' : 'Sobrante'}
            </Row>
          )}
        </div>
      </div>

      <div className="card cash-detail-section">
        <h3 className="cash-detail-section-title">Movimientos manuales</h3>
        {error && (
          <div className="msg msg-error" role="alert">
            {error}
          </div>
        )}
        {status === 'loading' ? (
          <p className="cash-detail-hint">Cargando movimientos…</p>
        ) : status === 'ready' && movements.length === 0 ? (
          <p className="cash-detail-hint">Sin movimientos manuales.</p>
        ) : (
          movements.length > 0 && (
            <table className="table">
              <thead>
                <tr>
                  <th>Hora</th>
                  <th>Tipo</th>
                  <th>Descripción</th>
                  <th>Usuario</th>
                  <th className="text-right">Monto</th>
                </tr>
              </thead>
              <tbody>
                {movements.map((m) => (
                  <tr key={m.id}>
                    <td className="cash-history-mono">{formatTime(m.created_at)}</td>
                    <td>{MOVEMENT_LABELS[m.movement_type] ?? m.movement_type}</td>
                    <td>{m.description}</td>
                    <td>
                      {m.user_name ?? '—'}
                      {m.authorized_by_name && (
                        <span className="cash-detail-authorized"> (autorizó {m.authorized_by_name})</span>
                      )}
                    </td>
                    <td className={`text-right cash-history-mono ${signClass(m.amount)}`}>{signedMoney(m.amount)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )
        )}
      </div>
    </section>
  )
}
