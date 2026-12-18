import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import App from './app/App'
import { appConfig } from './app/config'
import './index.css'

// Pestaña del navegador con el nombre del comercio (el de index.html es genérico).
document.title = appConfig.companyName

const root = document.getElementById('root')
if (!root) throw new Error('No se encontró el elemento #root')

createRoot(root).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
