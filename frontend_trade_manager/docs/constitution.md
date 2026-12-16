# Constitución — frontend_trade_manager

1. **Stack cerrado:** React 18 + TypeScript `strict` + Vite + Zustand. Sin librerías de UI ni dependencias nuevas sin aprobación explícita.
2. **Spec-anchored:** ningún cambio de comportamiento sin spec en `docs/specs/NNN-*/`. Ante un cambio, primero se actualiza la spec y después el código. Un arreglo que solo devuelve el código a lo que la spec ya dice no requiere spec nueva.
3. **Contrato único:** la API es la de `doc/architecture/API-CONTRACT.md`. Cada tipo TS se define una sola vez (`features/<f>/types.ts` o `shared/types/`). Nunca se consume un endpoint que no esté en el contrato.
4. **Backend dentro de la spec:** si una feature necesita backend, la spec lo incluye: sus RF, el plan por capa y las tareas. Ese trabajo sigue el `CLAUDE.md` raíz y actualiza `API-CONTRACT.md` antes que el frontend que lo consume.
5. **Límites por feature:** un feature se consume solo por su `index.ts`. `shared/` no importa `features/`. El HTTP vive en `services/` y usa `shared/lib/httpClient`.
6. **Dinero exacto:** montos y cantidades viajan como `string`. Nunca `parseFloat`: se usan enteros escalados (`shared/lib/decimal.ts`). Los cálculos previos a enviar (carrito, vuelto) replican el HALF_UP del servidor. Lo que el servidor devuelve calculado (efectivo esperado, diferencia, ganancias) se muestra tal cual.
7. **Keyboard-first y no bloqueante:** F1-F12 y Enter/Esc en los modales. En la venta y en Reponer stock, el buscador o escáner mantiene el foco. Nunca se bloquea el render esperando a la API.
8. **Seguridad en el cliente:** ocultar una acción por rol es solo presentación; el permiso lo valida el servidor. El frontend no guarda PIN ni tokens: la sesión vive en cookies `httpOnly`.
9. **Aspecto y UI:** paleta y reglas visuales de `doc/plan-frontend-nuevo.md` §2-3, con variables CSS. UI en español. Los errores muestran el `detail` del backend. Fechas en hora local. `frontend-backup/` es solo referencia y no se edita.
10. **Verificación:** en el frontend no se agregan tests. El agente corre `npm run typecheck` y `npm run build` en verde y entrega la tabla RF → pasos de verificación. El recorrido manual lo hace el usuario.
