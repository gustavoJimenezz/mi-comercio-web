/**
 * Confirmación de baja lógica de un producto (`DELETE /api/products/{id}`).
 * El historial de ventas se conserva. Enter confirma, Esc cancela.
 */

import { useState } from 'react'
import { Modal } from '../../../shared/components/Modal'
import { errorMessage } from '../hooks/useInventory'
import type { Product } from '../types'

interface DeleteProductModalProps {
  product: Product
  onConfirm: (productId: number) => Promise<void>
  onClose: () => void
}

export function DeleteProductModal({ product, onConfirm, onClose }: DeleteProductModalProps) {
  const [error, setError] = useState('')
  const [deleting, setDeleting] = useState(false)
  const activeVariants = product.variants.filter((v) => v.is_active).length

  const confirm = async () => {
    if (deleting) return
    setError('')
    setDeleting(true)
    try {
      await onConfirm(product.id)
    } catch (err) {
      setError(errorMessage(err, 'No se pudo dar de baja el producto.'))
      setDeleting(false)
    }
  }

  return (
    <Modal title="Dar de baja producto" size="sm" onClose={onClose}>
      <p>
        ¿Dar de baja <strong>{product.name}</strong>
        {activeVariants > 1 ? ` y sus ${activeVariants} variantes` : ''}? Deja de aparecer en la venta;
        el historial se conserva.
      </p>
      {error && (
        <div className="msg msg-error" role="alert">
          {error}
        </div>
      )}
      <div className="inventory-modal-actions">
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
