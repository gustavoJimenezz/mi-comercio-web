/**
 * Estado del carrito de la venta en curso (Zustand).
 *
 * Vive solo en el cliente: al cobrar se envían `variant_id` y `quantity`;
 * el servidor fija `price_at_sale`. Cantidades y montos se operan como
 * enteros escalados (milésimas / centavos), nunca con `parseFloat`.
 */

import { create } from 'zustand'
import { lineSubtotalCents, parseScaled, toDecimalString } from '../../../shared/lib/decimal'
import { isFractionalUnit } from '../../../shared/lib/units'
import type { CartItem, VariantResponse } from '../types'

const QTY_SCALE = 3
const MONEY_SCALE = 2
const ONE_UNIT_MILLI = 1000

interface CartState {
  items: CartItem[]
  /** Agrega la variante con cantidad 1, o suma 1 si ya está en el carrito. */
  addVariant: (variant: VariantResponse) => void
  /** Fija la cantidad desde texto del usuario. Devuelve `false` si no es válida. */
  setQuantity: (variantId: number, quantity: string) => boolean
  increment: (variantId: number) => void
  /** Resta 1; si la cantidad queda en 0 o menos, quita la línea. */
  decrement: (variantId: number) => void
  remove: (variantId: number) => void
  clear: () => void
}

function quantityMilli(item: CartItem): number {
  return parseScaled(item.quantity, QTY_SCALE) ?? 0
}

function withQuantity(item: CartItem, milli: number): CartItem {
  return { ...item, quantity: toDecimalString(milli, QTY_SCALE) }
}

/**
 * Valida una cantidad ingresada para la unidad dada.
 * Devuelve milésimas, o `null` si es inválida (no numérica, > 3 decimales,
 * o con fracción en una unidad entera). `0` es válido y significa "quitar".
 */
export function parseQuantityInput(value: string, unit: string): number | null {
  const milli = parseScaled(value, QTY_SCALE)
  if (milli === null) return null
  if (!isFractionalUnit(unit) && milli % ONE_UNIT_MILLI !== 0) return null
  return milli
}

export const useCartStore = create<CartState>((set, get) => ({
  items: [],

  addVariant: (variant) =>
    set((state) => {
      const existing = state.items.find((i) => i.variant_id === variant.variant_id)
      if (existing) {
        return {
          items: state.items.map((i) =>
            i === existing ? withQuantity(i, quantityMilli(i) + ONE_UNIT_MILLI) : i,
          ),
        }
      }
      const item: CartItem = {
        variant_id: variant.variant_id,
        barcode: variant.barcode,
        display_name: variant.display_name,
        unit: variant.unit,
        unit_price: variant.current_price,
        quantity: toDecimalString(ONE_UNIT_MILLI, QTY_SCALE),
      }
      // Lo último agregado queda arriba, a la vista del cajero.
      return { items: [item, ...state.items] }
    }),

  setQuantity: (variantId, quantity) => {
    const item = get().items.find((i) => i.variant_id === variantId)
    if (!item) return false
    const milli = parseQuantityInput(quantity, item.unit)
    if (milli === null) return false
    if (milli === 0) {
      get().remove(variantId)
      return true
    }
    set((state) => ({
      items: state.items.map((i) => (i.variant_id === variantId ? withQuantity(i, milli) : i)),
    }))
    return true
  },

  increment: (variantId) =>
    set((state) => ({
      items: state.items.map((i) =>
        i.variant_id === variantId ? withQuantity(i, quantityMilli(i) + ONE_UNIT_MILLI) : i,
      ),
    })),

  decrement: (variantId) =>
    set((state) => ({
      items: state.items.flatMap((i) => {
        if (i.variant_id !== variantId) return [i]
        const next = quantityMilli(i) - ONE_UNIT_MILLI
        return next > 0 ? [withQuantity(i, next)] : []
      }),
    })),

  remove: (variantId) =>
    set((state) => ({ items: state.items.filter((i) => i.variant_id !== variantId) })),

  clear: () => set({ items: [] }),
}))

function itemSubtotalCents(item: CartItem): number {
  const priceCents = parseScaled(item.unit_price, MONEY_SCALE) ?? 0
  return lineSubtotalCents(priceCents, quantityMilli(item))
}

/** Subtotal de una línea como texto con 2 decimales (redondeo HALF_UP). */
export function lineSubtotal(item: CartItem): string {
  return toDecimalString(itemSubtotalCents(item), MONEY_SCALE)
}

export interface CartTotals {
  lines: number
  /** Suma de cantidades (3 decimales). */
  units: string
  /** Suma de subtotales de línea ya redondeados (2 decimales). */
  total: string
}

/** Totales del carrito: total = suma de subtotales por línea, igual que el servidor. */
export function cartTotals(items: CartItem[]): CartTotals {
  let unitsMilli = 0
  let totalCents = 0
  for (const item of items) {
    unitsMilli += quantityMilli(item)
    totalCents += itemSubtotalCents(item)
  }
  return {
    lines: items.length,
    units: toDecimalString(unitsMilli, QTY_SCALE),
    total: toDecimalString(totalCents, MONEY_SCALE),
  }
}
