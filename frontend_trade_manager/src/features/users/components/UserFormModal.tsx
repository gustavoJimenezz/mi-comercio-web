/**
 * Alta y edición de un usuario (`POST /api/users`, `PUT /api/users/{id}`).
 * PIN de 4 dígitos con confirmación; al editar, vacío = no cambia (cambiarlo destraba el bloqueo
 * por intentos). Enter guarda, Esc cierra.
 */

import { useState, type FormEvent } from 'react'
import { Modal } from '../../../shared/components/Modal'
import type { UserRole } from '../../auth'
import { errorMessage } from '../hooks/useUsers'
import type { CreateUserRequest, UpdateUserRequest, UserAdmin } from '../types'

const DEFAULT_IDLE_MINUTES = 20
const MIN_IDLE_MINUTES = 1
const MAX_IDLE_MINUTES = 480
const PIN_PATTERN = /^\d{4}$/

export const ROLE_LABELS: Record<UserRole, string> = {
  admin: 'Administrador',
  operator: 'Empleado',
}

interface UserFormModalProps {
  /** Usuario a editar; `null` para el alta. */
  user: UserAdmin | null
  onCreate: (body: CreateUserRequest) => Promise<unknown>
  onUpdate: (id: number, body: UpdateUserRequest) => Promise<unknown>
  onClose: () => void
}

/** Solo dígitos, como mucho 4. */
function sanitizePin(value: string): string {
  return value.replace(/\D/g, '').slice(0, 4)
}

/** Valida el formulario; devuelve el mensaje de error o `''`. */
function validate(name: string, pin: string, pinConfirm: string, idle: string, isNew: boolean): string {
  if (!name.trim()) return 'El nombre no puede estar vacío.'
  if (isNew || pin !== '') {
    if (!PIN_PATTERN.test(pin)) return 'El PIN debe tener exactamente 4 dígitos.'
    if (pin !== pinConfirm) return 'Los PIN no coinciden.'
  }
  const minutes = Number(idle)
  if (!Number.isInteger(minutes) || minutes < MIN_IDLE_MINUTES || minutes > MAX_IDLE_MINUTES) {
    return `El bloqueo de pantalla debe ser de ${MIN_IDLE_MINUTES} a ${MAX_IDLE_MINUTES} minutos.`
  }
  return ''
}

export function UserFormModal({ user, onCreate, onUpdate, onClose }: UserFormModalProps) {
  const isNew = user === null
  const [name, setName] = useState(user?.name ?? '')
  const [role, setRole] = useState<UserRole>(user?.role ?? 'operator')
  const [pin, setPin] = useState('')
  const [pinConfirm, setPinConfirm] = useState('')
  const [idle, setIdle] = useState(String(user?.idle_timeout_minutes ?? DEFAULT_IDLE_MINUTES))
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    if (saving) return
    const invalid = validate(name, pin, pinConfirm, idle, isNew)
    if (invalid) {
      setError(invalid)
      return
    }
    setError('')
    setSaving(true)
    const minutes = Number(idle)
    try {
      if (isNew) {
        await onCreate({ name: name.trim(), role, pin, idle_timeout_minutes: minutes })
      } else {
        const body: UpdateUserRequest = {}
        if (name.trim() !== user.name) body.name = name.trim()
        if (role !== user.role) body.role = role
        if (pin !== '') body.pin = pin
        if (minutes !== user.idle_timeout_minutes) body.idle_timeout_minutes = minutes
        if (Object.keys(body).length > 0) await onUpdate(user.id, body)
      }
      onClose()
    } catch (err) {
      setError(errorMessage(err, 'No se pudo guardar el usuario.'))
      setSaving(false)
    }
  }

  return (
    <Modal title={isNew ? 'Nuevo usuario' : `Editar usuario: ${user.name}`} size="sm" onClose={onClose}>
      <form className="users-form" onSubmit={(e) => void submit(e)}>
        <div className="form-group">
          <label className="form-label" htmlFor="user-name">Nombre</label>
          <input
            id="user-name"
            className="input"
            maxLength={100}
            autoFocus
            value={name}
            onChange={(e) => setName(e.target.value)}
          />
        </div>

        <div className="form-group">
          <label className="form-label" htmlFor="user-role">Rol</label>
          <select
            id="user-role"
            className="input"
            value={role}
            onChange={(e) => setRole(e.target.value as UserRole)}
          >
            <option value="operator">{ROLE_LABELS.operator} (ventas y caja)</option>
            <option value="admin">{ROLE_LABELS.admin} (acceso completo)</option>
          </select>
        </div>

        <div className="users-form-row">
          <div className="form-group">
            <label className="form-label" htmlFor="user-pin">{isNew ? 'PIN' : 'PIN nuevo'}</label>
            <input
              id="user-pin"
              type="password"
              inputMode="numeric"
              autoComplete="new-password"
              className="input"
              maxLength={4}
              placeholder={isNew ? '4 dígitos' : 'Sin cambios'}
              value={pin}
              onChange={(e) => setPin(sanitizePin(e.target.value))}
            />
          </div>
          <div className="form-group">
            <label className="form-label" htmlFor="user-pin-confirm">Repetir PIN</label>
            <input
              id="user-pin-confirm"
              type="password"
              inputMode="numeric"
              autoComplete="new-password"
              className="input"
              maxLength={4}
              disabled={!isNew && pin === ''}
              value={pinConfirm}
              onChange={(e) => setPinConfirm(sanitizePin(e.target.value))}
            />
          </div>
        </div>
        {!isNew && (
          <p className="users-form-hint">
            Dejá el PIN vacío para no cambiarlo. Cambiarlo destraba al usuario si quedó bloqueado por intentos.
          </p>
        )}

        <div className="form-group">
          <label className="form-label" htmlFor="user-idle">Bloquear pantalla tras (minutos sin actividad)</label>
          <input
            id="user-idle"
            type="number"
            className="input users-form-idle"
            min={MIN_IDLE_MINUTES}
            max={MAX_IDLE_MINUTES}
            step={1}
            value={idle}
            onChange={(e) => setIdle(e.target.value)}
          />
        </div>

        {error && (
          <div className="msg msg-error" role="alert">
            {error}
          </div>
        )}
        <div className="users-modal-actions">
          <button type="button" className="btn btn-secondary" onClick={onClose}>
            Cancelar
          </button>
          <button type="submit" className="btn btn-primary" disabled={saving}>
            {saving ? 'Guardando…' : isNew ? 'Crear usuario' : 'Guardar'}
          </button>
        </div>
      </form>
    </Modal>
  )
}
