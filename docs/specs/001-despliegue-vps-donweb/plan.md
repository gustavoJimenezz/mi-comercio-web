# Plan 001 — Despliegue en VPS DonWeb con CI/CD de GitHub

Spec: [`spec.md`](spec.md). Este documento describe el CÓMO. Ningún RF queda sin cubrir (ver «Cobertura de RF» al final).

## Resumen

El cambio es casi todo infraestructura. No hay endpoints nuevos, cambios de esquema ni cambios de comportamiento en el código de la app. Se agregan:

- `.github/workflows/ci.yml`: CI en cada push y PR, y despliegue al VPS cuando el push es a `main`.
- `deploy/`: archivos de configuración del servidor, scripts de aprovisionamiento y de despliegue, y el runbook en español.
- Un test de backend para RF-5, el único RF `[BE]`.
- Configuración manual en GitHub (protección de `main`, entorno `production`, secretos) y en DonWeb (VPS y DNS).

## Arquitectura de producción

```
Internet ──443/80──▶ Caddy (TLS automático, HTTP→HTTPS)
                          │ reverse proxy a 127.0.0.1:8000
                          ▼
                     pos.service (systemd) ── uvicorn, 1 worker, TZ=America/Argentina/Buenos_Aires
                          │ FastAPI sirve /api y frontend/dist desde el mismo origen
                          ▼
                     mariadb.service (paquete del sistema, solo 127.0.0.1)
```

Distribución de archivos en el VPS:

```
/srv/pos/
  releases/<sha>/            # una carpeta por versión desplegada (se conservan 3)
    backend/                 # código del backend (.env → ../../shared/backend.env)
    frontend/dist/           # bundle generado en la CI
    requirements.txt         # exportado del poetry.lock en la CI
    REVISION                 # commit desplegado
  venvs/<hash-del-lock>/     # entorno de Python, se reutiliza mientras el lock no cambie
  current -> releases/<sha>  # enlace a la versión activa
  shared/
    backend.env              # secretos de producción (solo en el VPS, permisos 600)
    avatars/                 # AVATARS_DIR, sobrevive entre versiones
```

`app.py` busca el bundle en `../frontend/dist` relativo a `backend/`. Por eso cada versión replica esa estructura y no hace falta tocar código.

## Infraestructura `[INFRA]`

### Servidor base (RF-6, RF-7, RF-9, RF-20, RNF Recursos y Sistema operativo)
- **SO:** Debian 13 en instalación mínima. Trae Python 3.13 (compatible con `python = ">=3.12,<3.15"`), MariaDB 11.8 y Caddy en los repositorios oficiales, sin repos de terceros.
- **Swap:** archivo de 1 GB con `vm.swappiness=10`, para absorber picos de memoria (caso límite «Sin memoria») sin que el sistema mate a MariaDB.
- **Hora (RF-9):** zona del sistema `America/Argentina/Buenos_Aires` y `TZ=America/Argentina/Buenos_Aires` en `pos.service`. El backend usa `datetime.now()` sin zona, así que toma la hora del proceso. MariaDB usa la zona del sistema (`time_zone=SYSTEM`). Ninguna tabla usa `NOW()` como `server_default`, así que con la zona del sistema alcanza.
- **Firewall (RF-6):** `nftables` solo con los puertos 22, 80 y 443 entrantes. MariaDB con `bind-address=127.0.0.1` y uvicorn con `POS_HOST=127.0.0.1`: aunque el firewall falle, ninguno escucha hacia afuera.
- **SSH (RF-7):** solo con clave (`PasswordAuthentication no`, `PermitRootLogin no`). Hay dos usuarios: `operador` (administración, con sudo) y `deploy` (solo para GitHub, ver CD).
- **Usuario de la app:** `pos`, sin login. Es el dueño de `/srv/pos/shared` y el que corre `pos.service`. Los logs de la app quedan en `~pos/.local/share/kiosco-pos/` (ya rotan 7 días).

### MariaDB (RF-6, RF-20, RNF Recursos)
- Paquete `mariadb-server` del sistema, habilitado en systemd: arranca solo al bootear (RF-20).
- `deploy/mariadb/50-pos.cnf`: `bind-address=127.0.0.1`, `innodb_buffer_pool_size=128M`, `performance_schema=OFF`, `max_connections=40` (1 worker × 15 del pool + Alembic + margen).
- Base `comercio-db` y usuario de la app con permisos solo sobre esa base, como en desarrollo. Root sigue para administración local, por socket.

### Caddy (RF-1, RF-2, RF-3)
- `deploy/caddy/Caddyfile`: `{$POS_DOMAIN}` hace `reverse_proxy 127.0.0.1:8000`. Caddy obtiene y renueva el certificado de Let's Encrypt solo (RF-1, RF-3) y redirige HTTP a HTTPS por defecto (RF-2).
- Cabeceras: `Strict-Transport-Security`. Los logs van a journald.
- `request_body max_size` de 20 MB, alineado con la importación de listas de precios y los avatares.

### Servicio de la app (RF-20, RF-21, caso límite «Merge en horario de atención»)
- `deploy/systemd/pos.service`:
  - `User=pos`, `WorkingDirectory=/srv/pos/current/backend`, `ExecStart=/srv/pos/current/.venv/bin/python3 main.py`. `.venv` es un enlace al venv del lock correspondiente.
  - `Requires=mariadb.service` y `After=mariadb.service network-online.target`. MariaDB avisa a systemd cuando está lista (`Type=notify`), así que la app no arranca antes que la base (caso límite «Reinicio del VPS»).
  - `WantedBy=multi-user.target`: arranca solo al bootear (RF-20).
  - `Environment=TZ=America/Argentina/Buenos_Aires POS_HOST=127.0.0.1 POS_PORT=8000 POS_WORKERS=1`.
  - `Restart=no`: la spec deja fuera de alcance la recuperación automática con el VPS encendido. Una caída se levanta a mano (RF-21, runbook).
  - `KillSignal=SIGTERM` y `TimeoutStopSec=30`: uvicorn termina los pedidos en curso antes de parar. Una venta que ya entró se confirma entera (la venta es atómica) y una que llega durante el corte falla sin persistir nada, así que el cajero puede reintentar.

### Disco (RF-22)
- journald limitado con `deploy/journald/pos.conf` (`SystemMaxUse=200M`).
- `deploy.sh` conserva las 3 últimas versiones y los venvs que esas versiones usan. Borra el resto.
- La app ya rota sus logs a 7 días. Después de aprovisionar se corre `apt-get clean`.

### Aprovisionamiento (RNF Documentación)
- `deploy/provision.sh`: se corre una vez como root en un VPS recién creado. Instala paquetes, crea usuarios y carpetas, copia la configuración de `deploy/`, ajusta la zona horaria, crea el swap y aplica el firewall. Se puede volver a correr sin romper nada.
- No crea secretos. `backend.env` lo completa el operador a mano siguiendo el runbook (RF-8).

## CI/CD `[INFRA]`

### Un solo workflow: `.github/workflows/ci.yml`
Se dispara con `push` a cualquier rama y con `pull_request`.

**Job `backend` (RF-10):**
- `services: mariadb:11.8`, la misma versión que producción, con base y usuario de prueba.
- `actions/setup-python` con Python 3.13 (igual que Debian 13) y Poetry 1.8.5 fijado.
- `poetry install` y `poetry run alembic upgrade head` contra la MariaDB del servicio. Esto prueba las migraciones en una base real antes de que lleguen a producción (caso límite «CI en verde pero fallo en el VPS»).
- `poetry run pytest` con `POS_TEST_DB_URL` y `DATABASE_URL` apuntando al servicio. Hoy no hay tests con la marca `integration`. La CI queda preparada para que los futuros corran sin cambios.

**Job `frontend` (RF-10, RF-18):**
- Node 20, `npm ci`, `npm run typecheck`, `npm test` y `npm run build`.
- `VITE_COMPANY_NAME` sale de una variable del repositorio en GitHub, porque se resuelve al compilar.
- Sube `frontend/dist` como artefacto. Es el mismo bundle que se despliega: no se compila en el VPS (RF-18).

**Job `deploy` (RF-13 a RF-19):**
- `needs: [backend, frontend]` e `if: github.event_name == 'push' && github.ref == 'refs/heads/main'`. Un merge a `main` es un push, así que se despliega solo cuando los dos jobs están en verde (RF-13).
- `environment: production`, con la URL del dominio. GitHub muestra en «Deployments» qué commit está desplegado y su estado (RF-16).
- `concurrency: { group: deploy-production, cancel-in-progress: false }`. Un segundo merge espera a que termine el primero y no lo cancela (RF-17). En el VPS, `deploy.sh` también toma un `flock`.
- Pasos:
  1. Descarga el artefacto `dist`.
  2. Genera `requirements.txt` con `poetry export --only main`.
  3. Arma un tarball con `backend/` (sin tests), `frontend/dist/`, `requirements.txt` y `REVISION`.
  4. Lo sube por `scp` al usuario `deploy` y ejecuta `deploy.sh <sha>` por SSH.
  5. Termina con `curl` al dominio (RF-16).
- Si cualquier paso falla, el job queda en rojo y el despliegue figura como fallido en GitHub (RF-15).

### Protección de `main` (RF-11, RF-12)
Un ruleset de GitHub sobre `main`, configurado a mano o con `gh api` y documentado en el runbook:
- Exige PR y que los checks `backend` y `frontend` estén en verde.
- 0 aprobaciones requeridas (hay un único desarrollador).
- Bloquea los push directos y los force push, sin excepción para administradores. Si no, el dueño podría pushear directo a `main` (caso límite «Push directo a `main`»).

### Secretos (RF-19)
- Secretos del entorno `production`: `VPS_HOST`, `VPS_SSH_KEY` (clave privada del usuario `deploy`, generada solo para esto) y `VPS_KNOWN_HOSTS` (huella del servidor, para no aceptar un host falso).
- Variables (no secretas): `POS_DOMAIN` y `VITE_COMPANY_NAME`.
- El entorno `production` solo acepta despliegues desde `main`. Los PR de forks no reciben secretos.
- Los secretos de la app (`SECRET_KEY`, `GOOGLE_*`, `DATABASE_URL`) **no pasan por GitHub**: viven solo en `/srv/pos/shared/backend.env`.
- El usuario `deploy` solo puede escribir en `/srv/pos/releases` y `/srv/pos/venvs`, y ejecutar con sudo `deploy.sh`. No tiene shell de administración ni otros permisos de sudo.

### `deploy/deploy.sh <sha>` (RF-14, RF-15, RF-16, RF-17, RF-22)
Corre en el VPS:
1. `flock` sobre `/srv/pos/deploy.lock` (RF-17).
2. Descomprime en `releases/<sha>/` y enlaza `backend/.env` a `shared/backend.env`.
3. Venv: si no existe `venvs/<sha256 de requirements.txt>`, lo crea con `python3 -m venv` y `pip install -r requirements.txt`. Las ruedas precompiladas de bcrypt y cryptography evitan compilar en el VPS.
4. `systemctl stop pos`. Acá empieza el corte, aceptado por la spec.
5. `alembic upgrade head` con el código nuevo (RF-14). Si falla, se vuelve a levantar la versión anterior y el script sale con error. La versión anterior solo arranca si la migración no llegó a aplicarse: el backend verifica el esquema al iniciar. Si quedó a mitad de camino, el runbook explica la recuperación manual (caso límite «Migración fallida»).
6. Cambia `current` para que apunte a `releases/<sha>` y hace `systemctl start pos`.
7. Hasta 30 segundos esperando que `GET http://127.0.0.1:8000/api/auth/device` responda 200 (no requiere sesión). Si no responde, sale con error y el job queda en rojo (RF-15).
8. Borra las versiones y los venvs viejos (RF-22).

El job verifica además `https://<dominio>/` y `https://<dominio>/api/auth/device` desde GitHub. Así se prueban Caddy, TLS y la app de punta a punta (RF-16, RF-1).

### Vuelta atrás manual (RF-15)
Va en el runbook: `deploy.sh rollback <sha-anterior>`.
- Si la versión mala no traía migraciones, alcanza con apuntar `current` a la versión anterior y reiniciar.
- Si traía migraciones, primero hay que correr `alembic downgrade <revisión anterior>` con el código de la versión mala, que es la que tiene esos scripts.
- La spec no incluye respaldos: un downgrade que borra columnas o tablas pierde esos datos. El runbook lo advierte.

## Backend `[BE]`

Por capa:
- **Dominio y aplicación:** sin cambios.
- **Infraestructura:** sin cambios de código. `load_auth_config` ya obliga a que `PUBLIC_BASE_URL` sea https fuera de localhost, `COOKIE_SECURE` vale `true` por defecto y `google_redirect_uri` se arma desde la URL pública. RF-5 se cumple con la configuración de producción y hoy no tiene test.
- **Migración:** ninguna.
- **`API-CONTRACT.md` y `SCHEMA-DB.md`:** sin cambios. El chequeo de salud usa `GET /api/auth/device`, que ya está en el contrato.
- **Test nuevo (RF-5):** `tests/unit/infrastructure/test_auth_config.py`. Comprueba que:
  - con `COOKIE_SECURE` sin definir, `cookie_secure` es `True`;
  - con una `PUBLIC_BASE_URL` `http://` que no sea localhost, `load_auth_config` falla;
  - `google_redirect_uri` es `https://<dominio>/api/auth/google/callback`;
  - las cookies de equipo y de sesión salen con `Secure` y `HttpOnly`.

## Frontend `[FE]`

- **Features (components, hooks, services, types, lib):** sin cambios. `shared/lib/httpClient.ts` ya usa la ruta relativa `/api`, así que en producción consume la API desde el mismo origen (RF-4).
- **Endpoints que consume:** los mismos de siempre, sin tipos nuevos.
- **Estado y atajos de teclado:** sin cambios.
- **Build:** `VITE_COMPANY_NAME` pasa a ser una variable de GitHub para el build de la CI.
- **Verificación (RF-4):** recorrido manual en el dominio. Autorizar un equipo con Google, entrar con PIN, vender, cerrar caja y recargar la página.

## Documentación

- `deploy/README.md` (runbook en español):
  1. Contratar el VPS y apuntar el DNS.
  2. Correr `provision.sh`.
  3. Completar `backend.env` con secretos nuevos (RF-8).
  4. Registrar el callback en Google Cloud.
  5. Configurar GitHub (secretos, entorno, ruleset).
  6. Primer despliegue.
  7. Cambiar el PIN de `Administrador` (RF-8).
  8. Vuelta atrás (RF-15).
  9. Rearranque ante caídas (RF-21).
  10. Chequeos de disco y memoria.
- `docs/README.md`: agregar `deploy/` al mapa de la documentación y actualizar el estado de la spec.
- `README.md` de la raíz: una línea que remita a `deploy/README.md` para producción.

## Decisiones técnicas

| Decisión | Alternativa descartada | Por qué |
|---|---|---|
| Debian 13 mínimo | Ubuntu 24.04 | Debian consume menos RAM en reposo (sin snapd) y la spec pide una distro liviana. Debian 12 queda descartado: trae Python 3.11 y el backend exige 3.12 o más. |
| MariaDB como paquete del sistema | MariaDB en Docker, como en desarrollo | Ahorra el daemon de Docker (~80–100 MB) en un VPS de 1 GB, y systemd la arranca al bootear. Para no perder paridad, la CI prueba contra la misma versión que producción (11.8). |
| Caddy | nginx + certbot | Una sola pieza que obtiene y renueva el certificado y redirige a HTTPS sin configuración extra (RF-1 a RF-3). Viene en los repositorios de Debian. |
| Un solo workflow con job `deploy` condicionado a `main` | Workflow de despliegue aparte disparado por `workflow_run` | El job reutiliza el artefacto del build en el mismo run (RF-18) y el `needs` garantiza la CI en verde. `workflow_run` complica pasar artefactos y leer el estado. |
| Despliegue con tarball por SSH y versiones en carpetas | `git pull` y build en el VPS | No compila en el VPS (RF-18, RAM). Las carpetas por versión hacen trivial la vuelta atrás (RF-15). El VPS no necesita credenciales del repo. |
| `requirements.txt` exportado en la CI y venv con pip en el VPS | Poetry instalado en el VPS | Menos memoria y menos piezas en producción. El lock sigue siendo la fuente de verdad. No agrega dependencias al proyecto: `poetry export` viene con Poetry 1.8. |
| Parar, migrar y arrancar | Migrar con la versión vieja todavía en marcha | El backend verifica el esquema solo al arrancar: migrar en caliente dejaría la versión vieja corriendo contra un esquema nuevo. La spec acepta un corte breve. |
| Chequeo de salud con `GET /api/auth/device` | Endpoint `/api/health` nuevo | Ya existe en el contrato y responde 200 sin sesión. Un endpoint nuevo cambiaría `API-CONTRACT.md` sin necesidad. |
| `Restart=no` en `pos.service` | `Restart=on-failure` | La spec deja fuera de alcance la recuperación automática con el VPS encendido (RF-21). Cambiarlo es una línea, pero primero hay que cambiar la spec. |
| Secretos de la app solo en el VPS | Guardarlos en GitHub y escribir `.env` en cada despliegue | Menos superficie de filtración (caso límite «Secreto filtrado»). El acceso de GitHub queda limitado a desplegar (RF-19). |

## Riesgos y conflictos

- **Desarrollo con MariaDB 10.11 y producción con 11.8.** La CI prueba contra 11.8, así que una incompatibilidad se detecta antes de desplegar. Alinear `docker-compose.yml` a 11.8 queda fuera de esta spec y conviene proponerlo como cambio aparte.
- **Venta duplicada.** Puede pasar si la venta se confirma pero la respuesta se pierde durante el corte. El cierre ordenado de uvicorn lo hace muy improbable, pero la API no tiene clave de idempotencia. El riesgo residual queda aceptado por la spec («Merge en horario de atención»).
- **No hay conflictos con las constituciones.** Raíz §7: la verificación conjunta corre en la CI. Backend §8: RF-5 tiene su test. Frontend §10: no se agregan tests de frontend y `npm test` corre la suite existente.
- **Dependencias:** no se agregan al proyecto. En el servidor se instalan paquetes del sistema (MariaDB, Caddy, nftables, python3-venv) y en la CI se usan acciones oficiales de GitHub (`checkout`, `setup-python`, `setup-node`, `upload-artifact`, `download-artifact`). [NECESITA ACLARACIÓN] Confirmá que esto no cuenta como «dependencia nueva» para la regla de aprobación.
- [NECESITA ACLARACIÓN] Confirmá que DonWeb ofrece Debian 13. Si no, se usa Ubuntu 24.04 mínimo (Python 3.12 y MariaDB 10.11): el plan no cambia, salvo la versión de MariaDB en la CI.

## Cobertura de RF

| RF | Entorno | Dónde se cubre | Verificación |
|---|---|---|---|
| RF-1 | INFRA | Caddy (TLS automático) | `curl -I https://<dominio>` con certificado válido |
| RF-2 | INFRA | Caddy (redirección por defecto) | `curl -I http://<dominio>` → 308 a https |
| RF-3 | INFRA | Caddy (renovación automática) | Revisar en los logs de Caddy la gestión del certificado |
| RF-4 | FE | FastAPI sirve `dist/` y `httpClient` usa `/api` | Recorrido manual en el dominio |
| RF-5 | BE | `load_auth_config` + `backend.env` de producción | `test_auth_config.py` + cookies `Secure` en el navegador |
| RF-6 | INFRA | nftables, `bind-address`, `POS_HOST` | Escaneo de puertos desde afuera: solo 22, 80 y 443 |
| RF-7 | INFRA | `sshd_config` solo con clave, sin root | Entrar con contraseña o como root es rechazado |
| RF-8 | INFRA | Runbook: secretos nuevos y cambio de PIN | Login con `1234` rechazado y `SECRET_KEY` distinta de la de desarrollo |
| RF-9 | INFRA | Zona del sistema + `TZ` en `pos.service` | Una venta de prueba muestra la hora de Argentina |
| RF-10 | INFRA | Jobs `backend` y `frontend` | Push a una rama → checks visibles en GitHub |
| RF-11 | INFRA | Ruleset con checks obligatorios | PR con un test roto: rojo y sin botón de merge |
| RF-12 | INFRA | Ruleset: PR obligatorio, sin push directo | `git push origin main` rechazado |
| RF-13 | INFRA | Job `deploy` con `needs` + `if` en `main` | Merge → despliegue sin intervención |
| RF-14 | INFRA | `deploy.sh`, paso 5 | Merge con una migración → la base queda en el head nuevo |
| RF-15 | INFRA | Job en rojo + `deploy.sh rollback` + runbook | Despliegue roto a propósito → rojo → vuelta atrás manual |
| RF-16 | INFRA | Chequeo de salud + entorno `production` | GitHub «Deployments» muestra el commit y el dominio responde |
| RF-17 | INFRA | `concurrency` + `flock` | Dos merges seguidos → el segundo espera |
| RF-18 | INFRA | Artefacto `dist` del job `frontend` | El VPS no tiene Node instalado |
| RF-19 | INFRA | Secretos del entorno + usuario `deploy` restringido | Revisar secretos y sudoers; el repo no tiene secretos |
| RF-20 | INFRA | `WantedBy`, `Requires` y `After` en systemd | `reboot` → la app responde sola |
| RF-21 | INFRA | `Restart=no` + runbook de rearranque | Matar el proceso → se levanta siguiendo el runbook |
| RF-22 | INFRA | journald, limpieza de versiones, rotación de logs | Después de 4 despliegues quedan 3 versiones |
