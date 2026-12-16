/**
 * Admin › Historial de ventas: ventas de un día (`GET /api/sales?date=`), incluidas las anuladas.
 * Muestra quién registró cada venta y, si fue anulada, quién la anuló.
 * Clic/Enter en una fila despliega los productos vendidos y los pagos. Solo las ventas de la caja
 * abierta se pueden anular; al anular se refresca el estado de caja para el cierre.
 */

import { Fragment, useEffect, useMemo, useState, type KeyboardEvent } from 'react'
import type { SupervisorAuth } from '../../auth'
import { useCashStore } from '../../cash'
import { sumMoney } from '../../../shared/lib/decimal'
import { formatTime, toLocalDate } from '../../../shared/lib/dates'
import { formatMoney, formatQuantity } from '../../../shared/lib/format'
import { useSalesHistory } from '../hooks/useSalesHistory'
import type { SaleHistoryItem, SaleHistoryLine } from '../types'
import { CancelSaleModal } from './CancelSaleModal'
import './SalesHistoryView.css'

const DEFAULT_LABEL = 'Estándar'
const COLUMNS = 6
/** Nombre a mostrar cuando la operación es anterior a la auditoría por usuario. */
const UNKNOWN_USER = '—'

function lineName(line: SaleHistoryLine): string {
  return line.label && line.label !== DEFAULT_LABEL ? `${line.product_name} — ${line.label}` : line.product_name
}

function paymentSummary(sale: SaleHistoryItem): string {
  if (sale.payments.length === 1) return sale.payments[0].payment_method_name ?? 'Medio eliminado'
  return 'Mixto'
}

export function SalesHistoryView() {
  const [date, setDate] = useState(() => toLocalDate(new Date()))
  const [expanded, setExpanded] = useState<string | null>(null)
  const [toCancel, setToCancel] = useState<SaleHistoryItem | null>(null)
  const { sales, status, error, load, cancel } = useSalesHistory()
  const openCashCloseId = useCashStore((s) => (s.state?.is_open ? s.state.id : null))
  const loading = status === 'loading'

  useEffect(() => {
    setExpanded(null)
    if (date) void load(date)
  }, [date, load])

  const activeSales = useMemo(() => sales.filter((s) => !s.is_cancelled), [sales])
  const total = useMemo(() => sumMoney(activeSales.map((s) => s.total_amount)), [activeSales])
  const cancelledCount = sales.length - activeSales.length

  const toggle = (saleId: string) => setExpanded((current) => (current === saleId ? null : saleId))

  const handleRowKeyDown = (e: KeyboardEvent<HTMLTableRowElement>, saleId: string) => {
    if (e.key === 'Enter') toggle(saleId)
  }

  const confirmCancel = async (saleId: string, supervisor?: SupervisorAuth) => {
    await cancel(saleId, supervisor)
    setToCancel(null)
  }

  return (
    <section className="sales-history">
      <header className="sales-history-header">
        <h2 className="sales-history-title">Historial de ventas</h2>
        <input
          type="date"
          className="input sales-history-date"
          aria-label="Fecha"
          value={date}
          required
          onChange={(e) => setDate(e.target.value)}
        />
      </header>

      {error && (
        <div className="msg msg-error" role="alert">
          {error}
        </div>
      )}

      <div className="sales-history-summary">
        <div className="card sales-history-stat">
          <span className="sales-history-stat-label">Ventas</span>
          <span className="sales-history-stat-value">{activeSales.length}</span>
        </div>
        <div className="card sales-history-stat">
          <span className="sales-history-stat-label">Total vendido</span>
          <span className="sales-history-stat-value sales-history-positive">{formatMoney(total)}</span>
        </div>
        <div className="card sales-history-stat">
          <span className="sales-history-stat-label">Anuladas</span>
          <span className={`sales-history-stat-value ${cancelledCount > 0 ? 'sales-history-negative' : ''}`}>
            {cancelledCount}
          </span>
        </div>
      </div>

      <div className="card sales-history-table-wrap">
        <table className="table">
          <thead>
            <tr>
              <th>Hora</th>
              <th>Cajero</th>
              <th>Medio de pago</th>
              <th>Productos</th>
              <th className="text-right">Total</th>
              <th className="text-right" aria-label="Detalle" />
            </tr>
          </thead>
          <tbody>
            {sales.length === 0 ? (
              <tr>
                <td colSpan={COLUMNS} className="table-empty">
                  {loading ? 'Cargando…' : 'No hay ventas en la fecha elegida'}
                </td>
              </tr>
            ) : (
              sales.map((sale) => {
                const isOpen = expanded === sale.id
                const canCancel = !sale.is_cancelled && sale.cash_close_id === openCashCloseId
                return (
                  <Fragment key={sale.id}>
                    <tr
                      className={`sales-history-row${sale.is_cancelled ? ' sales-history-row-cancelled' : ''}`}
                      tabIndex={0}
                      aria-expanded={isOpen}
                      title={isOpen ? 'Ocultar detalle' : 'Ver productos'}
                      onClick={() => toggle(sale.id)}
                      onKeyDown={(e) => handleRowKeyDown(e, sale.id)}
                    >
                      <td className="sales-history-mono">
                        <span className="sales-history-strike">{formatTime(sale.timestamp)}</span>
                        {sale.is_cancelled && <span className="badge sales-history-badge-cancelled">Anulada</span>}
                      </td>
                      <td>{sale.user_name ?? UNKNOWN_USER}</td>
                      <td>{paymentSummary(sale)}</td>
                      <td className="sales-history-secondary">
                        {sale.items.length} {sale.items.length === 1 ? 'producto' : 'productos'}
                      </td>
                      <td className="text-right sales-history-mono sales-history-total">
                        <span className="sales-history-strike">{formatMoney(sale.total_amount)}</span>
                      </td>
                      <td className="text-right sales-history-secondary sales-history-toggle">
                        {isOpen ? '▲ ocultar' : '▼ detalle'}
                      </td>
                    </tr>
                    {isOpen && (
                      <tr className="sales-history-detail-row">
                        <td colSpan={COLUMNS}>
                          <SaleDetail
                            sale={sale}
                            canCancel={canCancel}
                            onCancel={() => setToCancel(sale)}
                          />
                        </td>
                      </tr>
                    )}
                  </Fragment>
                )
              })
            )}
          </tbody>
        </table>
      </div>

      {toCancel && (
        <CancelSaleModal sale={toCancel} onConfirm={confirmCancel} onClose={() => setToCancel(null)} />
      )}
    </section>
  )
}

interface SaleDetailProps {
  sale: SaleHistoryItem
  canCancel: boolean
  onCancel: () => void
}

function SaleDetail({ sale, canCancel, onCancel }: SaleDetailProps) {
  return (
    <div className={`sales-history-detail${sale.is_cancelled ? ' sales-history-detail-cancelled' : ''}`}>
      <table className="sales-history-items">
        <thead>
          <tr>
            <th>Producto</th>
            <th className="text-right">Cantidad</th>
            <th className="text-right">P. unit.</th>
            <th className="text-right">Subtotal</th>
          </tr>
        </thead>
        <tbody>
          {sale.items.map((line, index) => (
            <tr key={`${line.variant_id}-${index}`}>
              <td>{lineName(line)}</td>
              <td className="text-right sales-history-mono">
                {formatQuantity(line.quantity)} {line.unit}
              </td>
              <td className="text-right sales-history-mono">{formatMoney(line.price_at_sale)}</td>
              <td className="text-right sales-history-mono">{formatMoney(line.subtotal)}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <div className="sales-history-detail-footer">
        <ul className="sales-history-payments">
          {sale.payments.map((p) => (
            <li key={p.payment_method_id}>
              {p.payment_method_name ?? 'Medio eliminado'}:{' '}
              <span className="sales-history-mono">{formatMoney(p.amount)}</span>
            </li>
          ))}
        </ul>
        {sale.is_cancelled ? (
          <span className="sales-history-note sales-history-negative">
            Anulada{sale.cancelled_by_name ? ` por ${sale.cancelled_by_name}` : ''}
            {sale.cancel_authorized_by_name ? ` (autorizó ${sale.cancel_authorized_by_name})` : ''} a las{' '}
            {sale.cancelled_at ? formatTime(sale.cancelled_at) : '—'}: stock repuesto
          </span>
        ) : canCancel ? (
          <button type="button" className="btn btn-danger-ghost" onClick={onCancel}>
            Anular venta
          </button>
        ) : (
          <span className="sales-history-note">Caja cerrada: no se puede anular</span>
        )}
      </div>
    </div>
  )
}
