/** Helpers de presentación del historial de caja (signo de montos). Las fechas están en `shared/lib/dates`. */

/** `true` si el monto (texto decimal) es negativo. */
export function isNegative(amount: string): boolean {
  return amount.trim().startsWith('-')
}

/** Clase de color según el signo del monto: verde si es ≥ 0, rojo si es negativo. */
export function signClass(amount: string | null): string {
  if (amount === null) return ''
  return isNegative(amount) ? 'cash-history-negative' : 'cash-history-positive'
}
