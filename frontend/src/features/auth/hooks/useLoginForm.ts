/**
 * Orquesta el formulario de login: carga de operadores, selección, PIN y envío.
 * Lo usan la pantalla de login y el acceso al panel de administrador (filtrado a rol `admin`).
 */

import { useCallback, useEffect, useRef, useState, type FormEvent } from 'react'
import { ApiError } from '../../../shared/lib/httpClient'
import { authService } from '../services/authService'
import type { SessionUser, UserListItem, UserRole } from '../types'
import { useSession } from './useSession'

function errorMessage(err: unknown, fallback: string): string {
  return err instanceof ApiError ? err.message : fallback
}

interface LoginFormOptions {
  /** Si se indica, solo se listan los usuarios con ese rol. */
  role?: UserRole
  /** Se llama tras un login exitoso, con la sesión ya registrada en el store. */
  onSuccess?: (user: SessionUser) => void
}

export function useLoginForm({ role, onSuccess }: LoginFormOptions = {}) {
  const setUser = useSession((s) => s.setUser)

  const [users, setUsers] = useState<UserListItem[]>([])
  const [usersLoading, setUsersLoading] = useState(true)
  const [selectedId, setSelectedId] = useState<number | null>(null)
  const [pin, setPin] = useState('')
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const pinRef = useRef<HTMLInputElement>(null)

  const loadUsers = useCallback(async () => {
    setUsersLoading(true)
    setError('')
    try {
      const all = await authService.listUsers()
      const list = role ? all.filter((u) => u.role === role) : all
      setUsers(list)
      // Con un único operador se preselecciona para ir directo al PIN.
      if (list.length === 1) setSelectedId(list[0].id)
    } catch (err) {
      setError(errorMessage(err, 'No se pudo cargar la lista de operadores.'))
    } finally {
      setUsersLoading(false)
    }
  }, [role])

  useEffect(() => {
    void loadUsers()
  }, [loadUsers])

  useEffect(() => {
    if (selectedId !== null) pinRef.current?.focus()
  }, [selectedId])

  const selectUser = (id: number | null) => {
    setSelectedId(id)
    setPin('')
    setError('')
  }

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    if (selectedId === null || pin === '' || submitting) return
    setError('')
    setSubmitting(true)
    try {
      const session = await authService.login({ user_id: selectedId, pin })
      setUser(session)
      onSuccess?.(session)
    } catch (err) {
      setError(errorMessage(err, 'No se pudo iniciar sesión.'))
      setPin('')
      setSubmitting(false)
      pinRef.current?.focus()
    }
  }

  return {
    users,
    usersLoading,
    selectedId,
    selectUser,
    pin,
    setPin,
    pinRef,
    error,
    submitting,
    canSubmit: selectedId !== null && pin !== '' && !submitting,
    submit,
    reloadUsers: loadUsers,
  }
}
