/**
 * Estado global de la caja (Zustand).
 *
 * `unknown` hasta la primera consulta; `ready` con `state` cargado; `error` si no se pudo consultar.
 * Otros features (ej. cobro ante un 409) llaman a `refresh()` para resincronizar.
 * `openPromptDismissed` indica que el usuario cerró la apertura de caja sin abrirla; cada `refresh()`
 * lo limpia, así la apertura vuelve a pedirse cuando hace falta (ej. al intentar cobrar).
 */

import { create } from 'zustand'
import { cashService } from '../services/cashService'
import type { CashCloseResponse, CashStateResponse } from '../types'

export type CashStatus = 'unknown' | 'ready' | 'error'

interface CashStore {
  status: CashStatus
  state: CashStateResponse | null
  /** `true` si el usuario cerró la apertura de caja sin abrirla. */
  openPromptDismissed: boolean
  /** Oculta la apertura de caja hasta la próxima consulta del estado. */
  dismissOpenPrompt: () => void
  /** Consulta `GET /api/cash/state`. */
  refresh: () => Promise<void>
  /** Abre la caja con el monto inicial (2 decimales). Propaga `ApiError` si falla. */
  open: (openingAmount: string) => Promise<void>
  /**
   * Cierra la caja con el efectivo contado (2 decimales) y devuelve el arqueo.
   * No actualiza `state`: quien llama ejecuta `refresh()` tras mostrar el resultado,
   * para que la apertura obligatoria no tape el resumen. Propaga `ApiError` si falla.
   */
  close: (closingAmount: string) => Promise<CashCloseResponse>
  /** Limpia el estado (al cerrar sesión). */
  reset: () => void
}

export const useCashStore = create<CashStore>((set) => ({
  status: 'unknown',
  state: null,
  openPromptDismissed: false,

  dismissOpenPrompt: () => set({ openPromptDismissed: true }),

  refresh: async () => {
    try {
      const state = await cashService.getState()
      set({ status: 'ready', state, openPromptDismissed: false })
    } catch {
      set({ status: 'error', openPromptDismissed: false })
    }
  },

  open: async (openingAmount) => {
    const state = await cashService.open({ opening_amount: openingAmount })
    set({ status: 'ready', state })
  },

  close: (closingAmount) => cashService.close({ closing_amount: closingAmount }),

  reset: () => set({ status: 'unknown', state: null, openPromptDismissed: false }),
}))
