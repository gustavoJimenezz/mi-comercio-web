# Constitución — repositorio (cambios transversales)

1. **Alcance:** esta constitución rige los cambios que tocan backend **y** frontend. Un cambio de un solo entorno usa el SDD de ese entorno (`backend/docs/` o `frontend/docs/`).
2. **Spec única:** un cambio transversal tiene una sola spec en `docs/specs/NNN-*/`, con RF etiquetados `[BE]` (backend), `[FE]` (frontend) o `[INFRA]` (servidor, despliegue y CI/CD: lo que no vive en el código de un entorno), plan por entorno y tareas. Primero la spec, después el código.
3. **Precedencia:** esta constitución define cómo se especifica y valida un cambio transversal. El código de cada entorno sigue su propia constitución y su `AGENTS.md`. Si se contradicen, se para y se consulta.
4. **Contrato primero:** el contrato único es `backend/docs/architecture/API-CONTRACT.md`. Las tareas de backend y la actualización del contrato van antes que las tareas de frontend que lo consumen. Un cambio de esquema lleva su migración y actualiza `backend/docs/architecture/SCHEMA-DB.md`.
5. **Dinero exacto en los dos lados:** montos y cantidades viajan como `string`. El servidor redondea con `ROUND_HALF_UP` y es la fuente de verdad; el frontend replica el redondeo solo en cálculos previos a enviar.
6. **Seguridad en el servidor:** todo permiso por rol se valida en el backend; ocultar una acción en la UI es solo presentación. La sesión vive en cookies `httpOnly`.
7. **Verificación conjunta:** `poetry run pytest` (desde `backend/`) y `npm run typecheck` + `npm run build` (desde `frontend/`) en verde. Se entrega la tabla RF → test (`[BE]`) o pasos de verificación manual (`[FE]` en la UI, `[INFRA]` sobre el servidor o en GitHub).
8. **Límites:** una tarea por vez. Sin dependencias nuevas, commits ni `git push` sin aprobación explícita.
