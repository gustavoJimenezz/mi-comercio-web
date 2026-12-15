/**
 * Raíz de la aplicación. Autenticación en dos capas:
 * 1. Si el navegador no es un equipo autorizado, muestra el ingreso con Google.
 * 2. En un equipo autorizado sin sesión, muestra el login con usuario + PIN.
 * Con sesión: panel de venta (con la apertura de caja si no hay una abierta) o panel de
 * administración, al que se entra directo desde el menú del header con la sesión actual: sus
 * secciones se filtran por rol. Un operador puede pasar a administrador desde el panel validando
 * un usuario admin + PIN (la sesión pasa a ese admin).
 * Desde el menú del header, «Editar mi perfil» abre el perfil propio (pide el PIN actual).
 * Tras `idle_timeout_minutes` sin actividad la pantalla se bloquea; la app sigue montada debajo
 * del bloqueo para no perder la venta en curso.
 */

import { useCallback, useEffect, useState } from 'react'
import { AdminPanel } from '../features/admin'
import { AdminAccessModal, DeviceLoginView, LockScreen, LoginView, useSession } from '../features/auth'
import { CashGate, useCashStore } from '../features/cash'
import { ProfileModal } from '../features/profile'
import { SalesPanel } from '../features/sales'
import { useIdleTimer } from '../shared/hooks/useIdleTimer'
import { AppLayout, type AppView } from './layout/AppLayout'

export default function App() {
  const { status, user, restore, revalidate, lock, logout } = useSession()
  const resetCash = useCashStore((s) => s.reset)
  const [view, setView] = useState<AppView>('sales')
  const [adminAccessOpen, setAdminAccessOpen] = useState(false)
  const [profileOpen, setProfileOpen] = useState(false)

  useEffect(() => {
    void restore()
  }, [restore])

  // Con actividad pero sin requests (ej. armando el carrito), avisa al servidor que el usuario
  // sigue presente, para que no bloquee la sesión por su cuenta.
  const keepAlive = useCallback(() => void revalidate(), [revalidate])

  useIdleTimer({
    timeoutMinutes: user?.idle_timeout_minutes ?? 0,
    onIdle: () => void lock(),
    onActivity: keepAlive,
    enabled: status === 'authenticated',
  })

  const handleLogout = useCallback(() => {
    setView('sales')
    setAdminAccessOpen(false)
    setProfileOpen(false)
    void logout().then(resetCash)
  }, [logout, resetCash])

  if (status === 'checking') return <div className="loading">Cargando…</div>
  if (status === 'no-device') return <DeviceLoginView />
  if (status === 'anonymous' || !user) return <LoginView />

  const locked = status === 'locked'

  return (
    <AppLayout
      user={user}
      view={view}
      onOpenAdmin={() => setView('admin')}
      onOpenSales={() => setView('sales')}
      onOpenProfile={() => setProfileOpen(true)}
      onLock={() => void lock()}
      onLogout={handleLogout}
    >
      {view === 'admin' ? (
        <AdminPanel isAdmin={user.user_role === 'admin'} onRequestAdmin={() => setAdminAccessOpen(true)} />
      ) : (
        <>
          <SalesPanel shortcutsEnabled={!adminAccessOpen && !profileOpen && !locked} />
          <CashGate />
        </>
      )}
      {adminAccessOpen && !locked && (
        <AdminAccessModal
          onClose={() => setAdminAccessOpen(false)}
          onSuccess={() => setAdminAccessOpen(false)}
        />
      )}
      {profileOpen && !locked && <ProfileModal onClose={() => setProfileOpen(false)} />}
      {locked && <LockScreen onSwitchUser={handleLogout} />}
    </AppLayout>
  )
}
