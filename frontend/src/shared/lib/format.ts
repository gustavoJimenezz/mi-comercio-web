/**
 * Formato es-AR de montos y cantidades que llegan del backend como `string`.
 * Opera sobre el texto (sin `parseFloat`) para no perder precisión.
 */

const DECIMAL_PATTERN = /^(-?)(\d+)(?:\.(\d+))?$/

function groupThousands(integer: string): string {
  return integer.replace(/\B(?=(\d{3})+(?!\d))/g, '.')
}

/** "1234.5" → "$ 1.234,50". Si el valor no es numérico lo devuelve tal cual. */
export function formatMoney(amount: string): string {
  const match = DECIMAL_PATTERN.exec(amount.trim())
  if (!match) return amount
  const [, sign, integer, decimals = ''] = match
  // El backend envía montos con 2 decimales; solo se completa con ceros.
  return `${sign}$ ${groupThousands(integer)},${decimals.padEnd(2, '0').slice(0, 2)}`
}

/** "12.000" → "12"; "0.350" → "0,35". Quita ceros decimales sobrantes. */
export function formatQuantity(quantity: string): string {
  const match = DECIMAL_PATTERN.exec(quantity.trim())
  if (!match) return quantity
  const [, sign, integer, decimals = ''] = match
  const trimmed = decimals.replace(/0+$/, '')
  return `${sign}${groupThousands(integer)}${trimmed ? `,${trimmed}` : ''}`
}
