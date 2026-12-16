/**
 * Confirmación de baja lógica de un usuario (`DELETE /api/users/{id}`).
 * Su sesión abierta deja de valer y el historial conserva su nombre. Enter confirma, Esc cancela.
 */

import { useState } from 'react'
import { Modal } from '../../../shared/components/Modal'
import { errorMessage } from '../hooks/useUsers'
import type { UserAdmin } from '../types'

interface DeactivateUserModalProps {
  user: UserAdmin
  onConfirm: (userId: number) => Promise<void>
  onClose: () => void
}

export function DeactivateUserModal({ user, onConfirm, onClose }: DeactivateUserModalProps) {
  const [error, setError] = useState('')
  const [deleting, setDeleting] = useState(false)

  const confirm = async () => {
    if (deleting) return
    setError('')
    setDeleting(true)
    try {
      await onConfirm(user.id)
    } catch (err) {
      setError(errorMessage(err, 'No se pudo dar de baja el usuario.'))
      setDeleting(false)
    }
  }

  return (
    <Modal title="Dar de baja usuario" size="sm" onClose={onClose}>
      <p>
        ¿Dar de baja a <strong>{user.name}</strong>? Deja de aparecer en el ingreso y, si tiene una sesión
        abierta, se cierra. Sus ventas y movimientos siguen mostrando su nombre. Podés reactivarlo más adelante
        desde «Mostrar inactivos».
      </p>
      {error && (
        <div className="msg msg-error" role="alert">
          {error}
        </div>
      )}
      <div className="users-modal-actions">
        <button type="button" className="btn btn-secondary" onClick={onClose}>
          Cancelar
        </button>
        <button type="button" className="btn btn-danger" autoFocus disabled={deleting} onClick={() => void confirm()}>
          {deleting ? 'Dando de baja…' : 'Dar de baja'}
        </button>
      </div>
    </Modal>
  )
}
