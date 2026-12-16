/**
 * Ingreso como administrador desde el panel de administración (lo usa un operador para ver todas
 * las secciones): mismo formulario que el login, limitado a usuarios con rol `admin`.
 * Valida con `POST /api/auth/login`, por lo que la sesión pasa a ser la del administrador elegido
 * (los endpoints `admin` exigen ese rol en la sesión). Esc o clic afuera cancelan.
 */

import { Modal } from '../../../shared/components/Modal'
import { useLoginForm } from '../hooks/useLoginForm'
import type { SessionUser } from '../types'
import { LoginForm } from './LoginForm'

interface AdminAccessModalProps {
  onClose: () => void
  onSuccess: (user: SessionUser) => void
}

export function AdminAccessModal({ onClose, onSuccess }: AdminAccessModalProps) {
  const form = useLoginForm({ role: 'admin', onSuccess })

  return (
    <Modal title="Ingresar como administrador" size="sm" onClose={onClose} dismissible={!form.submitting}>
      <LoginForm form={form} idPrefix="admin-access" userLabel="Administrador" submitLabel="Ingresar" />
    </Modal>
  )
}
