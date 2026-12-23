/**
 * Estado de Admin › Inventario: productos y categorías activos, alta/edición y baja lógica.
 */

import { useCallback, useEffect, useState } from 'react'
import { ApiError } from '../../../shared/lib/httpClient'
import {
  toProductCreate,
  toProductUpdate,
  toStockAdjustment,
  toVariantCreate,
  toVariantUpdate,
  type ProductDraft,
} from '../lib/productForm'
import { catalogAdminService } from '../services/catalogAdminService'
import type { Category, Product } from '../types'

type LoadStatus = 'loading' | 'ready' | 'error'

/** Mensaje del backend o un texto genérico. */
export function errorMessage(err: unknown, fallback: string): string {
  return err instanceof ApiError ? err.message : fallback
}

/**
 * Edición de un producto existente. No es atómica (varios requests):
 * ficha → variantes editadas → ajustes de stock → variantes nuevas → bajas.
 * Los ajustes van después del `PUT` de cada variante para que el servidor valide la fracción
 * contra la unidad nueva (spec 013). Las bajas van al final para que el producto nunca quede
 * sin variantes activas (eso lo daría de baja entero).
 */
async function updateExisting(product: Product, draft: ProductDraft): Promise<void> {
  const productBody = toProductUpdate(draft, product)
  if (productBody) await catalogAdminService.updateProduct(product.id, productBody)

  for (const variant of draft.variants) {
    if (variant.original === null) continue
    const body = toVariantUpdate(variant)
    if (body) await catalogAdminService.updateVariant(variant.original.id, body)
  }
  for (const variant of draft.variants) {
    if (variant.original === null) continue
    const targetStock = toStockAdjustment(variant)
    if (targetStock !== null) await catalogAdminService.adjustStock(variant.original.id, targetStock)
  }
  for (const variant of draft.variants) {
    if (variant.original === null) await catalogAdminService.addVariant(product.id, toVariantCreate(variant))
  }
  for (const variantId of draft.removedVariantIds) {
    await catalogAdminService.deleteVariant(variantId)
  }
}

export function useInventory() {
  const [products, setProducts] = useState<Product[]>([])
  const [categories, setCategories] = useState<Category[]>([])
  const [status, setStatus] = useState<LoadStatus>('loading')
  const [error, setError] = useState('')

  const reload = useCallback(async () => {
    setStatus('loading')
    setError('')
    try {
      const [productList, categoryList] = await Promise.all([
        catalogAdminService.listProducts(),
        catalogAdminService.listCategories(),
      ])
      setProducts(productList)
      setCategories(categoryList)
      setStatus('ready')
    } catch (err) {
      setError(errorMessage(err, 'No se pudo cargar el inventario.'))
      setStatus('error')
    }
  }, [])

  useEffect(() => {
    void reload()
  }, [reload])

  /**
   * Crea (`product === null`) o edita un producto y recarga la lista.
   * Si una edición falla a mitad de camino, igual recarga para mostrar lo que sí se guardó.
   */
  const saveProduct = useCallback(
    async (draft: ProductDraft, product: Product | null) => {
      try {
        if (product === null) await catalogAdminService.createProduct(toProductCreate(draft))
        else await updateExisting(product, draft)
      } finally {
        void reload()
      }
    },
    [reload],
  )

  /** Baja lógica del producto y sus variantes; lo quita de la lista sin recargar. */
  const deleteProduct = useCallback(async (productId: number) => {
    await catalogAdminService.deleteProduct(productId)
    setProducts((prev) => prev.filter((p) => p.id !== productId))
  }, [])

  return { products, categories, status, error, reload, saveProduct, deleteProduct }
}
