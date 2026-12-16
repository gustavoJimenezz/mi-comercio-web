/**
 * Autorización de supervisor para acciones sensibles de un operador (anular venta, egresos de caja).
 * Si quien opera es admin no hace falta (`required = false`); si no, carga los administradores y
 * arma el campo `supervisor` del body. El PIN se valida en el servidor junto con la operación.
 */

import { useEffect, useState } from 'react'
import { ApiError } from '../../../shared/lib/httpClient'
import { authService } from '../services/authService'
import type { SupervisorAuth, UserListItem } from '../types'
import { useSession } from './useSession'

export function useSupervisorForm() {
  const required = useSession((s) => s.user?.user_role !== 'admin')
  const [admins, setAdmins] = useState<UserListItem[]>([])
  const [loadError, setLoadError] = useState('')
  const [adminId, setAdminId] = useState<number | null>(null)
  const [pin, setPin] = useState('')

  useEffect(() => {
    if (!required) return
    let cancelled = false
    authService
      .listUsers()
      .then((users) => {
        if (cancelled) return
        const list = users.filter((u) => u.role === 'admin')
        setAdmins(list)
        if (list.length === 1) setAdminId(list[0].id)
      })
      .catch((err: unknown) => {
        if (!cancelled) setLoadError(err instanceof ApiError ? err.message : 'No se pudieron cargar los administradores.')
      })
    return () => {
      cancelled = true
    }
  }, [required])

  /** Credenciales para el body, o `undefined` si quien opera es admin. */
  const supervisor: SupervisorAuth | undefined =
    required && adminId !== null ? { user_id: adminId, pin } : undefined

  return {
    required,
    admins,
    loadError,
    adminId,
    setAdminId,
    pin,
    setPin,
    /** Limpia el PIN (tras un intento fallido). */
    resetPin: () => setPin(''),
    /** `true` si se puede enviar: no hace falta supervisor, o ya se eligió admin y PIN. */
    ready: !required || (adminId !== null && pin !== ''),
    supervisor,
  }
}
