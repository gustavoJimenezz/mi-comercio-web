/**
 * Ayuda fija al pie del formulario de producto: qué es una variante y dos ejemplos cortos
 * (mercadería y textil) en mini capturas. Contenido estático.
 */

import './VariantHelp.css'

interface Example {
  kind: string
  product: string
  rows: { variant: string; price: string; stock: string }[]
}

const EXAMPLES: Example[] = [
  {
    kind: 'Mercadería',
    product: 'Gaseosa cola',
    rows: [
      { variant: '500 ml', price: '$ 1.200,00', stock: '24' },
      { variant: '1,5 L', price: '$ 2.500,00', stock: '12' },
    ],
  },
  {
    kind: 'Textil',
    product: 'Remera básica',
    rows: [
      { variant: 'Talle S', price: '$ 15.000,00', stock: '4' },
      { variant: 'Talle M', price: '$ 15.000,00', stock: '5' },
    ],
  },
]

export function VariantHelp() {
  return (
    <aside className="variant-help" aria-label="Ayuda: qué es una variante">
      <p>
        <strong>¿Qué es una variante?</strong> Es cada versión del producto que se vende por separado, con su
        propio código de barras, precio y stock. Si el producto se vende de una sola forma, dejá{' '}
        <strong>Estándar</strong>. Si tiene tamaños, talles, colores o sabores, agregá una variante por cada uno
        con <strong>+ Agregar variante</strong>.
      </p>

      <div className="variant-help-examples">
        {EXAMPLES.map((ex) => (
          <figure key={ex.kind} className="variant-help-shot">
            <div className="variant-help-shot-bar">
              <span className="variant-help-shot-kind">{ex.kind}</span>
              <span className="variant-help-shot-product">{ex.product}</span>
            </div>
            <table className="variant-help-shot-table">
              <thead>
                <tr>
                  <th>Variante</th>
                  <th className="text-right">Precio</th>
                  <th className="text-right">Stock</th>
                </tr>
              </thead>
              <tbody>
                {ex.rows.map((row) => (
                  <tr key={row.variant}>
                    <td className="variant-help-shot-variant">{row.variant}</td>
                    <td className="text-right">{row.price}</td>
                    <td className="text-right">{row.stock}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            <figcaption className="variant-help-caption">
              En la venta: «{ex.product} — {ex.rows[0].variant}»
            </figcaption>
          </figure>
        ))}
      </div>
    </aside>
  )
}
