/// <reference types="vite/client" />

interface ImportMetaEnv {
  /** Nombre del comercio mostrado en el header. Se fija en tiempo de build. */
  readonly VITE_COMPANY_NAME?: string
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}
