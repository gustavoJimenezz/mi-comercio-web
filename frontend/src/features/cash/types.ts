/**
 * Tipos del feature de caja, derivados de `backend/docs/architecture/API-CONTRACT.md` §5.
 * Montos como `string` (2 decimales).
 */

/** Total cobrado con un medio de pago en la caja abierta. */
export interface PaymentMethodTotal {
  code: string
  name: string
  total: string
}

/** Estado de la caja (`CashStateResponse`). Sin caja abierta: `is_open: false` e `id: null`. */
export interface CashStateResponse {
  id: number | null
  is_open: boolean
  user_id: number | null
  opened_at: string | null
  opening_amount: string
  totals_by_payment_method: PaymentMethodTotal[]
  movements_total: string
  total_sales: string
  expected_cash: string
}

/** Body de `POST /api/cash/open`. */
export interface OpenCashRequest {
  opening_amount: string
}

/** Caja del historial (`GET /api/cash/history`). Los campos de cierre son `null` mientras está abierta. */
export interface CashHistoryItem {
  id: number
  user_id: number
  /** Usuario que abrió la caja. */
  user_name: string | null
  opened_at: string
  closed_at: string | null
  is_open: boolean
  opening_amount: string
  closing_amount: string | null
  totals_by_payment_method: PaymentMethodTotal[]
  movements_total: string
  total_sales: string
  expected_cash: string
  cash_difference: string | null
  gross_profit: string | null
  total_cost_estimate: string | null
  expenses_total: string | null
  net_profit: string | null
  margin_percent: string | null
}

/** Tipo de movimiento manual de caja. */
export type CashMovementType = 'INCOME' | 'EXPENSE' | 'WITHDRAWAL' | 'SUPPLIER_PAYMENT'

/** Movimiento manual de una caja (`GET /api/cash/movements/{cash_close_id}`). */
export interface CashMovement {
  id: number
  cash_close_id: number
  movement_type: CashMovementType
  amount: string
  description: string
  created_at: string
  /** Usuario que registró el movimiento. */
  user_name: string | null
  /** Administrador que autorizó el egreso de un operador (`null` si no hizo falta). */
  authorized_by_name: string | null
}

/** Body de `POST /api/cash/close`. */
export interface CloseCashRequest {
  closing_amount: string
}

/** Respuesta de `POST /api/cash/close`: arqueo y rentabilidad calculados en el servidor. */
export interface CashCloseResponse {
  id: number
  closed_at: string
  closing_amount: string
  totals_by_payment_method: PaymentMethodTotal[]
  total_sales: string
  expected_cash: string
  /** `closing_amount − expected_cash`: positivo = sobrante, negativo = faltante. */
  cash_difference: string
  total_cost_estimate: string
  gross_profit: string
  expenses_total: string
  net_profit: string
  margin_percent: string
  total_sales_count: number
}
