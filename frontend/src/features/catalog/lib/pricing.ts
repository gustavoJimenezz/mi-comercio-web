/**
 * Precio ↔ margen con enteros escalados (BigInt), igual que el servidor:
 * - precio = costo × (1 + margen / 100), a centavos con HALF_UP (`Price.apply_margin`).
 * - margen = (precio / costo − 1) × 100, a 4 decimales con HALF_UP (`margin_from_price`).
 */

import { parseScaled, toDecimalString } from '../../../shared/lib/decimal'

export const MONEY_SCALE = 2
export const MARGIN_SCALE = 4
export const DEFAULT_MARGIN = '30'

/** 100 % expresado con 4 decimales de margen (100 × 10⁴). */
const HUNDRED_PERCENT = 1_000_000n

/** División entera de no negativos con redondeo HALF_UP. */
function divHalfUp(numerator: bigint, denominator: bigint): bigint {
  return (numerator * 2n + denominator) / (denominator * 2n)
}

/** Precio de venta para un costo y un margen. `null` si alguno no es un número válido. */
export function priceFromMargin(cost: string, margin: string): string | null {
  const costCents = parseScaled(cost, MONEY_SCALE)
  const marginScaled = parseScaled(margin, MARGIN_SCALE)
  if (costCents === null || marginScaled === null) return null
  const cents = divHalfUp(BigInt(costCents) * (HUNDRED_PERCENT + BigInt(marginScaled)), HUNDRED_PERCENT)
  return toDecimalString(Number(cents), MONEY_SCALE)
}

/**
 * Margen que produce `price` a partir de `cost`.
 * `null` si algún valor es inválido, el costo es 0 o el precio es menor al costo (margen negativo).
 */
export function marginFromPrice(cost: string, price: string): string | null {
  const costCents = parseScaled(cost, MONEY_SCALE)
  const priceCents = parseScaled(price, MONEY_SCALE)
  if (costCents === null || priceCents === null || costCents === 0 || priceCents < costCents) return null
  const scaled = divHalfUp(BigInt(priceCents - costCents) * HUNDRED_PERCENT, BigInt(costCents))
  return toDecimalString(Number(scaled), MARGIN_SCALE)
}

/** "30.0000" → "30"; "12.5000" → "12.5". Para mostrar el margen en inputs y tablas. */
export function trimMargin(margin: string): string {
  return margin.includes('.') ? margin.replace(/\.?0+$/, '') : margin
}
