/**
 * Llamadas HTTP del perfil propio (`/api/auth/me`). Un PIN incorrecto responde 403 (no 401),
 * así no se dispara el cierre de sesión de `httpClient`.
 */

import { httpClient } from '../../../shared/lib/httpClient'
import type { SessionUser } from '../../auth'
import type { UpdateProfileRequest, VerifyPinRequest } from '../types'

export const profileService = {
  /** Verifica el PIN actual. 403 incorrecto, 429 bloqueado por intentos. */
  verifyPin: (body: VerifyPinRequest) => httpClient.post<void>('/auth/me/verify-pin', body),

  /** Edita nombre, bloqueo de pantalla y PIN, o quita la foto. 400 nombre repetido o PIN inválido. */
  update: (body: UpdateProfileRequest) => httpClient.put<SessionUser>('/auth/me', body),

  /** Sube o reemplaza la foto (ya recortada). 400 si no es JPG/PNG/WEBP o supera 1 MB. */
  uploadAvatar: (image: Blob, currentPin: string) => {
    const form = new FormData()
    form.append('file', image, image.type === 'image/webp' ? 'avatar.webp' : 'avatar.jpg')
    form.append('current_pin', currentPin)
    return httpClient.postForm<SessionUser>('/auth/me/avatar', form)
  },
}
