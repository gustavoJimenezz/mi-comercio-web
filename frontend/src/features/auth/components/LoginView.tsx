/**
 * Pantalla de inicio de sesión: el operador elige su nombre y escribe su PIN.
 */

import { appConfig } from '../../../app/config'
import { useLoginForm } from '../hooks/useLoginForm'
import { LoginForm } from './LoginForm'
import './LoginView.css'

export function LoginView() {
  const form = useLoginForm()

  return (
    <div className="login-screen">
      <div className="login-box">
        <header className="login-brand">
          <div className="login-brand-title">{appConfig.companyName}</div>
          <div className="login-brand-subtitle">Sistema de punto de venta</div>
        </header>

        <div className="card login-card">
          <LoginForm form={form} idPrefix="login" />
        </div>
      </div>
    </div>
  )
}
