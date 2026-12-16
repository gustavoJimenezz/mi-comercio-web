/**
 * Aviso al pie del panel de venta: describe cada atajo de teclado (F2, F4 y F9).
 * El texto de F9 cambia según el estado de la caja (cerrar o abrir).
 */

import { useCashStore } from '../../cash'

export function ShortcutsHint() {
  const cashOpen = useCashStore((s) => s.state?.is_open ?? false)

  return (
    <footer className="card sales-shortcuts" aria-label="Atajos de teclado">
      <span className="sales-shortcuts-title">Atajos de teclado</span>
      <ul className="sales-shortcuts-list">
        <li>
          <kbd>F2</kbd> <strong>Consultar precio:</strong> busca un producto y muestra su precio y stock, sin
          agregarlo a la venta.
        </li>
        <li>
          <kbd>F4</kbd> <strong>Cobrar:</strong> abre el cobro de la venta actual. Solo funciona con productos en el
          carrito.
        </li>
        <li>
          <kbd>F9</kbd>{' '}
          {cashOpen ? (
            <>
              <strong>Cerrar caja:</strong> abre el cierre y arqueo del turno.
            </>
          ) : (
            <>
              <strong>Abrir caja:</strong> vuelve a pedir la apertura de caja para poder vender.
            </>
          )}
        </li>
      </ul>
    </footer>
  )
}
