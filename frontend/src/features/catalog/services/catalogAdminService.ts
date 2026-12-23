/**
 * Llamadas HTTP de administración del catálogo: `/api/products`, `/api/variants` (incluido el ajuste
 * de stock), `/api/categories` y `/api/import/categories`.
 */

import { httpClient } from '../../../shared/lib/httpClient'
import type {
  Category,
  CategoryImportResult,
  Product,
  ProductCreateRequest,
  ProductUpdateRequest,
  StockAdjustmentRequest,
  VariantAdmin,
  VariantCreateRequest,
  VariantUpdateRequest,
} from '../types'

export const catalogAdminService = {
  /** Productos activos con sus variantes, ordenados por nombre. */
  listProducts: () => httpClient.get<Product[]>('/products'),

  /** Categorías activas, ordenadas por nombre. */
  listCategories: () => httpClient.get<Category[]>('/categories'),

  /** Crea una categoría; si hay una dada de baja con ese nombre, la reactiva (admin). */
  createCategory: (name: string) => httpClient.post<Category>('/categories', { name }),

  /** Renombra una categoría (admin). */
  updateCategory: (categoryId: number, name: string) =>
    httpClient.put<Category>(`/categories/${categoryId}`, { name }),

  /** Baja lógica de una categoría; los productos conservan su `category_id` (admin). */
  deleteCategory: (categoryId: number) => httpClient.delete<void>(`/categories/${categoryId}`),

  /** Crea o reactiva categorías desde un CSV/XLSX/XLS, en una sola transacción (admin). */
  importCategories: (file: File) => {
    const form = new FormData()
    form.append('file', file)
    return httpClient.postForm<CategoryImportResult>('/import/categories', form)
  },

  /** Alta de un producto con sus variantes (admin). */
  createProduct: (body: ProductCreateRequest) => httpClient.post<Product>('/products', body),

  /** Edita nombre y categoría del producto (admin). */
  updateProduct: (productId: number, body: ProductUpdateRequest) =>
    httpClient.put<Product>(`/products/${productId}`, body),

  /** Baja lógica del producto y de todas sus variantes (admin). */
  deleteProduct: (productId: number) => httpClient.delete<void>(`/products/${productId}`),

  /** Agrega una variante a un producto existente (admin). */
  addVariant: (productId: number, body: VariantCreateRequest) =>
    httpClient.post<VariantAdmin>(`/products/${productId}/variants`, body),

  /** Edita una variante, sin tocar el stock (admin). */
  updateVariant: (variantId: number, body: VariantUpdateRequest) =>
    httpClient.put<VariantAdmin>(`/variants/${variantId}`, body),

  /** Fija el stock final de una variante con un movimiento `ADJUSTMENT`, sin nota (admin). */
  adjustStock: (variantId: number, targetStock: string) => {
    const body: StockAdjustmentRequest = { movement_type: 'ADJUSTMENT', target_stock: targetStock }
    return httpClient.post<unknown>(`/variants/${variantId}/stock-movements`, body)
  },

  /** Baja lógica de una variante (admin). */
  deleteVariant: (variantId: number) => httpClient.delete<void>(`/variants/${variantId}`),
}
