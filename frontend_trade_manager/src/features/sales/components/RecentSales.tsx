/**
 * Últimas ventas del día con acceso al historial completo (F8). Estructura, sin datos todavía.
 */

export function RecentSales() {
  return (
    <section className="card sales-card sales-history">
      <header className="sales-card-header">
        <h2 className="sales-card-title">Historial de compras realizadas</h2>
        <button type="button" className="sales-link" disabled>
          Ver historial completo (F8)
        </button>
      </header>
      <div className="sales-table-scroll">
        <table className="table">
          <thead>
            <tr>
              <th>Nº venta</th>
              <th>Hora</th>
              <th>Medio de pago</th>
              <th className="text-right">Total</th>
              <th className="text-right">Acciones</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td colSpan={5} className="table-empty">
                Todavía no hay ventas registradas hoy.
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </section>
  )
}
