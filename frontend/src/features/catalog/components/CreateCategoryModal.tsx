/**
 * Alta de categoría (`POST /api/categories`). Avisa si el nombre ya lo usa una categoría activa
 * (sin distinguir mayúsculas, igual que el backend); si coincide con una dada de baja, el backend la reactiva.
 * Enter crea, Esc cancela.
 */

import { useState, type FormEvent } from 'react'
import { Modal } from '../../../shared/components/Modal'
import { errorMessage } from '../hooks/useInventory'
import type { Category } from '../types'

interface CreateCategoryModalProps {
  /** Categorías activas, para detectar nombres repetidos. */
  categories: Category[]
  onCreate: (name: string) => Promise<Category>
  onClose: () => void
}

export function CreateCategoryModal({ categories, onCreate, onClose }: CreateCategoryModalProps) {
  const [name, setName] = useState('')
  const [error, setError] = useState('')
  const [creating, setCreating] = useState(false)

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    const trimmed = name.trim()
    if (!trimmed || creating) return
    const key = trimmed.toLocaleLowerCase('es')
    const existing = categories.find((c) => c.name.toLocaleLowerCase('es') === key)
    if (existing) {
      setError(`Ya existe la categoría «${existing.name}».`)
      return
    }
    setError('')
    setCreating(true)
    try {
      await onCreate(trimmed)
    } catch (err) {
      setError(errorMessage(err, 'No se pudo crear la categoría.'))
      setCreating(false)
    }
  }

  return (
    <Modal title="Nueva categoría" size="sm" onClose={onClose}>
      <form onSubmit={(e) => void submit(e)} noValidate>
        <div className="form-group">
          <label className="form-label" htmlFor="new-category-name">Nombre</label>
          <input
            id="new-category-name"
            className="input"
            autoFocus
            maxLength={100}
            value={name}
            disabled={creating}
            onChange={(e) => {
              setName(e.target.value)
              setError('')
            }}
          />
        </div>
        {error && (
          <div className="msg msg-error" role="alert">
            {error}
          </div>
        )}
        <div className="inventory-modal-actions">
          <button type="button" className="btn btn-secondary" onClick={onClose}>
            Cancelar
          </button>
          <button type="submit" className="btn btn-primary" disabled={!name.trim() || creating}>
            {creating ? 'Creando…' : 'Crear'}
          </button>
        </div>
      </form>
    </Modal>
  )
}
