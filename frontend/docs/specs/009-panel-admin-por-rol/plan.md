# Plan 009 — Panel de administración filtrado por rol

> Retroactivo: describe cómo quedó implementado. Spec: `spec.md`.

## Contrato consumido
`backend/docs/architecture/API-CONTRACT.md` §2 y §7.

| Método | Ruta | Uso | RF |
|---|---|---|---|
| POST | `/api/auth/login` | Ingresar como administrador: la sesión pasa al admin elegido | RF-8 |
| GET | `/api/auth/users` | Usuarios del selector, filtrados por rol `admin` en el cliente | RF-8 |
| POST | `/api/variants/{id}/stock-movements` | `RESTOCK` para cualquier usuario con sesión. `ADJUSTMENT` solo para admin (403) | RF-10, RF-11 |

## Backend

| Capa | Archivo | Responsabilidad | RF |
|---|---|---|---|
| Web | `routers/admin.py` | Reposición con `require_auth`. El ajuste sigue exigiendo admin | RF-10, RF-11 |
| Dominio / persistencia | Entidades `User`, `Device` y `UserSession` y sus repositorios | El id de una entidad nueva es `None` en lugar de 0 | RF-14 |

## Frontend

| Archivo | Responsabilidad | RF |
|---|---|---|
| `features/admin/components/AdminPanel.tsx` | `NAV_ITEMS` y `DATA_MANAGER_ITEMS` con `adminOnly`. Filtro `visible()` según `isAdmin`. Para el admin, el grupo plegable. Para el operador, el menú plano. Vuelve a `inventory` si la sección deja de estar permitida. Pie con «Ingresar como administrador» | RF-2–RF-5, RF-7 |
| `features/catalog/components/InventoryView.tsx` | Prop `readOnly`: oculta el alta, la edición y la baja | RF-6 |
| `features/auth/components/AdminAccessModal.tsx` | `LoginForm` limitado a admins. Valida con `POST /api/auth/login` y actualiza la sesión | RF-8 |
| `app/App.tsx` | Pasa `isAdmin = user.user_role === 'admin'` y `onRequestAdmin`. `adminAccessOpen` desactiva los atajos de venta | RF-1, RF-8, RF-9 |
| `app/layout/AppHeader.tsx` | «Administración» / «Volver a ventas» en el menú del engranaje, para todos los roles | RF-1 |

## Decisiones

| Decisión | Alternativa descartada | Motivo |
|---|---|---|
| Abrir el panel con la sesión actual y filtrar por rol | Pedir el PIN de admin para entrar | El operador necesita secciones de consulta y reposición en su trabajo diario |
| Menú plano para el operador | Mostrarle el grupo «Gestor de datos» con un solo ítem | Un grupo con un único ítem suma un clic sin aportar nada |
| «Ingresar como administrador» cambia la sesión | Autorización puntual por acción | Las secciones restringidas son de trabajo prolongado. Para acciones puntuales ya existe el supervisor |
| El servidor valida cada permiso | Confiar en el menú | Constitución §8 |
| Reposición abierta y ajuste solo para admin | Todo el stock solo para admin | Reponer es operativo y queda auditado. El ajuste corrige el inventario y es sensible |

## Verificación (recorrido manual)

| RF | Pasos |
|---|---|
| RF-1–RF-3 | Entrar como operador y como admin, y comparar los menús |
| RF-6 | Como operador, el Inventario no tiene «Nuevo producto» ni «Editar» |
| RF-7, RF-8 | «Ingresar como administrador» con un admin y su PIN: el menú se amplía |
| RF-10, RF-11 | Como operador, reponer stock funciona. Un `ADJUSTMENT` por la API da 403 |
| RF-14 | Crear un usuario desde Usuarios: no da error 500 |
