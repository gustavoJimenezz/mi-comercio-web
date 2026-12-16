/**
 * Modal base: overlay, título y cuerpo con scroll propio.
 * Esc, clic fuera del contenido o la "×" cierran (`onClose`), salvo con `dismissible={false}`:
 * en ese caso el modal solo se cierra desde su propio contenido (ej. apertura de caja obligatoria).
 */

import { useEffect, useId, type ReactNode } from 'react'
import './Modal.css'

export type ModalSize = 'sm' | 'md' | 'lg'

interface ModalProps {
  title: string
  onClose?: () => void
  size?: ModalSize
  /** Si es `false`, Esc, el clic afuera y la "×" no cierran. Por defecto `true`. */
  dismissible?: boolean
  children: ReactNode
}

export function Modal({ title, onClose, size = 'md', dismissible = true, children }: ModalProps) {
  const titleId = useId()
  const close = dismissible ? onClose : undefined

  useEffect(() => {
    if (!close) return
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault()
        close()
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [close])

  return (
    <div className="modal-overlay" onMouseDown={close}>
      <div
        className={`modal modal-${size}`}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        onMouseDown={(e) => e.stopPropagation()}
      >
        <header className="modal-header">
          <h2 id={titleId} className="modal-title">{title}</h2>
          {close && (
            <button type="button" className="modal-close" aria-label="Cerrar" onClick={close}>
              ×
            </button>
          )}
        </header>
        <div className="modal-body">{children}</div>
      </div>
    </div>
  )
}
