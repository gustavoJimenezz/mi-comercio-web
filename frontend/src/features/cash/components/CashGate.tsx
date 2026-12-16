/**
 * Consulta el estado de la caja al montar y exige abrirla antes de vender.
 * Muestra la apertura si no hay caja abierta, o un aviso con reintento si no se pudo consultar.
 * La apertura se puede cerrar sin abrir la caja: vuelve a pedirse en la próxima consulta del estado
 * (al volver al panel de venta o al intentar cobrar).
 */

import { useEffect } from 'react'
import { Modal } from '../../../shared/components/Modal'
import { useCashStore } from '../hooks/useCashStore'
import { OpenCashModal } from './OpenCashModal'
import './CashGate.css'

export function CashGate() {
  const status = useCashStore((s) => s.status)
  const isOpen = useCashStore((s) => s.state?.is_open ?? false)
  const refresh = useCashStore((s) => s.refresh)
  const dismissed = useCashStore((s) => s.openPromptDismissed)
  const dismiss = useCashStore((s) => s.dismissOpenPrompt)

  useEffect(() => {
    void refresh()
  }, [refresh])

  if (status === 'error') {
    return (
      <Modal title="Estado de caja" size="sm" dismissible={false}>
        <div className="msg msg-error" role="alert">No se pudo consultar el estado de la caja.</div>
        <button type="button" className="btn btn-primary btn-full" autoFocus onClick={() => void refresh()}>
          Reintentar
        </button>
      </Modal>
    )
  }
  if (status === 'ready' && !isOpen && !dismissed) return <OpenCashModal onDismiss={dismiss} />
  return null
}
