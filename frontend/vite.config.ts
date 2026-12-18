import react from '@vitejs/plugin-react'
import { defineConfig } from 'vitest/config'

export default defineConfig({
  plugins: [react()],
  // Rutas relativas en el build (`./assets/...`): la misma imagen sirve en la raíz o bajo una
  // ruta base como `/mi-comercio/` (spec 001, RF-29). La app no tiene router: siempre es `<ruta base>/`.
  base: './',
  server: {
    port: 5173,
    proxy: {
      // Desarrollo: reenvía /api/* al backend FastAPI en :8000
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
    },
  },
  build: {
    outDir: 'dist',
    sourcemap: false,
  },
  test: {
    environment: 'node',
    passWithNoTests: true,
  },
})
