/**
 * Admin › Equipos autorizados: navegadores autorizados con una cuenta Google, con su último uso.
 * Cada autorización vence a los `device_auth_days` días (configuración del negocio); revocar un equipo
 * la corta antes y cierra sus sesiones. En ambos casos ese navegador vuelve a pedir el ingreso con Google.
 * Revocar el equipo actual cierra la sesión propia.
 */

import { useCallback, useEffect, useState } from 'react'
import { Modal } from '../../../shared/components/Modal'
import { formatDateTime } from '../../../shared/lib/dates'
import { ApiError } from '../../../shared/lib/httpClient'
import { useSession } from '../hooks/useSession'
import { authService } from '../services/authService'
import type { AuthorizedDevice } from '../types'
import './DevicesView.css'

type Notice = { type: 'success' | 'error'; text: string }

function errorMessage(err: unknown, fallback: string): string {
  return err instanceof ApiError ? err.message : fallback
}

export function DevicesView() {
  const revalidate = useSession((s) => s.revalidate)
  const [devices, setDevices] = useState<AuthorizedDevice[]>([])
  const [loading, setLoading] = useState(true)
  const [notice, setNotice] = useState<Notice | null>(null)
  const [toRevoke, setToRevoke] = useState<AuthorizedDevice | null>(null)
  const [revoking, setRevoking] = useState(false)

  const load = useCallback(async () => {
    setLoading(true)
    try {
      setDevices(await authService.listDevices())
    } catch (err) {
      setNotice({ type: 'error', text: errorMessage(err, 'No se pudieron cargar los equipos.') })
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void load()
  }, [load])

  const confirmRevoke = async () => {
    if (!toRevoke || revoking) return
    setRevoking(true)
    try {
      await authService.revokeDevice(toRevoke.id)
      if (toRevoke.is_current) {
        await revalidate()
        return
      }
      setToRevoke(null)
      setNotice({ type: 'success', text: 'Equipo revocado.' })
      await load()
    } catch (err) {
      setToRevoke(null)
      setNotice({ type: 'error', text: errorMessage(err, 'No se pudo revocar el equipo.') })
    } finally {
      setRevoking(false)
    }
  }

  return (
    <section className="devices">
      <header className="devices-header">
        <h2 className="devices-title">Equipos autorizados</h2>
        <p className="devices-hint">
          Para autorizar un equipo nuevo, abrí el sistema en ese navegador e ingresá con una cuenta Google habilitada.
          Cada autorización vence y el equipo vuelve a pedir el ingreso con Google.
        </p>
      </header>

      {notice && (
        <div className={`msg msg-${notice.type}`} role={notice.type === 'error' ? 'alert' : 'status'}>
          {notice.text}
        </div>
      )}

      <div className="card devices-table-wrap">
        <table className="table">
          <thead>
            <tr>
              <th>Navegador</th>
              <th>Autorizado por</th>
              <th>Autorizado</th>
              <th>Último uso</th>
              <th>Vence</th>
              <th aria-label="Acciones" />
            </tr>
          </thead>
          <tbody>
            {devices.length === 0 ? (
              <tr>
                <td colSpan={6} className="table-empty">
                  {loading ? 'Cargando…' : 'No hay equipos autorizados'}
                </td>
              </tr>
            ) : (
              devices.map((d) => (
                <tr key={d.id}>
                  <td className="devices-label" title={d.label}>
                    {d.label}
                    {d.is_current && <span className="badge devices-current">Este equipo</span>}
                  </td>
                  <td>{d.google_email}</td>
                  <td>{formatDateTime(d.created_at)}</td>
                  <td>{formatDateTime(d.last_seen_at)}</td>
                  <td>{formatDateTime(d.expires_at)}</td>
                  <td className="devices-actions">
                    <button
                      type="button"
                      className="btn btn-danger-ghost btn-sm"
                      onClick={() => {
                        setNotice(null)
                        setToRevoke(d)
                      }}
                    >
                      Revocar
                    </button>
                  </td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      {toRevoke && (
        <Modal title="Revocar equipo" size="sm" onClose={() => setToRevoke(null)} dismissible={!revoking}>
          <p>
            ¿Revocar el acceso de <strong>{toRevoke.label}</strong> ({toRevoke.google_email})? Se cierran sus sesiones
            y ese navegador tendrá que volver a ingresar con Google.
          </p>
          {toRevoke.is_current && (
            <div className="msg msg-error" role="alert">
              Es el equipo que estás usando: vas a salir del sistema.
            </div>
          )}
          <div className="devices-modal-actions">
            <button type="button" className="btn btn-secondary" onClick={() => setToRevoke(null)} disabled={revoking}>
              Cancelar
            </button>
            <button type="button" className="btn btn-danger" autoFocus disabled={revoking} onClick={() => void confirmRevoke()}>
              {revoking ? 'Revocando…' : 'Revocar'}
            </button>
          </div>
        </Modal>
      )}
    </section>
  )
}
