/**
 * Pantalla de bloqueo: se superpone a la app (que sigue montada, así no se pierde la venta en
 * curso) y pide el PIN del usuario de la sesión. "Cambiar usuario" cierra la sesión.
 * Teclado: el PIN toma el foco, Enter desbloquea y Esc cambia de usuario.
 */

import { useEffect, useRef, useState, type FormEvent } from 'react'
import { Avatar } from '../../../shared/components/Avatar'
import { ApiError } from '../../../shared/lib/httpClient'
import { useSession } from '../hooks/useSession'
import './LockScreen.css'
import './LoginView.css'

interface LockScreenProps {
  /** Se llama al elegir "Cambiar usuario" (la app limpia su estado y cierra la sesión). */
  onSwitchUser: () => void
}

export function LockScreen({ onSwitchUser }: LockScreenProps) {
  const user = useSession((s) => s.user)
  const unlock = useSession((s) => s.unlock)
  const [pin, setPin] = useState('')
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const pinRef = useRef<HTMLInputElement>(null)

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault()
        onSwitchUser()
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [onSwitchUser])

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    if (pin === '' || submitting) return
    setError('')
    setSubmitting(true)
    try {
      await unlock(pin)
    } catch (err) {
      setError(err instanceof ApiError ? err.message : 'No se pudo desbloquear.')
      setPin('')
      setSubmitting(false)
      pinRef.current?.focus()
    }
  }

  return (
    <div className="lock-screen" role="dialog" aria-modal="true" aria-labelledby="lock-screen-title">
      <div className="card login-card lock-screen-card">
        {user && (
          <div className="login-selected-user">
            <Avatar name={user.user_name} url={user.avatar_url} size="xl" />
          </div>
        )}
        <h2 id="lock-screen-title" className="lock-screen-title">Pantalla bloqueada</h2>
        <p className="lock-screen-user">
          Sesión de <strong>{user?.user_name ?? '—'}</strong>
        </p>
        <form onSubmit={(e) => void submit(e)} noValidate>
          <div className="form-group">
            <label className="form-label" htmlFor="lock-screen-pin">PIN</label>
            <input
              id="lock-screen-pin"
              ref={pinRef}
              type="password"
              inputMode="numeric"
              autoComplete="off"
              className="input login-pin"
              placeholder="••••"
              maxLength={8}
              autoFocus
              value={pin}
              onChange={(e) => setPin(e.target.value)}
              readOnly={submitting}
            />
          </div>
          {error && (
            <div className="msg msg-error login-error" role="alert">
              <span>{error}</span>
            </div>
          )}
          <button type="submit" className="btn btn-primary btn-full btn-lg" disabled={pin === '' || submitting}>
            {submitting ? 'Desbloqueando…' : 'Desbloquear'}
          </button>
          <button type="button" className="btn btn-secondary btn-full lock-screen-switch" onClick={onSwitchUser}>
            Cambiar usuario (Esc)
          </button>
        </form>
      </div>
    </div>
  )
}
