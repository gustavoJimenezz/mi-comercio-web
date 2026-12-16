/**
 * Confirmación de anulación de una venta (`POST /api/sales/{id}/cancel`).
 * Repone el stock y la venta deja de contar en el cierre de la caja abierta. Enter confirma, Esc cancela.
 * Si quien opera no es admin, pide la autorización de un administrador (admin + PIN).
 */

import { useState, type FormEvent } from 'react'
import { SupervisorFields, useSupervisorForm, type SupervisorAuth } from '../../auth'
import { Modal } from '../../../shared/components/Modal'
import { formatTime } from '../../../shared/lib/dates'
import { formatMoney } from '../../../shared/lib/format'
import { salesErrorMessage } from '../hooks/useSalesHistory'
import type { SaleHistoryItem } from '../types'

interface CancelSaleModalProps {
  sale: SaleHistoryItem
  onConfirm: (saleId: string, supervisor?: SupervisorAuth) => Promise<void>
  onClose: () => void
}

export function CancelSaleModal({ sale, onConfirm, onClose }: CancelSaleModalProps) {
  const supervisorForm = useSupervisorForm()
  const [error, setError] = useState('')
  const [cancelling, setCancelling] = useState(false)

  const confirm = async (e?: FormEvent) => {
    e?.preventDefault()
    if (cancelling || !supervisorForm.ready) return
    setError('')
    setCancelling(true)
    try {
      await onConfirm(sale.id, supervisorForm.supervisor)
    } catch (err) {
      setError(salesErrorMessage(err, 'No se pudo anular la venta.'))
      supervisorForm.resetPin()
      setCancelling(false)
    }
  }

  return (
    <Modal title="Anular venta" size="sm" onClose={onClose}>
      <form onSubmit={(e) => void confirm(e)} noValidate>
        <p>
          ¿Anular la venta de las <strong>{formatTime(sale.timestamp)}</strong> por{' '}
          <strong>{formatMoney(sale.total_amount)}</strong>? Se repone el stock de sus productos y deja de contar en
          el cierre de caja.
        </p>
        <SupervisorFields form={supervisorForm} idPrefix="cancel-sale" disabled={cancelling} />
        {error && (
          <div className="msg msg-error" role="alert">
            {error}
          </div>
        )}
        <div className="sales-history-modal-actions">
          <button type="button" className="btn btn-secondary" onClick={onClose}>
            Cancelar
          </button>
          <button
            type="submit"
            className="btn btn-danger"
            autoFocus={!supervisorForm.required}
            disabled={cancelling || !supervisorForm.ready}
          >
            {cancelling ? 'Anulando…' : 'Anular venta'}
          </button>
        </div>
      </form>
    </Modal>
  )
}
