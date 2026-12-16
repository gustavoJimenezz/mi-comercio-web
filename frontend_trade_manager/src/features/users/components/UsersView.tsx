/**
 * Admin › Usuarios: lista de empleados y administradores con alta, edición (nombre, rol, PIN,
 * bloqueo de pantalla), baja lógica con confirmación y reactivación de los dados de baja.
 * El backend impide dejar el sistema sin administradores (409) y se muestra su mensaje.
 */

import { useState } from 'react'
import { Avatar } from '../../../shared/components/Avatar'
import { useSession } from '../../auth'
import { errorMessage, useUsers } from '../hooks/useUsers'
import type { UserAdmin } from '../types'
import { DeactivateUserModal } from './DeactivateUserModal'
import { ROLE_LABELS, UserFormModal } from './UserFormModal'
import './UsersView.css'

type Notice = { type: 'success' | 'error'; text: string }

/** Formulario abierto: `null` = alta, un usuario = edición. */
type FormState = { user: UserAdmin | null } | null

export function UsersView() {
  const {
    users,
    includeInactive,
    setIncludeInactive,
    status,
    error,
    createUser,
    updateUser,
    deactivateUser,
    changeAvatar,
  } = useUsers()
  const currentUserId = useSession((s) => s.user?.user_id ?? null)
  const [form, setForm] = useState<FormState>(null)
  const [toDeactivate, setToDeactivate] = useState<UserAdmin | null>(null)
  const [notice, setNotice] = useState<Notice | null>(null)

  const openForm = (user: UserAdmin | null) => {
    setNotice(null)
    setForm({ user })
  }

  const reactivate = async (user: UserAdmin) => {
    setNotice(null)
    try {
      await updateUser(user.id, { is_active: true })
      setNotice({ type: 'success', text: `Usuario «${user.name}» reactivado.` })
    } catch (err) {
      setNotice({ type: 'error', text: errorMessage(err, 'No se pudo reactivar el usuario.') })
    }
  }

  /** Aviso tras guardar; si es el propio usuario, refleja nombre y foto en el header. */
  const handleSaved = (saved: UserAdmin, isNew: boolean, avatarError: string) => {
    const session = useSession.getState()
    if (session.user && saved.id === session.user.user_id) {
      session.setUser({ ...session.user, user_name: saved.name, avatar_url: saved.avatar_url })
    }
    if (avatarError) {
      setNotice({ type: 'error', text: `Usuario «${saved.name}» guardado, pero la foto no: ${avatarError}` })
    } else {
      setNotice({ type: 'success', text: `Usuario «${saved.name}» ${isNew ? 'creado' : 'actualizado'}.` })
    }
  }

  const handleDeactivate = async (userId: number) => {
    await deactivateUser(userId)
    setToDeactivate(null)
    setNotice({ type: 'success', text: 'Usuario dado de baja.' })
  }

  return (
    <section className="users">
      <header className="users-header">
        <h2 className="users-title">Usuarios</h2>
        <div className="users-toolbar">
          <label className="users-toggle">
            <input
              type="checkbox"
              checked={includeInactive}
              onChange={(e) => setIncludeInactive(e.target.checked)}
            />
            Mostrar inactivos
          </label>
          <button type="button" className="btn btn-primary" autoFocus onClick={() => openForm(null)}>
            + Nuevo usuario
          </button>
        </div>
      </header>

      {error && (
        <div className="msg msg-error" role="alert">
          {error}
        </div>
      )}
      {notice && (
        <div className={`msg msg-${notice.type}`} role={notice.type === 'error' ? 'alert' : 'status'}>
          {notice.text}
        </div>
      )}

      <div className="card users-table-wrap">
        <table className="table">
          <thead>
            <tr>
              <th>Nombre</th>
              <th>Rol</th>
              <th className="text-right">Bloqueo de pantalla</th>
              <th>Estado</th>
              <th aria-label="Acciones" />
            </tr>
          </thead>
          <tbody>
            {users.length === 0 ? (
              <tr>
                <td colSpan={5} className="table-empty">
                  {status === 'loading' ? 'Cargando…' : 'No hay usuarios'}
                </td>
              </tr>
            ) : (
              users.map((user) => {
                const isSelf = user.id === currentUserId
                return (
                  <tr key={user.id} className={user.is_active ? undefined : 'users-row-inactive'}>
                    <td>
                      <span className="users-name">
                        <Avatar name={user.name} url={user.avatar_url} size="md" />
                        <span>
                          {user.name}
                          {isSelf && <span className="users-self"> (vos)</span>}
                        </span>
                      </span>
                    </td>
                    <td>
                      <span className={`badge${user.role === 'admin' ? ' users-badge-admin' : ''}`}>
                        {ROLE_LABELS[user.role]}
                      </span>
                    </td>
                    <td className="text-right users-muted">
                      {user.idle_timeout_minutes === 0 ? 'Desactivado' : `${user.idle_timeout_minutes} min`}
                    </td>
                    <td className={user.is_active ? 'users-active' : 'users-muted'}>
                      {user.is_active ? 'Activo' : 'Inactivo'}
                    </td>
                    <td className="users-actions">
                      {user.is_active ? (
                        <>
                          <button type="button" className="btn btn-secondary btn-sm" onClick={() => openForm(user)}>
                            Editar
                          </button>
                          <button
                            type="button"
                            className="btn btn-danger-ghost btn-sm"
                            disabled={isSelf}
                            title={isSelf ? 'No podés darte de baja a vos mismo' : 'Dar de baja'}
                            onClick={() => {
                              setNotice(null)
                              setToDeactivate(user)
                            }}
                          >
                            Dar de baja
                          </button>
                        </>
                      ) : (
                        <button type="button" className="btn btn-secondary btn-sm" onClick={() => void reactivate(user)}>
                          Reactivar
                        </button>
                      )}
                    </td>
                  </tr>
                )
              })
            )}
          </tbody>
        </table>
      </div>
      <div className="users-footer">
        {users.length} usuario{users.length !== 1 ? 's' : ''}. Siempre tiene que quedar al menos un administrador
        activo.
      </div>

      {form && (
        <UserFormModal
          user={form.user}
          onCreate={createUser}
          onUpdate={updateUser}
          onAvatarChange={changeAvatar}
          onSaved={handleSaved}
          onClose={() => setForm(null)}
        />
      )}
      {toDeactivate && (
        <DeactivateUserModal
          user={toDeactivate}
          onConfirm={handleDeactivate}
          onClose={() => setToDeactivate(null)}
        />
      )}
    </section>
  )
}
