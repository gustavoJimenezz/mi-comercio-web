/**
 * Panel principal de venta (F1).
 * Columna izquierda: buscador, carrito e historial del día. Columna derecha: resumen y acciones.
 * Al pie, a todo el ancho, el aviso con la descripción de los atajos.
 * F2 abre "Consultar precio"; F4 abre el cobro si hay productos en el carrito; F9 abre el cierre de caja
 * o, con la caja cerrada y la apertura descartada, vuelve a pedirla (igual que el botón "Abrir caja").
 * Los atajos se ignoran mientras haya un modal abierto (propio o externo, vía `shortcutsEnabled`).
 * Con la caja cerrada, F2 y F4 no hacen nada.
 */

import { useCallback, useEffect, useState } from 'react'
import { formatMoney } from '../../../shared/lib/format'
import { CloseCashModal, useCashStore } from '../../cash'
import { useCartStore } from '../hooks/useCartStore'
import type { CheckoutResult } from '../hooks/useCheckout'
import { CartTable } from './CartTable'
import { CheckoutModal } from './CheckoutModal'
import { PriceCheckModal } from './PriceCheckModal'
import { ProductSearch } from './ProductSearch'
import { RecentSales } from './RecentSales'
import { SaleActions } from './SaleActions'
import { SaleSummary } from './SaleSummary'
import { ShortcutsHint } from './ShortcutsHint'
import { focusSearchInput } from '../lib/searchFocus'
import './SalesPanel.css'

type PanelModal = 'none' | 'priceCheck' | 'checkout' | 'closeCash'

const TOAST_MS = 5000

interface SalesPanelProps {
  /** `false` mientras otro modal de la app (ej. acceso de administrador) está abierto. Por defecto `true`. */
  shortcutsEnabled?: boolean
}

export function SalesPanel({ shortcutsEnabled = true }: SalesPanelProps) {
  const [modal, setModal] = useState<PanelModal>('none')
  const [toast, setToast] = useState('')
  const hasItems = useCartStore((s) => s.items.length > 0)
  const cashOpen = useCashStore((s) => s.state?.is_open ?? false)
  const cashReady = useCashStore((s) => s.status === 'ready')
  const openPromptDismissed = useCashStore((s) => s.openPromptDismissed)
  const refreshCash = useCashStore((s) => s.refresh)

  const closeModal = useCallback(() => setModal('none'), [])
  const openPriceCheck = useCallback(() => setModal('priceCheck'), [])
  const openCloseCash = useCallback(() => setModal('closeCash'), [])
  const openCheckout = useCallback(() => {
    if (hasItems) setModal('checkout')
  }, [hasItems])

  const handleSaleDone = useCallback((result: CheckoutResult) => {
    setModal('none')
    setToast(`Venta registrada · Vuelto: ${formatMoney(result.change)}`)
    focusSearchInput()
  }, [])

  useEffect(() => {
    if (!toast) return
    const timer = window.setTimeout(() => setToast(''), TOAST_MS)
    return () => window.clearTimeout(timer)
  }, [toast])

  useEffect(() => {
    if (!shortcutsEnabled || modal !== 'none') return
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key !== 'F2' && e.key !== 'F4' && e.key !== 'F9') return
      // Evita la acción por defecto del navegador para estas teclas.
      e.preventDefault()
      if (e.key === 'F2') {
        if (cashOpen) setModal('priceCheck')
      } else if (e.key === 'F4') {
        if (cashOpen && hasItems) setModal('checkout')
      } else if (cashOpen) {
        setModal('closeCash')
      } else if (cashReady && openPromptDismissed) {
        // Solo si la apertura fue descartada: mientras está en pantalla, no se duplica la consulta.
        void refreshCash()
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [shortcutsEnabled, modal, cashOpen, cashReady, openPromptDismissed, refreshCash, hasItems])

  return (
    <div className="sales-panel">
      <div className="sales-main">
        <ProductSearch />
        <CartTable />
        <RecentSales />
      </div>
      <aside className="sales-side">
        <SaleSummary />
        {toast && <p className="msg msg-success sales-toast" role="status">{toast}</p>}
        <SaleActions onPriceCheck={openPriceCheck} onCheckout={openCheckout} onCloseCash={openCloseCash} />
      </aside>
      <ShortcutsHint />
      {modal === 'priceCheck' && <PriceCheckModal onClose={closeModal} />}
      {modal === 'checkout' && <CheckoutModal onClose={closeModal} onSuccess={handleSaleDone} />}
      {modal === 'closeCash' && <CloseCashModal onClose={closeModal} hasPendingItems={hasItems} />}
    </div>
  )
}
