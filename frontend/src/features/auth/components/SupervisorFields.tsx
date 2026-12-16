/**
 * Campos de autorización de supervisor (administrador + PIN) para incrustar en el modal de una
 * acción sensible. No renderiza nada si quien opera ya es admin.
 */

import type { useSupervisorForm } from '../hooks/useSupervisorForm'

interface SupervisorFieldsProps {
  form: ReturnType<typeof useSupervisorForm>
  /** Prefijo de los `id` de los campos. */
  idPrefix: string
  disabled?: boolean
}

export function SupervisorFields({ form, idPrefix, disabled = false }: SupervisorFieldsProps) {
  if (!form.required) return null
  const adminFieldId = `${idPrefix}-supervisor`
  const pinFieldId = `${idPrefix}-supervisor-pin`

  return (
    <fieldset className="supervisor-fields">
      <legend className="form-label">Autorización de un administrador</legend>
      {form.loadError && (
        <div className="msg msg-error" role="alert">
          {form.loadError}
        </div>
      )}
      <div className="form-group">
        <label className="form-label" htmlFor={adminFieldId}>Administrador</label>
        <select
          id={adminFieldId}
          className="input"
          value={form.adminId ?? ''}
          onChange={(e) => form.setAdminId(e.target.value === '' ? null : Number(e.target.value))}
          disabled={disabled}
        >
          <option value="">Seleccionar administrador…</option>
          {form.admins.map((a) => (
            <option key={a.id} value={a.id}>
              {a.name}
            </option>
          ))}
        </select>
      </div>
      <div className="form-group">
        <label className="form-label" htmlFor={pinFieldId}>PIN del administrador</label>
        <input
          id={pinFieldId}
          type="password"
          inputMode="numeric"
          autoComplete="off"
          className="input"
          placeholder="••••"
          maxLength={8}
          value={form.pin}
          onChange={(e) => form.setPin(e.target.value)}
          disabled={disabled || form.adminId === null}
        />
      </div>
    </fieldset>
  )
}
