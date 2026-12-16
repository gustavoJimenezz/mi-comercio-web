/**
 * Confirmación de baja lógica de una categoría (`DELETE /api/categories/{id}`).
 * Los productos conservan la categoría, pero deja de aparecer en el selector. Enter confirma, Esc cancela.
 */

import { useState } from 'react'
import { Modal } from '../../../shared/components/Modal'
import { errorMessage } from '../hooks/useInventory'
import type { Category } from '../types'

interface DeleteCategoryModalProps {
  category: Category
  productCount: number
  onConfirm: (categoryId: number) => Promise<void>
  onClose: () => void
}

export function DeleteCategoryModal({ category, productCount, onConfirm, onClose }: DeleteCategoryModalProps) {
  const [error, setError] = useState('')
  const [deleting, setDeleting] = useState(false)

  const confirm = async () => {
    if (deleting) return
    setError('')
    setDeleting(true)
    try {
      await onConfirm(category.id)
    } catch (err) {
      setError(errorMessage(err, 'No se pudo dar de baja la categoría.'))
      setDeleting(false)
    }
  }

  return (
    <Modal title="Dar de baja categoría" size="sm" onClose={onClose}>
      <p>
        ¿Dar de baja <strong>{category.name}</strong>? Deja de aparecer al cargar productos.
        {productCount > 0 &&
          ` ${productCount === 1 ? 'El producto que la usa la conserva' : `Los ${productCount} productos que la usan la conservan`}, pero ya no se mostrará en el inventario.`}{' '}
        Si más adelante creás una categoría con el mismo nombre, se reactiva.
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
