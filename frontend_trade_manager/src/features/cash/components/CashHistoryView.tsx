/**
 * Admin › Historial de caja: cajas abiertas en un rango de fechas (`GET /api/cash/history`),
 * con resumen de las fechas elegidas y tabla por caja. Al elegir una fila se muestra su detalle.
 */

import { useEffect, useMemo, useState, type FormEvent, type KeyboardEvent } from 'react'
import { sumMoney } from '../../../shared/lib/decimal'
import { formatMoney } from '../../../shared/lib/format'
import { useCashHistory } from '../hooks/useCashHistory'
import { formatDateTime, monthStart, toLocalDate } from '../../../shared/lib/dates'
import { signClass } from '../lib/format'
import type { CashHistoryItem } from '../types'
import { CashCloseDetail } from './CashCloseDetail'
import './CashHistoryView.css'

export function CashHistoryView() {
  const [start, setStart] = useState(monthStart)
  const [end, setEnd] = useState(() => toLocalDate(new Date()))
  const [selected, setSelected] = useState<CashHistoryItem | null>(null)
  const { closes, status, error, search } = useCashHistory()
  const loading = status === 'loading'

  // Carga inicial con el rango por defecto (inicio de mes → hoy); luego solo se consulta con "Consultar".
  useEffect(() => {
    void search(monthStart(), toLocalDate(new Date()))
  }, [search])

  const totalSales = useMemo(() => sumMoney(closes.map((c) => c.total_sales)), [closes])
  const totalNetProfit = useMemo(
    () => sumMoney(closes.flatMap((c) => (c.net_profit !== null ? [c.net_profit] : []))),
    [closes],
  )

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault()
    void search(start, end)
  }

  const handleRowKeyDown = (e: KeyboardEvent<HTMLTableRowElement>, close: CashHistoryItem) => {
    if (e.key === 'Enter') setSelected(close)
  }

  if (selected) return <CashCloseDetail close={selected} onBack={() => setSelected(null)} />

  return (
    <section className="cash-history">
      <header className="cash-history-header">
        <h2 className="cash-history-title">Historial de caja</h2>
        <form className="cash-history-filters" onSubmit={handleSubmit}>
          <input
            type="date"
            className="input cash-history-date"
            aria-label="Desde"
            value={start}
            max={end}
            required
            onChange={(e) => setStart(e.target.value)}
          />
          <span className="cash-history-arrow">→</span>
          <input
            type="date"
            className="input cash-history-date"
            aria-label="Hasta"
            value={end}
            min={start}
            required
            onChange={(e) => setEnd(e.target.value)}
          />
          <button type="submit" className="btn btn-secondary" disabled={loading}>
            {loading ? 'Consultando…' : 'Consultar'}
          </button>
        </form>
      </header>

      {error && (
        <div className="msg msg-error" role="alert">
          {error}
        </div>
      )}

      <div className="cash-history-summary">
        <div className="card cash-history-stat">
          <span className="cash-history-stat-label">Cajas encontradas</span>
          <span className="cash-history-stat-value">{closes.length}</span>
        </div>
        <div className="card cash-history-stat">
          <span className="cash-history-stat-label">Ventas totales</span>
          <span className="cash-history-stat-value cash-history-positive">{formatMoney(totalSales)}</span>
        </div>
        <div className="card cash-history-stat">
          <span className="cash-history-stat-label">Ganancia neta total</span>
          <span className={`cash-history-stat-value ${signClass(totalNetProfit)}`}>
            {formatMoney(totalNetProfit)}
          </span>
        </div>
      </div>

      <div className="card cash-history-table-wrap">
        <table className="table">
          <thead>
            <tr>
              <th>#</th>
              <th>Apertura</th>
              <th>Cierre</th>
              <th>Cajero</th>
              <th>Estado</th>
              <th className="text-right">Monto inicial</th>
              <th className="text-right">Total ventas</th>
              <th className="text-right">Ganancia neta</th>
              <th className="text-right">Margen</th>
              <th className="text-right">Diferencia</th>
            </tr>
          </thead>
          <tbody>
            {closes.length === 0 ? (
              <tr>
                <td colSpan={10} className="table-empty">
                  {loading ? 'Cargando…' : 'No hay cajas entre las fechas elegidas'}
                </td>
              </tr>
            ) : (
              closes.map((c) => (
                <tr
                  key={c.id}
                  className="cash-history-row"
                  tabIndex={0}
                  title="Ver detalle"
                  onClick={() => setSelected(c)}
                  onKeyDown={(e) => handleRowKeyDown(e, c)}
                >
                  <td className="cash-history-mono cash-history-id">#{c.id}</td>
                  <td className="cash-history-mono">{formatDateTime(c.opened_at)}</td>
                  <td className="cash-history-mono">{formatDateTime(c.closed_at)}</td>
                  <td>{c.user_name ?? '—'}</td>
                  <td>
                    <span className={`badge ${c.is_open ? 'cash-history-badge-open' : ''}`}>
                      {c.is_open ? 'Abierta' : 'Cerrada'}
                    </span>
                  </td>
                  <td className="text-right cash-history-mono">{formatMoney(c.opening_amount)}</td>
                  <td className="text-right cash-history-mono cash-history-positive">{formatMoney(c.total_sales)}</td>
                  <td className={`text-right cash-history-mono ${signClass(c.net_profit)}`}>
                    {c.net_profit !== null ? formatMoney(c.net_profit) : '—'}
                  </td>
                  <td className="text-right cash-history-mono">
                    {c.margin_percent !== null ? `${c.margin_percent.replace('.', ',')} %` : '—'}
                  </td>
                  <td className={`text-right cash-history-mono ${signClass(c.cash_difference)}`}>
                    {c.cash_difference !== null ? formatMoney(c.cash_difference) : '—'}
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
