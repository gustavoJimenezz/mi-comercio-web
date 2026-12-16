/**
 * Orquesta el cobro de la venta en curso.
 *
 * - Un solo medio de pago por venta; por defecto el de código `CASH`.
 * - En efectivo, el monto entregado arranca en el total y el vuelto = entregado − total
 *   (solo se muestra; se envía `amount = total`, nunca lo entregado).
 * - Todo en centavos con enteros escalados (sin `parseFloat`).
 */

import { useCallback, useEffect, useState } from 'react'
import { parseScaled, toDecimalString } from '../../../shared/lib/decimal'
import { ApiError } from '../../../shared/lib/httpClient'
import { useCashStore } from '../../cash'
import { salesService } from '../services/salesService'
import type { SaleCreateRequest } from '../types'
import { cartTotals, useCartStore } from './useCartStore'
import { usePaymentMethods } from './usePaymentMethods'

export const CASH_CODE = 'CASH'
const MONEY_SCALE = 2
const HTTP_CONFLICT = 409

export interface CheckoutResult {
  /** Vuelto entregado (2 decimales); `"0.00"` si no fue en efectivo. */
  change: string
}

export function useCheckout(onSuccess: (result: CheckoutResult) => void) {
  const items = useCartStore((s) => s.items)
  const clearCart = useCartStore((s) => s.clear)
  const refreshCash = useCashStore((s) => s.refresh)
  const { status: methodsStatus, methods, error: methodsError, load } = usePaymentMethods()

  const total = cartTotals(items).total
  const totalCents = parseScaled(total, MONEY_SCALE) ?? 0

  const [methodId, setMethodId] = useState<number | null>(null)
  const [received, setReceived] = useState(total)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    void load()
  }, [load])

  // Al cargar los medios, se preselecciona Efectivo (o el primero si no hay CASH activo).
  useEffect(() => {
    if (methodId !== null || methods.length === 0) return
    setMethodId((methods.find((m) => m.code === CASH_CODE) ?? methods[0]).id)
  }, [methods, methodId])

  const method = methods.find((m) => m.id === methodId)
  const isCash = method?.code === CASH_CODE
  const receivedCents = parseScaled(received, MONEY_SCALE)
  const changeCents = isCash && receivedCents !== null ? receivedCents - totalCents : 0
  const insufficient = isCash && (receivedCents === null || receivedCents < totalCents)
  const canConfirm = method !== undefined && items.length > 0 && !insufficient && !submitting

  /** Cambia al medio anterior (`-1`) o siguiente (`+1`), en forma circular. */
  const cycleMethod = useCallback(
    (step: 1 | -1) => {
      if (methods.length === 0) return
      const index = methods.findIndex((m) => m.id === methodId)
      const next = (index + step + methods.length) % methods.length
      setMethodId(methods[next].id)
      setError('')
    },
    [methods, methodId],
  )

  const selectMethod = useCallback((id: number) => {
    setMethodId(id)
    setError('')
  }, [])

  const confirm = useCallback(async () => {
    if (!canConfirm || !method) return
    const request: SaleCreateRequest = {
      items: items.map((i) => ({ variant_id: i.variant_id, quantity: i.quantity })),
      payments: [{ payment_method_id: method.id, amount: total }],
    }
    setError('')
    setSubmitting(true)
    try {
      await salesService.create(request)
      clearCart()
      onSuccess({ change: toDecimalString(Math.max(changeCents, 0), MONEY_SCALE) })
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'No se pudo registrar la venta.')
      setSubmitting(false)
      // Sin caja abierta: se resincroniza para que aparezca la apertura de caja.
      if (err instanceof ApiError && err.status === HTTP_CONFLICT) void refreshCash()
    }
  }, [canConfirm, method, items, total, changeCents, clearCart, onSuccess, refreshCash])

  return {
    total,
    methods,
    methodsStatus,
    methodsError,
    reloadMethods: load,
    methodId,
    selectMethod,
    cycleMethod,
    isCash,
    received,
    setReceived,
    change: toDecimalString(changeCents, MONEY_SCALE),
    insufficient,
    canConfirm,
    submitting,
    error,
    confirm,
  }
}
