/** Contratos del perfil propio (`backend/docs/architecture/API-CONTRACT.md` §2, «Perfil propio»). */

/** Body de `POST /api/auth/me/verify-pin`. */
export interface VerifyPinRequest {
  pin: string
}

/** Body de `PUT /api/auth/me`: todo opcional salvo `current_pin`; lo omitido no cambia. */
export interface UpdateProfileRequest {
  /** PIN actual: el servidor lo verifica en cada guardado. */
  current_pin: string
  name?: string
  idle_timeout_minutes?: number
  /** PIN nuevo de 4 dígitos. */
  new_pin?: string
  /** `true` quita la foto. */
  remove_avatar?: boolean
}
