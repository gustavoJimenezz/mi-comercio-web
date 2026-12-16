/** Llamadas HTTP de `/api/payment-methods` usadas por el cobro. */

import { httpClient } from '../../../shared/lib/httpClient'
import type { PaymentMethod } from '../types'

export const paymentMethodsService = {
  /** Medios de pago activos. */
  list: () => httpClient.get<PaymentMethod[]>('/payment-methods'),
}
