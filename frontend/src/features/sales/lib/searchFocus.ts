/** Id del input del buscador: otros componentes del panel le devuelven el foco. */
export const SEARCH_INPUT_ID = 'sales-product-search'

/** Devuelve el foco al buscador para que el escáner no pierda caracteres. */
export function focusSearchInput(): void {
  document.getElementById(SEARCH_INPUT_ID)?.focus()
}
