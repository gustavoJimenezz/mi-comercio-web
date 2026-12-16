/**
 * Layout de la sesión iniciada: header fijo y área de contenido con scroll propio.
 */

import type { ReactNode } from 'react'
import type { SessionUser } from '../../features/auth'
import { AppHeader } from './AppHeader'
import './AppLayout.css'

/** Vista principal activa: panel de venta o panel de administrador. */
export type AppView = 'sales' | 'admin'

interface AppLayoutProps {
  user: SessionUser
  view: AppView
  onOpenAdmin: () => void
  onOpenSales: () => void
  onOpenProfile: () => void
  onLock: () => void
  onLogout: () => void
  children: ReactNode
}

export function AppLayout({ children, ...headerProps }: AppLayoutProps) {
  return (
    <>
      <AppHeader {...headerProps} />
      <main className="app-content">{children}</main>
    </>
  )
}
