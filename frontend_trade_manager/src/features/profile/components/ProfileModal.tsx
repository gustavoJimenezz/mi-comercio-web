/**
 * «Editar mi perfil» (menú del engranaje), en dos pasos:
 * 1. Pide el PIN actual (`POST /api/auth/me/verify-pin`).
 * 2. Edita foto, nombre, bloqueo de pantalla (se puede desactivar: `idle_timeout_minutes = 0`) y PIN. El PIN del paso 1 queda en memoria del modal
 *    y viaja como `current_pin` en cada guardado: el servidor lo vuelve a verificar.
 * Al guardar se sube primero la foto y después el resto: si el `PUT` cambia el PIN, la foto ya
 * se subió con el anterior. Cada respuesta actualiza la sesión, así el header y el bloqueo por
 * inactividad toman los valores nuevos al instante. Enter confirma, Esc cierra.
 */

import { useEffect, useRef, useState, type ChangeEvent, type FormEvent } from 'react'
import { Avatar } from '../../../shared/components/Avatar'
import { Modal } from '../../../shared/components/Modal'
import { ApiError } from '../../../shared/lib/httpClient'
import { AVATAR_ACCEPT, resizeAvatar } from '../../../shared/lib/resizeAvatar'
import { useSession, type SessionUser } from '../../auth'
import { profileService } from '../services/profileService'
import type { UpdateProfileRequest } from '../types'
import './ProfileModal.css'

const MIN_IDLE_MINUTES = 1
const MAX_IDLE_MINUTES = 480
/** Minutos que se proponen al reactivar el bloqueo si estaba desactivado. */
const DEFAULT_IDLE_MINUTES = 20
/** `idle_timeout_minutes` que desactiva el bloqueo por inactividad. */
const IDLE_DISABLED = 0
const PIN_PATTERN = /^\d{4}$/

/** Cambio de foto pendiente hasta guardar. */
type AvatarChange =
  | { kind: 'keep' }
  | { kind: 'set'; image: Blob; previewUrl: string }
  | { kind: 'remove' }

interface ProfileModalProps {
  onClose: () => void
}

/** Solo dígitos, como mucho 4. */
function sanitizePin(value: string): string {
  return value.replace(/\D/g, '').slice(0, 4)
}

/** Mensaje del backend (`detail`) o el texto por defecto. */
function errorMessage(err: unknown, fallback: string): string {
  return err instanceof ApiError ? err.message : fallback
}

/** Valida el formulario; devuelve el mensaje de error o `''`. */
function validate(
  name: string,
  changingPin: boolean,
  newPin: string,
  newPinConfirm: string,
  idleEnabled: boolean,
  idle: string,
): string {
  if (!name.trim()) return 'El nombre no puede estar vacío.'
  if (changingPin) {
    if (!PIN_PATTERN.test(newPin)) return 'El PIN nuevo debe tener exactamente 4 dígitos.'
    if (newPin !== newPinConfirm) return 'Los PIN nuevos no coinciden.'
  }
  if (!idleEnabled) return ''
  const minutes = Number(idle)
  if (!Number.isInteger(minutes) || minutes < MIN_IDLE_MINUTES || minutes > MAX_IDLE_MINUTES) {
    return `El bloqueo de pantalla debe ser de ${MIN_IDLE_MINUTES} a ${MAX_IDLE_MINUTES} minutos.`
  }
  return ''
}

export function ProfileModal({ onClose }: ProfileModalProps) {
  const user = useSession((s) => s.user)
  /** PIN verificado en el paso 1; `null` mientras no se verificó. */
  const [verifiedPin, setVerifiedPin] = useState<string | null>(null)

  if (!user) return null
  return (
    <Modal title="Editar mi perfil" size="sm" onClose={onClose}>
      {verifiedPin === null ? (
        <PinStep onVerified={setVerifiedPin} onCancel={onClose} />
      ) : (
        <ProfileForm user={user} currentPin={verifiedPin} onClose={onClose} />
      )}
    </Modal>
  )
}

interface PinStepProps {
  onVerified: (pin: string) => void
  onCancel: () => void
}

/** Paso 1: PIN actual. */
function PinStep({ onVerified, onCancel }: PinStepProps) {
  const [pin, setPin] = useState('')
  const [error, setError] = useState('')
  const [checking, setChecking] = useState(false)
  const pinRef = useRef<HTMLInputElement>(null)

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    if (pin === '' || checking) return
    setError('')
    setChecking(true)
    try {
      await profileService.verifyPin({ pin })
      onVerified(pin)
    } catch (err) {
      setError(errorMessage(err, 'No se pudo verificar el PIN.'))
      setPin('')
      setChecking(false)
      pinRef.current?.focus()
    }
  }

  return (
    <form className="profile-form" onSubmit={(e) => void submit(e)} noValidate>
      <p className="profile-text">Para editar tu perfil, ingresá tu PIN actual.</p>
      <div className="form-group">
        <label className="form-label" htmlFor="profile-gate-pin">PIN</label>
        <input
          id="profile-gate-pin"
          ref={pinRef}
          type="password"
          inputMode="numeric"
          autoComplete="off"
          className="input profile-pin"
          placeholder="••••"
          maxLength={4}
          autoFocus
          value={pin}
          onChange={(e) => setPin(sanitizePin(e.target.value))}
          readOnly={checking}
        />
      </div>
      {error && (
        <div className="msg msg-error" role="alert">
          {error}
        </div>
      )}
      <div className="profile-actions">
        <button type="button" className="btn btn-secondary" onClick={onCancel}>
          Cancelar
        </button>
        <button type="submit" className="btn btn-primary" disabled={pin === '' || checking}>
          {checking ? 'Verificando…' : 'Continuar'}
        </button>
      </div>
    </form>
  )
}

interface ProfileFormProps {
  user: SessionUser
  currentPin: string
  onClose: () => void
}

/** Paso 2: foto, nombre, bloqueo de pantalla y PIN nuevo. */
function ProfileForm({ user, currentPin, onClose }: ProfileFormProps) {
  const setSessionUser = useSession((s) => s.setUser)
  const [name, setName] = useState(user.user_name)
  const [idleEnabled, setIdleEnabled] = useState(user.idle_timeout_minutes !== IDLE_DISABLED)
  const [idle, setIdle] = useState(
    String(user.idle_timeout_minutes !== IDLE_DISABLED ? user.idle_timeout_minutes : DEFAULT_IDLE_MINUTES),
  )
  /** Los campos de PIN nuevo están ocultos hasta que se pide cambiarlo. */
  const [changingPin, setChangingPin] = useState(false)
  const [newPin, setNewPin] = useState('')
  const [newPinConfirm, setNewPinConfirm] = useState('')
  const [avatar, setAvatar] = useState<AvatarChange>({ kind: 'keep' })
  const [processingImage, setProcessingImage] = useState(false)
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)
  const fileRef = useRef<HTMLInputElement>(null)

  // Libera la vista previa al reemplazarla o al cerrar el modal.
  const previewUrl = avatar.kind === 'set' ? avatar.previewUrl : null
  useEffect(() => {
    if (!previewUrl) return
    return () => URL.revokeObjectURL(previewUrl)
  }, [previewUrl])

  const shownAvatarUrl =
    avatar.kind === 'set' ? avatar.previewUrl : avatar.kind === 'remove' ? null : user.avatar_url

  /** Oculta los campos de PIN nuevo y descarta lo escrito. */
  const cancelPinChange = () => {
    setChangingPin(false)
    setNewPin('')
    setNewPinConfirm('')
    setError('')
  }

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
    const invalid = validate(name, changingPin, newPin, newPinConfirm, idleEnabled, idle)
    if (invalid) {
      setError(invalid)
      return
    }
    setError('')
    setSaving(true)

    const minutes = idleEnabled ? Number(idle) : IDLE_DISABLED
    const body: UpdateProfileRequest = { current_pin: currentPin }
    if (name.trim() !== user.user_name) body.name = name.trim()
    if (minutes !== user.idle_timeout_minutes) body.idle_timeout_minutes = minutes
    if (changingPin) body.new_pin = newPin
    if (avatar.kind === 'remove' && user.avatar_url !== null) body.remove_avatar = true

    try {
      if (avatar.kind === 'set') {
        setSessionUser(await profileService.uploadAvatar(avatar.image, currentPin))
        // Ya subida: si el resto falla y se reintenta, no se vuelve a subir.
        setAvatar({ kind: 'keep' })
      }
      if (Object.keys(body).length > 1) setSessionUser(await profileService.update(body))
      onClose()
    } catch (err) {
      setError(errorMessage(err, 'No se pudo guardar el perfil.'))
      setSaving(false)
    }
  }

  return (
    <form className="profile-form" onSubmit={(e) => void submit(e)} noValidate>
      <div className="profile-avatar-field">
        <Avatar name={name.trim() || '?'} url={shownAvatarUrl} size="xl" />
        <div className="profile-avatar-controls">
          <div className="profile-avatar-buttons">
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
                onClick={() => setAvatar(user.avatar_url ? { kind: 'remove' } : { kind: 'keep' })}
              >
                Quitar foto
              </button>
            )}
          </div>
          <p className="profile-hint">JPG, PNG o WEBP. Se usa el centro de la imagen, recortado en cuadrado.</p>
          <input ref={fileRef} type="file" accept={AVATAR_ACCEPT} hidden onChange={(e) => void pickImage(e)} />
        </div>
      </div>

      <div className="form-group">
        <label className="form-label" htmlFor="profile-name">Nombre</label>
        <input
          id="profile-name"
          className="input"
          maxLength={100}
          autoFocus
          value={name}
          onChange={(e) => setName(e.target.value)}
        />
      </div>

      <div className="form-group">
        <label className="profile-check">
          <input type="checkbox" checked={idleEnabled} onChange={(e) => setIdleEnabled(e.target.checked)} />
          Bloquear la pantalla por inactividad
        </label>
        {idleEnabled ? (
          <>
            <label className="form-label" htmlFor="profile-idle">Bloquear pantalla tras (minutos sin actividad)</label>
            <input
              id="profile-idle"
              type="number"
              className="input profile-idle"
              min={MIN_IDLE_MINUTES}
              max={MAX_IDLE_MINUTES}
              step={1}
              value={idle}
              onChange={(e) => setIdle(e.target.value)}
            />
          </>
        ) : (
          <p className="profile-hint profile-idle-off">
            La pantalla solo se bloquea desde «Bloquear pantalla» del menú.
          </p>
        )}
      </div>

      {changingPin ? (
        <>
          <div className="profile-row">
            <div className="form-group">
              <label className="form-label" htmlFor="profile-new-pin">PIN nuevo</label>
              <input
                id="profile-new-pin"
                type="password"
                inputMode="numeric"
                autoComplete="new-password"
                className="input"
                maxLength={4}
                placeholder="4 dígitos"
                autoFocus
                value={newPin}
                onChange={(e) => setNewPin(sanitizePin(e.target.value))}
              />
            </div>
            <div className="form-group">
              <label className="form-label" htmlFor="profile-new-pin-confirm">Repetir PIN nuevo</label>
              <input
                id="profile-new-pin-confirm"
                type="password"
                inputMode="numeric"
                autoComplete="new-password"
                className="input"
                maxLength={4}
                value={newPinConfirm}
                onChange={(e) => setNewPinConfirm(sanitizePin(e.target.value))}
              />
            </div>
          </div>
          <button type="button" className="profile-link" onClick={cancelPinChange}>
            No cambiar el PIN
          </button>
        </>
      ) : (
        <button type="button" className="profile-link" onClick={() => setChangingPin(true)}>
          ¿Desea cambiar su PIN?
        </button>
      )}

      {error && (
        <div className="msg msg-error" role="alert">
          {error}
        </div>
      )}
      <div className="profile-actions">
        <button type="button" className="btn btn-secondary" onClick={onClose}>
          Cancelar
        </button>
        <button type="submit" className="btn btn-primary" disabled={saving || processingImage}>
          {saving ? 'Guardando…' : 'Guardar'}
        </button>
      </div>
    </form>
  )
}
