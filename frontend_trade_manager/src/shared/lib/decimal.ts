/**
 * Aritmética decimal con enteros escalados (sin `parseFloat`).
 * Montos en centavos (escala 2) y cantidades en milésimas (escala 3),
 * con redondeo HALF_UP idéntico al del servidor.
 */

const DECIMAL_INPUT = /^(\d+)(?:[.,](\d*))?$/

/**
 * Texto decimal → entero escalado. Acepta `.` o `,` como separador.
 * Devuelve `null` si no es un número no negativo o tiene más decimales que `scale`.
 * Ej.: `parseScaled("1234.5", 2)` → `123450`.
 */
export function parseScaled(value: string, scale: number): number | null {
  const match = DECIMAL_INPUT.exec(value.trim())
  if (!match) return null
  const [, integer, decimals = ''] = match
  if (decimals.length > scale) return null
  return Number(integer + decimals.padEnd(scale, '0'))
}

/** Entero escalado → texto decimal con `scale` decimales. Ej.: `(123450, 2)` → `"1234.50"`. */
export function toDecimalString(scaled: number, scale: number): string {
  const sign = scaled < 0 ? '-' : ''
  const digits = String(Math.abs(scaled)).padStart(scale + 1, '0')
  const cut = digits.length - scale
  return `${sign}${digits.slice(0, cut)}.${digits.slice(cut)}`
}

/** Subtotal de línea en centavos: precio (centavos) × cantidad (milésimas), HALF_UP. */
export function lineSubtotalCents(priceCents: number, quantityMilli: number): number {
  return Math.floor((priceCents * quantityMilli + 500) / 1000)
}

const SIGNED_MONEY = /^(-?)(\d+)(?:\.(\d{1,2}))?$/

/**
 * Suma montos con signo (2 decimales) en centavos y devuelve el texto decimal.
 * Los valores no numéricos se ignoran. Ej.: `sumMoney(["10.50", "-3"])` → `"7.50"`.
 */
export function sumMoney(values: string[]): string {
  let cents = 0
  for (const value of values) {
    const match = SIGNED_MONEY.exec(value.trim())
    if (!match) continue
    const [, sign, integer, decimals = ''] = match
    const amount = Number(integer + decimals.padEnd(2, '0'))
    cents += sign ? -amount : amount
  }
  return toDecimalString(cents, 2)
}
