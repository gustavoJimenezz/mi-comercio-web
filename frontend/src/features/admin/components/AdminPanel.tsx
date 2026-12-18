/**
 * Panel de administración: menú lateral con las secciones y área de contenido con la sección activa.
 * Las secciones se filtran por el rol de la sesión: el admin ve todas; el operador, solo
 * Inventario (en modo lectura), Reponer stock, Historial de caja e Historial de ventas.
 * Para el admin, el submenú «Gestor de datos» agrupa el catálogo y la administración de accesos;
 * el operador ve un menú plano, sin el submenú.
 * Un operador puede pasar a administrador desde el pie del menú (valida usuario admin + PIN).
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

/** Secciones disponibles del panel de administración. */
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
  /** Solo visible para usuarios con rol `admin`. */
  adminOnly?: boolean
}

/** Secciones sueltas del menú lateral. */
const NAV_ITEMS: NavItem[] = [
  { key: 'restock', label: 'Reponer stock' },
  { key: 'cash_history', label: 'Historial de caja' },
  { key: 'sales_history', label: 'Historial de ventas' },
]

/** Secciones del submenú «Gestor de datos». */
const DATA_MANAGER_ITEMS: NavItem[] = [
  { key: 'inventory', label: 'Inventario de Productos' },
  { key: 'categories', label: 'Categorías', adminOnly: true },
  { key: 'import', label: 'Importar Productos', adminOnly: true },
  { key: 'users', label: 'Usuarios', adminOnly: true },
  { key: 'devices', label: 'Equipos autorizados', adminOnly: true },
]

interface AdminPanelProps {
  /** `true` si la sesión tiene rol `admin`. */
  isAdmin: boolean
  /** Pide ingresar como administrador (solo se ofrece a quien no lo es). */
  onRequestAdmin: () => void
}

export function AdminPanel({ isAdmin, onRequestAdmin }: AdminPanelProps) {
  const [selected, setSelected] = useState<AdminSection>('inventory')
  const [dataManagerOpen, setDataManagerOpen] = useState(true)

  const visible = (items: NavItem[]) => items.filter((item) => isAdmin || !item.adminOnly)
  const navItems = visible(NAV_ITEMS)
  const dataManagerItems = visible(DATA_MANAGER_ITEMS)
  // Si la sección elegida dejó de estar permitida, se vuelve a Inventario (visible para todos).
  const section = [...navItems, ...dataManagerItems].some((i) => i.key === selected) ? selected : 'inventory'

  const renderItem = (item: NavItem, nested = false) => (
    <button
      key={item.key}
      type="button"
      className={`admin-sidebar-item${nested ? ' nested' : ''}${section === item.key ? ' active' : ''}`}
      aria-current={section === item.key ? 'page' : undefined}
      onClick={() => setSelected(item.key)}
    >
      {item.label}
    </button>
  )

  return (
    <div className="admin-panel">
      <nav className="admin-sidebar" aria-label="Secciones de administración">
        {isAdmin ? (
          <div className="admin-sidebar-group">
            <button
              type="button"
              className="admin-sidebar-group-title"
              aria-expanded={dataManagerOpen}
              aria-controls="admin-data-manager"
              onClick={() => setDataManagerOpen((open) => !open)}
            >
              <span>Gestor de datos</span>
              <span className="admin-sidebar-caret" aria-hidden="true">{dataManagerOpen ? '▾' : '▸'}</span>
            </button>
            {dataManagerOpen && (
              <div id="admin-data-manager" className="admin-sidebar-group-items">
                {dataManagerItems.map((item) => renderItem(item, true))}
              </div>
            )}
          </div>
        ) : (
          // Al operador solo le queda Inventario del submenú: se muestra suelto, sin el grupo.
          dataManagerItems.map((item) => renderItem(item))
        )}

        {navItems.map((item) => renderItem(item))}

        {!isAdmin && (
          <div className="admin-sidebar-footer">
            <button type="button" className="btn btn-secondary btn-sm" onClick={onRequestAdmin}>
              Ingresar como administrador
            </button>
          </div>
        )}
      </nav>

      <section className="admin-content">
        {section === 'inventory' && <InventoryView readOnly={!isAdmin} />}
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
