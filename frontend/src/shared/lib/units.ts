/** Unidades que admiten cantidades fraccionarias (espejo de `domain/models/unit.py`). */
const FRACTIONAL_UNITS: ReadonlySet<string> = new Set(['KG', 'GR', 'LT', 'ML', 'MT', 'CM', 'M2'])

/** Unidades ofrecidas en los formularios: `UN` (discreta) y las fraccionables. */
export const UNIT_OPTIONS: readonly string[] = ['UN', 'KG', 'GR', 'LT', 'ML', 'MT', 'CM', 'M2']

/** True si la unidad admite cantidades con decimales (peso, volumen, longitud). */
export function isFractionalUnit(unit: string): boolean {
  return FRACTIONAL_UNITS.has(unit.trim().toUpperCase())
}
