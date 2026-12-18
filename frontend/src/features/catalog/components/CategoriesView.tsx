/**
 * Admin › Categorías: alta desde un modal (o reactivación de una dada de baja con el mismo nombre),
 * renombrado en la fila, baja lógica con confirmación e importación desde Excel/CSV.
 * Muestra cuántos productos activos usa cada una.
 */

import { useState, type KeyboardEvent } from 'react'
import { useCategories } from '../hooks/useCategories'
import { errorMessage } from '../hooks/useInventory'
import type { Category } from '../types'
import { CategoryImportModal } from './CategoryImportModal'
import { CreateCategoryModal } from './CreateCategoryModal'
import { DeleteCategoryModal } from './DeleteCategoryModal'
import './InventoryView.css'
import './CategoriesView.css'

type Notice = { type: 'success' | 'error'; text: string }

export function CategoriesView() {
  const { categories, productCounts, status, error, reload, createCategory, renameCategory, deleteCategory } =
    useCategories()
  const [createOpen, setCreateOpen] = useState(false)
  const [editing, setEditing] = useState<{ id: number; name: string } | null>(null)
  const [saving, setSaving] = useState(false)
  const [toDelete, setToDelete] = useState<Category | null>(null)
  const [notice, setNotice] = useState<Notice | null>(null)
  const [importOpen, setImportOpen] = useState(false)

  const handleCreate = async (name: string) => {
    const created = await createCategory(name)
    setCreateOpen(false)
    setNotice({ type: 'success', text: `Categoría «${created.name}» creada.` })
    return created
  }

  const startEdit = (category: Category) => {
    setNotice(null)
    setEditing({ id: category.id, name: category.name })
  }

  const saveEdit = async () => {
    if (!editing || saving) return
    const name = editing.name.trim()
    const original = categories.find((c) => c.id === editing.id)
    if (!name) {
      setNotice({ type: 'error', text: 'El nombre no puede estar vacío.' })
      return
    }
    if (original && original.name === name) {
      setEditing(null)
      return
    }
    setSaving(true)
    try {
      await renameCategory(editing.id, name)
      setEditing(null)
      setNotice({ type: 'success', text: 'Categoría renombrada.' })
    } catch (err) {
      setNotice({ type: 'error', text: errorMessage(err, 'No se pudo renombrar la categoría.') })
    } finally {
      setSaving(false)
    }
  }

  const onEditKeyDown = (e: KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Enter') {
      e.preventDefault()
      void saveEdit()
    } else if (e.key === 'Escape') {
      e.preventDefault()
      setEditing(null)
    }
  }

  const handleDelete = async (categoryId: number) => {
    await deleteCategory(categoryId)
    setToDelete(null)
    setNotice({ type: 'success', text: 'Categoría dada de baja.' })
  }

  return (
    <section className="inventory">
      <header className="inventory-header">
        <h2 className="inventory-title">Categorías</h2>
        <div className="inventory-toolbar">
          <button
            type="button"
            className="btn btn-primary"
            onClick={() => {
              setNotice(null)
              setEditing(null)
              setCreateOpen(true)
            }}
          >
            Crear categoría
          </button>
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => {
              setNotice(null)
              setEditing(null)
              setImportOpen(true)
            }}
          >
            Importar desde Excel
          </button>
        </div>
      </header>

      {error && (
        <div className="msg msg-error" role="alert">
          {error}
        </div>
      )}
      {notice && (
        <div className={`msg msg-${notice.type}`} role={notice.type === 'error' ? 'alert' : 'status'}>
          {notice.text}
        </div>
      )}

      <div className="card inventory-table-wrap">
        <table className="table categories-table">
          <thead>
            <tr>
              <th>Nombre</th>
              <th className="text-right categories-count">Productos</th>
              <th aria-label="Acciones" />
            </tr>
          </thead>
          <tbody>
            {categories.length === 0 ? (
              <tr>
                <td colSpan={3} className="table-empty">
                  {status === 'loading' ? 'Cargando…' : 'No hay categorías cargadas'}
                </td>
              </tr>
            ) : (
              categories.map((category, index) => {
                const isEditing = editing?.id === category.id
                return (
                  <tr key={category.id} className={index % 2 === 1 ? 'inventory-row-alt' : undefined}>
                    <td>
                      {isEditing ? (
                        <input
                          className="input categories-edit"
                          aria-label={`Nuevo nombre de ${category.name}`}
                          maxLength={100}
                          autoFocus
                          value={editing.name}
                          disabled={saving}
                          onChange={(e) => setEditing({ id: category.id, name: e.target.value })}
                          onKeyDown={onEditKeyDown}
                        />
                      ) : (
                        <span className="badge">{category.name}</span>
                      )}
                    </td>
                    <td className="text-right inventory-muted categories-count">
                      {productCounts.get(category.id) ?? 0}
                    </td>
                    <td className="inventory-actions categories-actions">
                      {isEditing ? (
                        <>
                          <button type="button" className="btn btn-primary btn-sm" disabled={saving} onClick={() => void saveEdit()}>
                            {saving ? 'Guardando…' : 'Guardar'}
                          </button>
                          <button type="button" className="btn btn-secondary btn-sm" onClick={() => setEditing(null)}>
                            Cancelar
                          </button>
                        </>
                      ) : (
                        <>
                          <button type="button" className="btn btn-secondary btn-sm" onClick={() => startEdit(category)}>
                            Renombrar
                          </button>
                          <button
                            type="button"
                            className="btn btn-danger-ghost btn-sm"
                            title="Dar de baja"
                            onClick={() => {
                              setNotice(null)
                              setEditing(null)
                              setToDelete(category)
                            }}
                          >
                            Borrar
                          </button>
                        </>
                      )}
                    </td>
                  </tr>
                )
              })
            )}
          </tbody>
        </table>
      </div>
      <div className="inventory-footer">
        {categories.length} categoría{categories.length !== 1 ? 's' : ''}. Renombrar: Enter guarda, Esc cancela.
      </div>

      {createOpen && (
        <CreateCategoryModal
          categories={categories}
          onCreate={handleCreate}
          onClose={() => setCreateOpen(false)}
        />
      )}
      {importOpen && (
        <CategoryImportModal onImported={() => void reload()} onClose={() => setImportOpen(false)} />
      )}
      {toDelete && (
        <DeleteCategoryModal
          category={toDelete}
          productCount={productCounts.get(toDelete.id) ?? 0}
          onConfirm={handleDelete}
          onClose={() => setToDelete(null)}
        />
      )}
    </section>
  )
}
