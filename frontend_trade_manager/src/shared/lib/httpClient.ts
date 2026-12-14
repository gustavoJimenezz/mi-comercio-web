/**
 * Cliente HTTP base para la API (`doc/architecture/API-CONTRACT.md` §1).
 *
 * - Todas las rutas cuelgan de `/api` (en desarrollo, el proxy de Vite reenvía a :8000).
 * - Envía siempre la cookie de sesión (`credentials: 'include'`).
 * - Ante una respuesta no-2xx lanza `ApiError` con el `detail` del backend ya formateado.
 */

const BASE_URL = '/api'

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

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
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

  if (!res.ok) throw await parseErrorResponse(res)
  if (res.status === 204) return undefined as T
  return (await res.json()) as T
}

export const httpClient = {
  get: <T>(path: string) => request<T>('GET', path),
  post: <T>(path: string, body?: unknown) => request<T>('POST', path, body),
  /** POST `multipart/form-data` (subida de archivos). */
  postForm: <T>(path: string, form: FormData) => request<T>('POST', path, form),
  put: <T>(path: string, body?: unknown) => request<T>('PUT', path, body),
  delete: <T>(path: string) => request<T>('DELETE', path),
}
