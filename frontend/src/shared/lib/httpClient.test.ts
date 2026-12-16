import { describe, expect, it } from 'vitest'
import { formatErrorDetail } from './httpClient'

describe('formatErrorDetail', () => {
  it('devuelve el detail cuando es un string', () => {
    expect(formatErrorDetail('PIN incorrecto.', 'fallback')).toBe('PIN incorrecto.')
  })

  it('une los msg de una lista de errores de Pydantic', () => {
    const detail = [
      { type: 'missing', loc: ['body', 'pin'], msg: 'Field required' },
      { type: 'int_parsing', loc: ['body', 'user_id'], msg: 'Input should be a valid integer' },
    ]
    expect(formatErrorDetail(detail, 'fallback')).toBe(
      'Field required · Input should be a valid integer',
    )
  })

  it('usa el fallback si el detail está vacío o no es reconocible', () => {
    expect(formatErrorDetail('', 'fallback')).toBe('fallback')
    expect(formatErrorDetail(undefined, 'fallback')).toBe('fallback')
    expect(formatErrorDetail([{ foo: 1 }], 'fallback')).toBe('fallback')
  })
})
