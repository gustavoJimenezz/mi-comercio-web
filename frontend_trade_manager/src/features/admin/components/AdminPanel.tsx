/**
 * Panel de administrador: menú lateral con las secciones y área de contenido con la sección activa.
 * Las secciones se agregan una por vez según `doc/plan-frontend-nuevo.md`.
 */

import { useState } from 'react'
import { DevicesView } from '../../auth'
import { CashHistoryView } from '../../cash'
import { CategoriesView, InventoryView } from '../../catalog'
import { ImportView } from '../../import'
import { SalesHistoryView } from '../../sales'
import { RestockView } from '../../stock'
import { UsersView } from '../../users'
import './AdminPanel.css'

/** Secciones disponibles del panel de administrador. */
type AdminSection =
  | 'inventory'
  | 'categories'
  | 'restock'
  | 'import'
  | 'cash_history'
  | 'sales_history'
  | 'users'
  | 'devices'

interface NavItem {
  key: AdminSection
  label: string
}

const NAV_ITEMS: NavItem[] = [
  { key: 'inventory', label: 'Inventario' },
  { key: 'categories', label: 'Categorías' },
  { key: 'restock', label: 'Reponer stock' },
  { key: 'import', label: 'Importar lista' },
  { key: 'cash_history', label: 'Historial de caja' },
  { key: 'sales_history', label: 'Historial de ventas' },
  { key: 'users', label: 'Usuarios' },
  { key: 'devices', label: 'Equipos autorizados' },
]

export function AdminPanel() {
  const [section, setSection] = useState<AdminSection>('inventory')

  return (
    <div className="admin-panel">
      <nav className="admin-sidebar" aria-label="Secciones de administración">
        {NAV_ITEMS.map((item) => (
          <button
            key={item.key}
            type="button"
            className={`admin-sidebar-item${section === item.key ? ' active' : ''}`}
            aria-current={section === item.key ? 'page' : undefined}
            onClick={() => setSection(item.key)}
          >
            {item.label}
          </button>
        ))}
      </nav>

      <section className="admin-content">
        {section === 'inventory' && <InventoryView />}
        {section === 'categories' && <CategoriesView />}
        {section === 'restock' && <RestockView />}
        {section === 'import' && <ImportView />}
        {section === 'cash_history' && <CashHistoryView />}
        {section === 'sales_history' && <SalesHistoryView />}
        {section === 'users' && <UsersView />}
        {section === 'devices' && <DevicesView />}
      </section>
    </div>
  )
}
