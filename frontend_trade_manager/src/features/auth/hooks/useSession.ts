/**
 * Estado global de la autenticación en dos capas (Zustand).
 *
 * - `checking`: consultando `/auth/device` y `/auth/me` al arrancar.
 * - `no-device`: el navegador no es un equipo autorizado → ingreso con Google.
 * - `anonymous`: equipo autorizado sin sesión → usuario + PIN.
 * - `authenticated`: sesión activa.
 * - `locked`: sesión vigente con la pantalla bloqueada → PIN del mismo usuario. La app sigue
 *   montada debajo del bloqueo, así no se pierde la venta en curso.
 */

import { create } from 'zustand'
import { ApiError, onAuthError } from '../../../shared/lib/httpClient'
import { authService } from '../services/authService'
import type { SessionUser } from '../types'

export type SessionStatus = 'checking' | 'no-device' | 'anonymous' | 'authenticated' | 'locked'

interface SessionState {
  status: SessionStatus
  user: SessionUser | null
  /** Email de la cuenta Google que autorizó el equipo. */
  deviceEmail: string | null
  /** Recupera el estado desde las cookies (al cargar la app). */
  restore: () => Promise<void>
  /** Vuelve a consultar el estado sin pasar por `checking` (no desmonta la app). */
  revalidate: () => Promise<void>
  /** Registra el usuario devuelto por un login exitoso. */
  setUser: (user: SessionUser) => void
  /** Bloquea la pantalla (inactividad o a pedido). */
  lock: () => Promise<void>
  /** Desbloquea con el PIN del usuario de la sesión. Lanza `ApiError` si falla. */
  unlock: (pin: string) => Promise<void>
  /** Cierra la sesión en el servidor y limpia el estado local. */
  logout: () => Promise<void>
}

type ResolvedState = Pick<SessionState, 'status' | 'user' | 'deviceEmail'>

/** Consulta equipo y sesión y devuelve el estado resultante. */
async function resolveState(): Promise<ResolvedState> {
  const device = await authService.device()
  if (!device.authorized) return { status: 'no-device', user: null, deviceEmail: null }
  try {
    const { locked, ...user } = await authService.me()
    return { status: locked ? 'locked' : 'authenticated', user, deviceEmail: device.google_email }
  } catch (err) {
    if (err instanceof ApiError && err.status === 401) {
      return { status: 'anonymous', user: null, deviceEmail: device.google_email }
    }
    throw err
  }
}

export const useSession = create<SessionState>((set, get) => ({
  status: 'checking',
  user: null,
  deviceEmail: null,

  restore: async () => {
    set({ status: 'checking' })
    try {
      set(await resolveState())
    } catch {
      // Sin conexión con el servidor: el login muestra el error de red con "Reintentar".
      set({ status: 'anonymous', user: null, deviceEmail: null })
    }
  },

  revalidate: async () => {
    try {
      set(await resolveState())
    } catch {
      // Error de red: se conserva el estado actual.
    }
  },

  setUser: (user) => set({ status: 'authenticated', user }),

  lock: async () => {
    if (get().status !== 'authenticated') return
    set({ status: 'locked' })
    try {
      await authService.lock()
    } catch {
      // El servidor igual bloquea la sesión por inactividad.
    }
  },

  unlock: async (pin) => {
    const user = await authService.unlock(pin)
    set({ status: 'authenticated', user })
  },

  logout: async () => {
    try {
      await authService.logout()
    } finally {
      set({ status: 'anonymous', user: null })
    }
  },
}))

// 423: el servidor bloqueó la sesión (inactividad). 401: sesión o equipo inválidos, o un PIN de
// supervisor incorrecto; se revalida contra el servidor para saber cuál de los casos es.
onAuthError((status) => {
  const session = useSession.getState()
  if (status === 423) {
    if (session.status === 'authenticated') useSession.setState({ status: 'locked' })
    return
  }
  if (session.status === 'authenticated' || session.status === 'locked') void session.revalidate()
})
