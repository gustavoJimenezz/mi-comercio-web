/** Contratos de `/api/users` (`backend/docs/architecture/API-CONTRACT.md` §10). */

import type { UserRole } from '../auth'

/** Ítem de `GET /api/users` y respuesta de `POST`/`PUT /api/users`. */
export interface UserAdmin {
  id: number
  name: string
  role: UserRole
  is_active: boolean
  /** Minutos sin actividad tras los que se bloquea su pantalla. */
  idle_timeout_minutes: number
  /** Ruta de la imagen del avatar (`null` = sin avatar). Se cambia con `/api/users/{id}/avatar`. */
  avatar_url: string | null
}

/** Body de `POST /api/users`. */
export interface CreateUserRequest {
  name: string
  role: UserRole
  /** PIN de 4 dígitos. */
  pin: string
  idle_timeout_minutes: number
}

/** Body de `PUT /api/users/{id}`: los campos omitidos no cambian. */
export interface UpdateUserRequest {
  name?: string
  role?: UserRole
  pin?: string
  idle_timeout_minutes?: number
  is_active?: boolean
}
