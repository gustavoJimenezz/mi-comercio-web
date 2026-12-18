/**
 * Primera capa de ingreso: el navegador no es un equipo autorizado.
 * "Ingresar con Google" navega a `api/auth/google/login`, relativa a la ruta base (redirección completa, no `fetch`);
 * al volver, el servidor dejó la cookie del equipo. Si Google o la cuenta fallan, el servidor
 * vuelve con `?device_error=...`, que se muestra aquí y se limpia de la URL.
 */

import { useState } from 'react'
import { appConfig } from '../../../app/config'
import { GOOGLE_LOGIN_URL } from '../services/authService'
import './LoginView.css'

/** Lee y quita `device_error` de la URL, para que no reaparezca al recargar. */
function takeDeviceError(): string {
  const params = new URLSearchParams(window.location.search)
  const error = params.get('device_error') ?? ''
  if (error) {
    params.delete('device_error')
    const query = params.toString()
    window.history.replaceState(null, '', `${window.location.pathname}${query ? `?${query}` : ''}`)
  }
  return error
}

export function DeviceLoginView() {
  const [error] = useState(takeDeviceError)
  const [redirecting, setRedirecting] = useState(false)

  const goToGoogle = () => {
    setRedirecting(true)
    window.location.assign(GOOGLE_LOGIN_URL)
  }

  return (
    <div className="login-screen">
      <div className="login-box">
        <header className="login-brand">
          <div className="login-brand-title">{appConfig.companyName}</div>
          <div className="login-brand-subtitle">Sistema de punto de venta</div>
        </header>

        <div className="card login-card">
          <p className="device-login-text">
            Este equipo no está autorizado o su autorización venció. Ingresá con una cuenta Google
            habilitada por el administrador: el equipo queda autorizado por unos días y, mientras tanto,
            cada operador entra con su PIN.
          </p>
          {error && (
            <div className="msg msg-error login-error" role="alert">
              <span>{error}</span>
            </div>
          )}
          <button
            type="button"
            className="btn btn-primary btn-full btn-lg"
            autoFocus
            disabled={redirecting}
            onClick={goToGoogle}
          >
            {redirecting ? 'Redirigiendo a Google…' : 'Ingresar con Google'}
          </button>
        </div>
      </div>
    </div>
  )
}
