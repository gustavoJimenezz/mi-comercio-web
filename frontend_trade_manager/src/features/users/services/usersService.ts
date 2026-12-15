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
}
