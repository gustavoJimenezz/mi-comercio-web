# Tareas 002 — Atajos F2 / F4 / F9 y aviso al pie del panel de venta

- [x] **T1. Atajos y botones** (RF-6, RF-7, RF-11, RF-12, RF-25, RF-26, RF-27, RF-29)
  `SalesPanel.tsx`: F2 consultar precio, F4 cobrar y F9 cerrar/abrir caja, con `preventDefault`. Se quitan F10 y F12. `SaleActions.tsx`: rótulos `[F2]`, `[F4]` y `[F9]`. Se actualizan los comentarios.
  Hecho cuando: con la caja abierta, F2, F4 y F9 abren su modal. Con la apertura descartada, F9 la vuelve a mostrar. F10 y F12 no hacen nada en el panel.
- [x] **T2. Aviso descriptivo** (RF-28)
  `ShortcutsHint.tsx` al pie de `.sales-panel`, a todo el ancho, con estilos en `SalesPanel.css`.
  Hecho cuando: el aviso describe F2, F4 y F9, y el texto de F9 cambia con el estado de la caja.
- [x] **T3. Documentación coherente**
  `../CLAUDE.md`, `../doc/plan-frontend-nuevo.md` y `docs/README.md` sin referencias a F10/F12 como atajos del panel. Importar lista queda sin atajo.
  Hecho cuando: un grep de `F10` y `F12` en `src/`, `docs/` y `plan-frontend-nuevo.md` solo devuelve menciones históricas o explicativas.

Cobertura: RF-6, RF-7, RF-11, RF-12, RF-25, RF-26, RF-27 y RF-29 están en T1, y RF-28 en T2. Los demás RF ya estaban entregados.
