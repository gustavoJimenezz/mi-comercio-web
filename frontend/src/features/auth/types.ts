/** Contratos de `/api/auth` y `/api/devices` (`backend/docs/architecture/API-CONTRACT.md` §2 y §10). */

/** Valores de `UserRole` del backend (`domain/models/user.py`). */
export type UserRole = 'admin' | 'operator'

/** Respuesta de `GET /api/auth/device`. */
export interface DeviceStatus {
  authorized: boolean
  google_email: string | null
  /** Vencimiento de la autorización: después hay que volver a ingresar con Google. */
  expires_at: string | null
}

/** Ítem de `GET /api/auth/users`. */
export interface UserListItem {
  id: number
  name: string
  role: UserRole
  /** Ruta de la imagen del avatar (`null` = sin avatar). */
  avatar_url: string | null
}

/** Body de `POST /api/auth/login`. */
export interface LoginRequest {
  user_id: number
  pin: string
}

/** Respuesta de `POST /api/auth/login` y `POST /api/auth/unlock`. */
export interface SessionUser {
  user_id: number
  user_name: string
  user_role: UserRole
  /** Minutos sin actividad tras los que se bloquea la pantalla. */
  idle_timeout_minutes: number
  /** Ruta de la imagen del avatar (`null` = sin avatar). */
  avatar_url: string | null
}

/** Respuesta de `GET /api/auth/me`: la sesión, aunque esté bloqueada. */
export interface MeResponse extends SessionUser {
  locked: boolean
}

/** Administrador que autoriza una acción sensible de un operador (campo `supervisor` del body). */
export interface SupervisorAuth {
  user_id: number
  pin: string
}

/** Ítem de `GET /api/devices`. */
export interface AuthorizedDevice {
  id: number
  google_email: string
  label: string
  created_at: string
  last_seen_at: string
  /** Vencimiento de la autorización (`store_settings.device_auth_days` desde `created_at`). */
  expires_at: string
  /** `true` si es el navegador desde el que se consulta. */
  is_current: boolean
}
