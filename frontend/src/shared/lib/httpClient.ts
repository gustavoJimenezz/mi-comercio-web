/**
 * Cliente HTTP base para la API (`backend/docs/architecture/API-CONTRACT.md` §1).
 *
 * - Todas las rutas cuelgan de `api`, relativa a la página: en producción queda `<ruta base>/api`
 *   (spec 001, RF-29) y en desarrollo `/api`, que el proxy de Vite reenvía a :8000.
 * - Envía siempre la cookie de sesión (`credentials: 'include'`).
 * - Ante una respuesta no-2xx lanza `ApiError` con el `detail` del backend ya formateado.
 * - 401 (sin sesión / equipo no autorizado) y 423 (sesión bloqueada) se notifican además a los
 *   suscriptores de `onAuthError`, para que la app cambie de pantalla sin que cada llamada lo maneje.
 */

const BASE_URL = 'api'

/** Error de la API con el código HTTP y un mensaje listo para mostrar. `status` 0 = sin conexión. */
export class ApiError extends Error {
  readonly status: number

  constructor(status: number, message: string) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

/**
 * Convierte el `detail` del backend en un texto legible.
 * Si es una lista (422 de Pydantic) une los `msg` de cada error.
 */
export function formatErrorDetail(detail: unknown, fallback: string): string {
  if (typeof detail === 'string' && detail.trim() !== '') return detail
  if (Array.isArray(detail)) {
    const messages = detail
      .map((item) =>
        item && typeof item === 'object' && 'msg' in item ? String(item.msg) : '',
      )
      .filter((msg) => msg !== '')
    if (messages.length > 0) return messages.join(' · ')
  }
  return fallback
}

/** Códigos que indican que la sesión ya no permite operar. */
const AUTH_ERROR_STATUSES = new Set([401, 423])

type AuthErrorListener = (status: number) => void
const authErrorListeners = new Set<AuthErrorListener>()

/**
 * Se suscribe a las respuestas 401/423 de cualquier llamada.
 * `shared` no conoce los features: la sesión se registra desde afuera.
 *
 * @returns Función para cancelar la suscripción.
 */
export function onAuthError(listener: AuthErrorListener): () => void {
  authErrorListeners.add(listener)
  return () => authErrorListeners.delete(listener)
}

async function parseErrorResponse(res: Response): Promise<ApiError> {
  const fallback = `Error ${res.status}${res.statusText ? ` — ${res.statusText}` : ''}`
  try {
    const body: unknown = await res.json()
    const detail = body && typeof body === 'object' && 'detail' in body ? body.detail : undefined
    return new ApiError(res.status, formatErrorDetail(detail, fallback))
  } catch {
    return new ApiError(res.status, fallback)
  }
}

/** Opciones por llamada. */
export interface RequestOptions {
  /**
   * Si es `true`, un 401/423 no se notifica a `onAuthError`. Lo usan las llamadas de la propia
   * sesión (login, desbloqueo, `/auth/me`), que ya manejan esos códigos.
   */
  skipAuthNotify?: boolean
}

async function request<T>(method: string, path: string, body?: unknown, options: RequestOptions = {}): Promise<T> {
  // FormData viaja como multipart: el navegador arma el Content-Type con su boundary.
  const isForm = body instanceof FormData
  let res: Response
  try {
    res = await fetch(`${BASE_URL}${path}`, {
      method,
      headers: body !== undefined && !isForm ? { 'Content-Type': 'application/json' } : undefined,
      body: body === undefined ? undefined : isForm ? body : JSON.stringify(body),
      credentials: 'include',
    })
  } catch {
    throw new ApiError(0, 'No se pudo conectar con el servidor.')
  }

  if (!res.ok) {
    if (!options.skipAuthNotify && AUTH_ERROR_STATUSES.has(res.status)) authErrorListeners.forEach((listener) => listener(res.status))
    throw await parseErrorResponse(res)
  }
  if (res.status === 204) return undefined as T
  return (await res.json()) as T
}

export const httpClient = {
  get: <T>(path: string, options?: RequestOptions) => request<T>('GET', path, undefined, options),
  post: <T>(path: string, body?: unknown, options?: RequestOptions) => request<T>('POST', path, body, options),
  /** POST `multipart/form-data` (subida de archivos). */
  postForm: <T>(path: string, form: FormData) => request<T>('POST', path, form),
  put: <T>(path: string, body?: unknown) => request<T>('PUT', path, body),
  delete: <T>(path: string) => request<T>('DELETE', path),
}
