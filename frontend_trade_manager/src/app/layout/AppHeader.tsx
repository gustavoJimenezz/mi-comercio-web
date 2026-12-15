/**
 * Header fijo: marca (nombre del comercio desde `VITE_COMPANY_NAME`), estado de caja, cajero, hora y fecha locales, y menú de configuración
 * (Administración / Volver a ventas según la vista activa, Editar mi perfil, Bloquear pantalla y Salir).
 * El estado de caja se lee del store del feature `cash`.
 */

import { useEffect, useRef, useState } from 'react'
import type { SessionUser } from '../../features/auth'
import { useCashStore, type CashStateResponse } from '../../features/cash'
import { Avatar } from '../../shared/components/Avatar'
import { useClock } from '../../shared/hooks/useClock'
import { appConfig } from '../config'
import type { AppView } from './AppLayout'

interface AppHeaderProps {
  user: SessionUser
  view: AppView
  /** Abre el panel de administración con la sesión actual (las secciones se filtran por rol). */
  onOpenAdmin: () => void
  /** Vuelve al panel de venta. */
  onOpenSales: () => void
  /** Abre «Editar mi perfil» (pide el PIN actual antes de mostrar el formulario). */
  onOpenProfile: () => void
  /** Bloquea la pantalla (la sesión sigue abierta; se desbloquea con el PIN). */
  onLock: () => void
  onLogout: () => void
}

const timeFormat: Intl.DateTimeFormatOptions = { hour: '2-digit', minute: '2-digit' }
const dateFormat: Intl.DateTimeFormatOptions = { day: '2-digit', month: '2-digit', year: 'numeric' }

/** "Caja abierta · desde HH:MM", "Caja cerrada" o "Caja: —" mientras no se conoce el estado. */
function cashLabel(cash: CashStateResponse | null): string {
  if (!cash) return 'Caja: —'
  if (!cash.is_open) return 'Caja cerrada'
  // `opened_at` llega sin zona (hora local del servidor): se toma HH:MM del texto.
  const time = cash.opened_at?.slice(11, 16)
  return time ? `Caja abierta · desde ${time}` : 'Caja abierta'
}

export function AppHeader({ user, view, onOpenAdmin, onOpenSales, onOpenProfile, onLock, onLogout }: AppHeaderProps) {
  const now = useClock()
  const cash = useCashStore((s) => s.state)
  const [menuOpen, setMenuOpen] = useState(false)
  const menuRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!menuOpen) return
    const onPointerDown = (e: PointerEvent) => {
      if (!menuRef.current?.contains(e.target as Node)) setMenuOpen(false)
    }
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setMenuOpen(false)
    }
    document.addEventListener('pointerdown', onPointerDown)
    document.addEventListener('keydown', onKeyDown)
    return () => {
      document.removeEventListener('pointerdown', onPointerDown)
      document.removeEventListener('keydown', onKeyDown)
    }
  }, [menuOpen])

  /** Cierra el menú antes de ejecutar la acción elegida. */
  const select = (action: () => void) => () => {
    setMenuOpen(false)
    action()
  }

  return (
    <header className="app-header">
      <div className="app-header-left">
        <div className="app-brand">
          <span className="app-brand-tag">{appConfig.companyName}</span>
          <span className="app-brand-title">SISTEMA DE VENTAS</span>
        </div>
        <span className="badge">{cashLabel(cash)}</span>
      </div>

      <div className="app-header-right">
        <span className="badge app-header-user">
          <Avatar name={user.user_name} url={user.avatar_url} size="sm" />
          Cajero: {user.user_name}
        </span>
        <span className="app-header-sep">•</span>
        <span className="badge">{now.toLocaleTimeString('es-AR', timeFormat)}</span>
        <span className="app-header-sep">•</span>
        <span className="badge">{now.toLocaleDateString('es-AR', dateFormat)}</span>

        <div className="app-menu" ref={menuRef}>
          <button
            type="button"
            className="app-menu-trigger"
            aria-label="Configuración"
            aria-haspopup="menu"
            aria-expanded={menuOpen}
            onClick={() => setMenuOpen((open) => !open)}
          >
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <circle cx="12" cy="12" r="3" />
              <path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06A1.65 1.65 0 0 0 4.68 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 9 4.68a1.65 1.65 0 0 0 1-1.51V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06A1.65 1.65 0 0 0 19.4 9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z" />
            </svg>
          </button>
          {menuOpen && (
            <div className="app-menu-list" role="menu">
              {view === 'admin' ? (
                <button type="button" role="menuitem" className="app-menu-item" onClick={select(onOpenSales)}>
                  Volver a ventas
                </button>
              ) : (
                <button type="button" role="menuitem" className="app-menu-item" onClick={select(onOpenAdmin)}>
                  Administración
                </button>
              )}
              <button type="button" role="menuitem" className="app-menu-item" onClick={select(onOpenProfile)}>
                Editar mi perfil
              </button>
              <button type="button" role="menuitem" className="app-menu-item" onClick={select(onLock)}>
                Bloquear pantalla
              </button>
              <button type="button" role="menuitem" className="app-menu-item app-menu-item-danger" onClick={select(onLogout)}>
                Salir
              </button>
            </div>
          )}
        </div>
      </div>
    </header>
  )
}
