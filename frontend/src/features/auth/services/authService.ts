/** Llamadas HTTP de `/api/auth` y `/api/devices`. */

import { httpClient } from '../../../shared/lib/httpClient'
import type { AuthorizedDevice, DeviceStatus, LoginRequest, MeResponse, SessionUser, UserListItem } from '../types'

/** Las llamadas de la propia sesión manejan sus 401/423: no disparan `onAuthError`. */
const SESSION_CALL = { skipAuthNotify: true }

/** Ruta que inicia el login con Google (navegación completa, no `fetch`). Relativa a la ruta base. */
export const GOOGLE_LOGIN_URL = 'api/auth/google/login'

export const authService = {
  /** ¿Este navegador es un equipo autorizado? (público). */
  device: () => httpClient.get<DeviceStatus>('/auth/device', SESSION_CALL),

  /** Usuarios activos para elegir en el login (solo equipos autorizados). */
  listUsers: () => httpClient.get<UserListItem[]>('/auth/users', SESSION_CALL),

  /** Inicia sesión con PIN; el servidor setea la cookie. 401 PIN incorrecto, 429 bloqueado por intentos. */
  login: (body: LoginRequest) => httpClient.post<SessionUser>('/auth/login', body, SESSION_CALL),

  /** Cierra la sesión activa (el equipo sigue autorizado). */
  logout: () => httpClient.post<{ detail: string }>('/auth/logout', undefined, SESSION_CALL),

  /** Sesión activa (con `locked`). 401 sin sesión. */
  me: () => httpClient.get<MeResponse>('/auth/me', SESSION_CALL),

  /** Bloquea la pantalla. */
  lock: () => httpClient.post<void>('/auth/lock', undefined, SESSION_CALL),

  /** Desbloquea con el PIN del usuario de la sesión. */
  unlock: (pin: string) => httpClient.post<SessionUser>('/auth/unlock', { pin }, SESSION_CALL),

  /** Equipos autorizados (admin). */
  listDevices: () => httpClient.get<AuthorizedDevice[]>('/devices'),

  /** Revoca un equipo y cierra sus sesiones (admin). */
  revokeDevice: (id: number) => httpClient.delete<void>(`/devices/${id}`),
}
