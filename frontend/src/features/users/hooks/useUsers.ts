/** Estado de Admin › Usuarios: lista (con o sin inactivos), alta, edición, baja y reactivación. */

import { useCallback, useEffect, useState } from 'react'
import { ApiError } from '../../../shared/lib/httpClient'
import { usersService } from '../services/usersService'
import type { CreateUserRequest, UpdateUserRequest, UserAdmin } from '../types'

type LoadStatus = 'loading' | 'ready' | 'error'

/** Mensaje del backend (`detail`) o, si no es un `ApiError`, el texto por defecto. */
export function errorMessage(err: unknown, fallback: string): string {
  return err instanceof ApiError ? err.message : fallback
}

export function useUsers() {
  const [users, setUsers] = useState<UserAdmin[]>([])
  const [includeInactive, setIncludeInactive] = useState(false)
  const [status, setStatus] = useState<LoadStatus>('loading')
  const [error, setError] = useState('')

  const reload = useCallback(async () => {
    setStatus('loading')
    setError('')
    try {
      setUsers(await usersService.list(includeInactive))
      setStatus('ready')
    } catch (err) {
      setError(errorMessage(err, 'No se pudieron cargar los usuarios.'))
      setStatus('error')
    }
  }, [includeInactive])

  useEffect(() => {
    void reload()
  }, [reload])

  /** Crea el usuario y recarga la lista. Propaga el error del backend. */
  const createUser = useCallback(
    async (body: CreateUserRequest) => {
      const created = await usersService.create(body)
      await reload()
      return created
    },
    [reload],
  )

  /** Edita (o reactiva) el usuario y recarga la lista. Propaga el error del backend. */
  const updateUser = useCallback(
    async (id: number, body: UpdateUserRequest) => {
      const updated = await usersService.update(id, body)
      await reload()
      return updated
    },
    [reload],
  )

  /** Baja lógica y recarga la lista. Propaga el error del backend. */
  const deactivateUser = useCallback(
    async (id: number) => {
      await usersService.deactivate(id)
      await reload()
    },
    [reload],
  )

  /**
   * Aplica el cambio de avatar del formulario (subir uno nuevo o quitarlo) y recarga la lista.
   * Propaga el error del backend.
   */
  const changeAvatar = useCallback(
    async (id: number, image: Blob | null) => {
      const updated = image ? await usersService.uploadAvatar(id, image) : await usersService.removeAvatar(id)
      await reload()
      return updated
    },
    [reload],
  )

  return {
    users,
    includeInactive,
    setIncludeInactive,
    status,
    error,
    reload,
    createUser,
    updateUser,
    deactivateUser,
    changeAvatar,
  }
}
