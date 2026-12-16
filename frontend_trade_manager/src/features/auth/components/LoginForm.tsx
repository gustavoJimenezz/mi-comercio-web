/**
 * Formulario de usuario + PIN, compartido por la pantalla de login y el acceso al panel de administrador.
 * Teclado: el selector toma el foco al montar, al elegir usuario el foco pasa al PIN y Enter ingresa.
 */

import { Avatar } from '../../../shared/components/Avatar'
import type { useLoginForm } from '../hooks/useLoginForm'
import type { UserRole } from '../types'
import './LoginView.css'

const ROLE_LABEL: Record<UserRole, string> = {
  admin: 'Administrador',
  operator: 'Operador',
}

interface LoginFormProps {
  form: ReturnType<typeof useLoginForm>
  /** Prefijo de los `id` de los campos, para que no choquen si hay más de un formulario montado. */
  idPrefix: string
  userLabel?: string
  submitLabel?: string
}

export function LoginForm({ form, idPrefix, userLabel = 'Operador', submitLabel = 'Ingresar' }: LoginFormProps) {
  const userId = `${idPrefix}-user`
  const pinId = `${idPrefix}-pin`
  const selected = form.users.find((u) => u.id === form.selectedId) ?? null

  return (
    <form onSubmit={(e) => void form.submit(e)} noValidate>
      {selected && (
        <div className="login-selected-user">
          <Avatar name={selected.name} url={selected.avatar_url} size="xl" />
        </div>
      )}
      <div className="form-group">
        <label className="form-label" htmlFor={userId}>{userLabel}</label>
        <select
          id={userId}
          className="input input-lg"
          value={form.selectedId ?? ''}
          onChange={(e) => form.selectUser(e.target.value === '' ? null : Number(e.target.value))}
          disabled={form.submitting}
          autoFocus
        >
          <option value="">
            {form.usersLoading ? 'Cargando usuarios…' : `Seleccionar ${userLabel.toLowerCase()}…`}
          </option>
          {form.users.map((u) => (
            <option key={u.id} value={u.id}>
              {u.name} — {ROLE_LABEL[u.role] ?? u.role}
            </option>
          ))}
        </select>
      </div>

      <div className="form-group">
        <label className="form-label" htmlFor={pinId}>PIN</label>
        <input
          id={pinId}
          ref={form.pinRef}
          type="password"
          inputMode="numeric"
          autoComplete="off"
          className="input login-pin"
          placeholder="••••"
          maxLength={8}
          value={form.pin}
          onChange={(e) => form.setPin(e.target.value)}
          disabled={form.selectedId === null}
          readOnly={form.submitting}
        />
      </div>

      {form.error && (
        <div className="msg msg-error login-error" role="alert">
          <span>{form.error}</span>
          {!form.usersLoading && form.users.length === 0 && (
            <button type="button" className="btn btn-sm btn-danger-ghost" onClick={() => void form.reloadUsers()}>
              Reintentar
            </button>
          )}
        </div>
      )}

      {!form.usersLoading && !form.error && form.users.length === 0 && (
        <div className="msg msg-error login-error" role="alert">
          <span>No hay usuarios disponibles.</span>
        </div>
      )}

      <button type="submit" className="btn btn-primary btn-full btn-lg" disabled={!form.canSubmit}>
        {form.submitting ? 'Ingresando…' : submitLabel}
      </button>
    </form>
  )
}
