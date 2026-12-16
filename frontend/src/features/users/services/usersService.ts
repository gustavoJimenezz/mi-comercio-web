/** Llamadas HTTP de `/api/users` (admin). */

import { httpClient } from '../../../shared/lib/httpClient'
import type { CreateUserRequest, UpdateUserRequest, UserAdmin } from '../types'

export const usersService = {
  /** Usuarios ordenados por nombre; con `includeInactive` suma los dados de baja. */
  list: (includeInactive: boolean) =>
    httpClient.get<UserAdmin[]>(`/users${includeInactive ? '?include_inactive=true' : ''}`),

  /** Alta. 400 nombre repetido o PIN inválido. */
  create: (body: CreateUserRequest) => httpClient.post<UserAdmin>('/users', body),

  /** Edición parcial (también reactiva con `is_active: true`). 409 si dejaría sin admin. */
  update: (id: number, body: UpdateUserRequest) => httpClient.put<UserAdmin>(`/users/${id}`, body),

  /** Baja lógica. 409 si es el propio usuario o el último admin. */
  deactivate: (id: number) => httpClient.delete<void>(`/users/${id}`),

  /** Sube o reemplaza el avatar (imagen ya recortada). 400 si no es JPG/PNG/WEBP o supera 1 MB. */
  uploadAvatar: (id: number, image: Blob) => {
    const form = new FormData()
    form.append('file', image, image.type === 'image/webp' ? 'avatar.webp' : 'avatar.jpg')
    return httpClient.postForm<UserAdmin>(`/users/${id}/avatar`, form)
  },

  /** Quita el avatar (si no tenía, no cambia nada). */
  removeAvatar: (id: number) => httpClient.delete<UserAdmin>(`/users/${id}/avatar`),
}
