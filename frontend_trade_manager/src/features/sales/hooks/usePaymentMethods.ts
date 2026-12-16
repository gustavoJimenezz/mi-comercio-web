/**
 * Medios de pago activos, cargados una sola vez por sesión de la app (Zustand).
 * Si la carga falla, `load()` vuelve a intentar en la próxima apertura del cobro.
 */

import { create } from 'zustand'
import { ApiError } from '../../../shared/lib/httpClient'
import { paymentMethodsService } from '../services/paymentMethodsService'
import type { PaymentMethod } from '../types'

type LoadStatus = 'idle' | 'loading' | 'ready' | 'error'

interface PaymentMethodsState {
  status: LoadStatus
  methods: PaymentMethod[]
  error: string
  /** Carga los medios si todavía no están cargados (o si falló la carga anterior). */
  load: () => Promise<void>
}

export const usePaymentMethods = create<PaymentMethodsState>((set, get) => ({
  status: 'idle',
  methods: [],
  error: '',

  load: async () => {
    const { status } = get()
    if (status === 'loading' || status === 'ready') return
    set({ status: 'loading', error: '' })
    try {
      const methods = await paymentMethodsService.list()
      set({ status: 'ready', methods: methods.filter((m) => m.is_active) })
    } catch (err) {
      set({
        status: 'error',
        error: err instanceof ApiError ? err.message : 'No se pudieron cargar los medios de pago.',
      })
    }
  },
}))
