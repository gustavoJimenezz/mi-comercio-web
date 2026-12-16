/**
 * Alta y edición de un usuario (`POST /api/users`, `PUT /api/users/{id}`).
 * PIN de 4 dígitos con confirmación; al editar, vacío = no cambia (cambiarlo destraba el bloqueo
 * por intentos). Foto opcional: se recorta en el navegador y se sube después de guardar los datos
 * (`/api/users/{id}/avatar`), porque el alta necesita el id. Enter guarda, Esc cierra.
 */

import { useEffect, useRef, useState, type ChangeEvent, type FormEvent } from 'react'
import { Avatar } from '../../../shared/components/Avatar'
import { Modal } from '../../../shared/components/Modal'
import type { UserRole } from '../../auth'
import { errorMessage } from '../hooks/useUsers'
import { AVATAR_ACCEPT, resizeAvatar } from '../../../shared/lib/resizeAvatar'
import type { CreateUserRequest, UpdateUserRequest, UserAdmin } from '../types'

const DEFAULT_IDLE_MINUTES = 20
const MIN_IDLE_MINUTES = 1
const MAX_IDLE_MINUTES = 480
const PIN_PATTERN = /^\d{4}$/

export const ROLE_LABELS: Record<UserRole, string> = {
  admin: 'Administrador',
  operator: 'Empleado',
}

/** Cambio de foto pendiente hasta guardar. */
type AvatarChange =
  | { kind: 'keep' }
  | { kind: 'set'; image: Blob; previewUrl: string }
  | { kind: 'remove' }

interface UserFormModalProps {
  /** Usuario a editar; `null` para el alta. */
  user: UserAdmin | null
  onCreate: (body: CreateUserRequest) => Promise<UserAdmin>
  onUpdate: (id: number, body: UpdateUserRequest) => Promise<UserAdmin>
  /** Sube (`image`) o quita (`null`) la foto. */
  onAvatarChange: (id: number, image: Blob | null) => Promise<UserAdmin>
  /**
   * Se llama tras guardar, solo si hubo cambios. `avatarError` no está vacío si los datos se
   * guardaron pero la foto no.
   */
  onSaved: (user: UserAdmin, isNew: boolean, avatarError: string) => void
  onClose: () => void
}

/** Solo dígitos, como mucho 4. */
function sanitizePin(value: string): string {
  return value.replace(/\D/g, '').slice(0, 4)
}

/** Valida el formulario; devuelve el mensaje de error o `''`. */
function validate(
  name: string,
  pin: string,
  pinConfirm: string,
  idle: string,
  isNew: boolean,
  idleDisabledKept: boolean,
): string {
  if (!name.trim()) return 'El nombre no puede estar vacío.'
  if (isNew || pin !== '') {
    if (!PIN_PATTERN.test(pin)) return 'El PIN debe tener exactamente 4 dígitos.'
    if (pin !== pinConfirm) return 'Los PIN no coinciden.'
  }
  if (idleDisabledKept) return ''
  const minutes = Number(idle)
  if (!Number.isInteger(minutes) || minutes < MIN_IDLE_MINUTES || minutes > MAX_IDLE_MINUTES) {
    return `El bloqueo de pantalla debe ser de ${MIN_IDLE_MINUTES} a ${MAX_IDLE_MINUTES} minutos.`
  }
  return ''
}

export function UserFormModal({ user, onCreate, onUpdate, onAvatarChange, onSaved, onClose }: UserFormModalProps) {
  const isNew = user === null
  const [name, setName] = useState(user?.name ?? '')
  const [role, setRole] = useState<UserRole>(user?.role ?? 'operator')
  const [pin, setPin] = useState('')
  const [pinConfirm, setPinConfirm] = useState('')
  const [idle, setIdle] = useState(String(user?.idle_timeout_minutes ?? DEFAULT_IDLE_MINUTES))
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)
  const [avatar, setAvatar] = useState<AvatarChange>({ kind: 'keep' })
  const [processingImage, setProcessingImage] = useState(false)
  const fileRef = useRef<HTMLInputElement>(null)

  // Libera la vista previa al reemplazarla o al cerrar el modal.
  const previewUrl = avatar.kind === 'set' ? avatar.previewUrl : null
  useEffect(() => {
    if (!previewUrl) return
    return () => URL.revokeObjectURL(previewUrl)
  }, [previewUrl])

  const shownAvatarUrl =
    avatar.kind === 'set' ? avatar.previewUrl : avatar.kind === 'remove' ? null : (user?.avatar_url ?? null)

  const pickImage = async (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    e.target.value = '' // permite volver a elegir el mismo archivo
    if (!file) return
    setError('')
    setProcessingImage(true)
    try {
      const image = await resizeAvatar(file)
      setAvatar({ kind: 'set', image, previewUrl: URL.createObjectURL(image) })
    } catch (err) {
      setError(err instanceof Error ? err.message : 'No se pudo leer la imagen.')
    } finally {
      setProcessingImage(false)
    }
  }

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    if (saving || processingImage) return
    // El usuario desactivó su bloqueo desde su perfil (0): si no se toca el campo, se respeta.
    const idleDisabledKept = !isNew && user.idle_timeout_minutes === 0 && idle === '0'
    const invalid = validate(name, pin, pinConfirm, idle, isNew, idleDisabledKept)
    if (invalid) {
      setError(invalid)
      return
    }
    setError('')
    setSaving(true)
    const minutes = Number(idle)
    let saved: UserAdmin
    let changed = isNew
    try {
      if (isNew) {
        saved = await onCreate({ name: name.trim(), role, pin, idle_timeout_minutes: minutes })
      } else {
        const body: UpdateUserRequest = {}
        if (name.trim() !== user.name) body.name = name.trim()
        if (role !== user.role) body.role = role
        if (pin !== '') body.pin = pin
        if (minutes !== user.idle_timeout_minutes) body.idle_timeout_minutes = minutes
        changed = Object.keys(body).length > 0
        saved = changed ? await onUpdate(user.id, body) : user
      }
    } catch (err) {
      setError(errorMessage(err, 'No se pudo guardar el usuario.'))
      setSaving(false)
      return
    }

    // Los datos ya se guardaron: si la foto falla se informa, pero el modal se cierra igual.
    let avatarError = ''
    const wantsAvatarChange = avatar.kind === 'set' || (avatar.kind === 'remove' && saved.avatar_url !== null)
    if (wantsAvatarChange) {
      try {
        saved = await onAvatarChange(saved.id, avatar.kind === 'set' ? avatar.image : null)
        changed = true
      } catch (err) {
        avatarError = errorMessage(err, 'No se pudo guardar la foto.')
      }
    }
    if (changed || avatarError) onSaved(saved, isNew, avatarError)
    onClose()
  }

  return (
    <Modal title={isNew ? 'Nuevo usuario' : `Editar usuario: ${user.name}`} size="sm" onClose={onClose}>
      <form className="users-form" onSubmit={(e) => void submit(e)}>
        <div className="users-avatar-field">
          <Avatar name={name.trim() || '?'} url={shownAvatarUrl} size="xl" />
          <div className="users-avatar-controls">
            <div className="users-avatar-buttons">
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                disabled={processingImage}
                onClick={() => fileRef.current?.click()}
              >
                {processingImage ? 'Procesando…' : shownAvatarUrl ? 'Cambiar foto' : 'Subir foto'}
              </button>
              {shownAvatarUrl && (
                <button
                  type="button"
                  className="btn btn-danger-ghost btn-sm"
                  onClick={() => setAvatar(user?.avatar_url ? { kind: 'remove' } : { kind: 'keep' })}
                >
                  Quitar foto
                </button>
              )}
            </div>
            <p className="users-form-hint">JPG, PNG o WEBP. Se usa el centro de la imagen, recortado en cuadrado.</p>
            <input ref={fileRef} type="file" accept={AVATAR_ACCEPT} hidden onChange={(e) => void pickImage(e)} />
          </div>
        </div>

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
          {!isNew && user.idle_timeout_minutes === 0 && (
            <p className="users-form-hint">
              El usuario desactivó el bloqueo desde su perfil (0). Ingresá minutos para volver a activarlo.
            </p>
          )}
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
          <button type="submit" className="btn btn-primary" disabled={saving || processingImage}>
            {saving ? 'Guardando…' : isNew ? 'Crear usuario' : 'Guardar'}
          </button>
        </div>
      </form>
    </Modal>
  )
}
