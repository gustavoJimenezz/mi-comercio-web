/**
 * Configuración global de la app, resuelta desde variables de entorno de Vite.
 * Los valores se inyectan en tiempo de build (`npm run build`), no en runtime.
 */

const DEFAULT_COMPANY_NAME = 'POS'

export const appConfig = {
  companyName: import.meta.env.VITE_COMPANY_NAME?.trim() || DEFAULT_COMPANY_NAME,
} as const
