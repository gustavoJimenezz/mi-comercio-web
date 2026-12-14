/**
 * Estado de Admin › Categorías: categorías activas, cantidad de productos que usa cada una,
 * alta (o reactivación), renombrado y baja lógica.
 */

import { useCallback, useEffect, useMemo, useState } from 'react'
import { catalogAdminService } from '../services/catalogAdminService'
import type { Category, Product } from '../types'
import { errorMessage } from './useInventory'

type LoadStatus = 'loading' | 'ready' | 'error'

/** Ordena por nombre con reglas del español (acentos y mayúsculas). */
function sortByName(list: Category[]): Category[] {
  return [...list].sort((a, b) => a.name.localeCompare(b.name, 'es', { sensitivity: 'base' }))
}

export function useCategories() {
  const [categories, setCategories] = useState<Category[]>([])
  const [products, setProducts] = useState<Product[]>([])
  const [status, setStatus] = useState<LoadStatus>('loading')
  const [error, setError] = useState('')

  const reload = useCallback(async () => {
    setStatus('loading')
    setError('')
    try {
      const [categoryList, productList] = await Promise.all([
        catalogAdminService.listCategories(),
        catalogAdminService.listProducts(),
      ])
      setCategories(sortByName(categoryList))
      setProducts(productList)
      setStatus('ready')
    } catch (err) {
      setError(errorMessage(err, 'No se pudieron cargar las categorías.'))
      setStatus('error')
    }
  }, [])

  useEffect(() => {
    void reload()
  }, [reload])

  /** Productos activos por `category_id`. */
  const productCounts = useMemo(() => {
    const counts = new Map<number, number>()
    for (const p of products) {
      if (p.is_active && p.category_id !== null) counts.set(p.category_id, (counts.get(p.category_id) ?? 0) + 1)
    }
    return counts
  }, [products])

  /** Crea la categoría (o reactiva una dada de baja con ese nombre). Propaga el error del backend. */
  const createCategory = useCallback(async (name: string) => {
    const created = await catalogAdminService.createCategory(name)
    setCategories((prev) => sortByName([...prev.filter((c) => c.id !== created.id), created]))
    return created
  }, [])

  /** Renombra la categoría. Propaga el error del backend. */
  const renameCategory = useCallback(async (categoryId: number, name: string) => {
    const updated = await catalogAdminService.updateCategory(categoryId, name)
    setCategories((prev) => sortByName(prev.map((c) => (c.id === categoryId ? updated : c))))
    return updated
  }, [])

  /** Baja lógica; la quita de la lista. Propaga el error del backend. */
  const deleteCategory = useCallback(async (categoryId: number) => {
    await catalogAdminService.deleteCategory(categoryId)
    setCategories((prev) => prev.filter((c) => c.id !== categoryId))
  }, [])

  return { categories, productCounts, status, error, reload, createCategory, renameCategory, deleteCategory }
}
