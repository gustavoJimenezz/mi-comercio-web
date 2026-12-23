# Plan 001 — Despliegue en VPS DonWeb con CI/CD de GitHub

Spec: [`spec.md`](spec.md). Este documento describe el CÓMO. Ningún RF queda sin cubrir (ver «Cobertura de RF» al final).

## Resumen

Todo corre en contenedores orquestados con **Docker Compose** (v2, plugin `docker compose`): nginx, certbot, MariaDB y la app. No hay endpoints nuevos ni cambios de esquema. Los únicos cambios de comportamiento en el código de la app son el nombre del comercio configurable (RF-25) y la ruta base (RF-28, RF-29). Se agregan estos archivos:

| Archivo | Para qué |
|---|---|
| `Dockerfile` y `.dockerignore` (raíz) | Imagen de la app con el frontend ya compilado |
| `deploy/compose.yml` | Los 5 servicios de producción |
| `deploy/nginx/templates/` | Configuración de nginx |
| `deploy/mariadb/50-pos.cnf` | Ajustes de memoria de MariaDB |
| `deploy/docker/daemon.json` | Rotación de logs de Docker |
| `deploy/init-cert.sh` | Emisión del primer certificado |
| `deploy/systemd/app-certbot-renew.{service,timer}` | Renovación periódica del certificado |
| `deploy/provision.sh` | Preparación inicial del VPS |
| `deploy/deploy.sh` | Despliegue (imagen y configuración) y vuelta atrás |
| `deploy/README.md` | Runbook |
| `.github/workflows/ci.yml` | CI y despliegue |
| `backend/tests/unit/infrastructure/test_auth_config.py` | Test de RF-5 |
| `backend/infrastructure/web/company.py` | Nombre del comercio y su versión normalizada (RF-25) |
| `backend/tests/unit/infrastructure/test_company.py` | Test de RF-25 |
| `backend/tests/unit/infrastructure/test_base_path.py` | Test de RF-28 |

Además hay configuración manual en GitHub (protección de `main`, entorno `production`, secretos) y en DonWeb (el VPS, cuyo nombre de host hace de dominio: sin DNS propio). El `docker-compose.yml` de la raíz sigue siendo solo para desarrollo.

## Arquitectura de producción

```
Internet ──80/443──▶ nginx (único servicio que publica puertos)
                        │ https://<dominio>/mi-comercio/…  →  app:8000/…  (le quita la ruta base)
                        │ https://<dominio>/               →  301 a /mi-comercio/
                        ▼
                      app (imagen mi-comercio:<sha>, 1 worker)  ◀── migrate (un solo uso: alembic upgrade head)
                        │
                        ▼
                      mariadb:10.11 (sin puertos publicados)

certbot: no corre siempre. Lo dispara un temporizador del host, que después recarga nginx.
```

Distribución en el VPS:

```
/srv/mi-comercio/
  compose.yml            # copia de deploy/compose.yml
  nginx/templates/       # copia de deploy/nginx/templates/
  mariadb/50-pos.cnf     # copia de deploy/mariadb/50-pos.cnf
  .env                   # variables de compose: credenciales de MariaDB, APP_DOMAIN, APP_BASE_PATH, CERTBOT_EMAIL (600)
  .env.image             # APP_IMAGE_TAG=<sha> de la versión activa (lo escribe deploy.sh)
  .env.instance          # APP_INSTANCE=<nombre normalizado>: prefijo de contenedores y volúmenes (lo escriben deploy.sh init y rename)
  backend.env            # secretos de la app (600)
  bin/deploy.sh          # copia de deploy/deploy.sh (dueño root; no se sincroniza desde GitHub)
  config/<sha>/          # configuración que trajo cada versión (compose.yml, nginx/, mariadb/); se conservan 3
```

`compose.yml`, `nginx/templates/` y `mariadb/50-pos.cnf` llegan con cada despliegue desde `deploy/` del repo (RF-24). Lo demás (`deploy.sh`, `daemon.json`, temporizadores, firewall, SSH) solo cambia volviendo a correr `provision.sh`, que queda fuera de alcance de la sincronización.

Volúmenes con nombre (RF-23): `db_data` (datos de MariaDB), `avatars` (`AVATARS_DIR`), `letsencrypt` (certificados y cuenta ACME) y `certbot_webroot` (desafíos HTTP-01).

Todos los comandos usan `docker compose --project-directory /srv/mi-comercio --env-file .env --env-file .env.instance --env-file .env.image`. Un alias en el runbook lo abrevia como `dc`. Los volúmenes y contenedores se llaman `<APP_INSTANCE>_<volumen>` y `<APP_INSTANCE>-<servicio>-1` (RF-26).

## Imagen de la app: `Dockerfile` (RF-9, RF-18)

Se construye en tres etapas:

1. **`frontend`** (`node:20-alpine`): `npm ci` y `npm run build` con `ARG COMPANY_NAME` expuesto como `VITE_COMPANY_NAME`.
2. **`deps`** (`python:3.12-slim`):
   - instala Poetry 1.8.5;
   - `poetry export --only main -o requirements.txt`;
   - crea un venv en `/opt/venv` y corre `pip install -r requirements.txt`.
3. **Final** (`python:3.12-slim`):
   - `apt-get install tzdata` y `ENV TZ=America/Argentina/Buenos_Aires` (RF-9; el backend usa `datetime.now()` sin zona);
   - usuario `pos` sin privilegios, con HOME escribible: `logging_config.py` escribe en `~/.local/share/<nombre-del-comercio>` además de stderr;
   - `ARG COMPANY_NAME` y `ENV POS_COMPANY_NAME=${COMPANY_NAME}`: el backend usa el mismo nombre que el frontend, sin reemplazos (RF-25, RF-26);
   - copia `/opt/venv`, `backend/` en `/app/backend` y el `dist` de la etapa 1 en `/app/frontend/dist`. `app.py` busca el bundle en `<raíz>/frontend/dist` relativo a su propia ruta, así que no hace falta tocar código;
   - `WORKDIR /app/backend`, `ENV PATH=/opt/venv/bin:$PATH` y `CMD ["python3", "main.py"]`.

`.dockerignore`: `**/node_modules`, `**/.venv`, `**/__pycache__`, `.env*` (salvo `.env.example`), `backend/media`, `backend/tests`, `.git` y `frontend/dist`.

La imagen se construye en la CI, nunca en el VPS (RF-18), y lleva el commit como tag: `mi-comercio:<sha>`.

## `deploy/compose.yml`

| Servicio | Imagen | Claves |
|---|---|---|
| `mariadb` | `mariadb:10.11` (la misma que desarrollo) | Variables `MARIADB_*` desde `.env`, volumen `db_data`, monta `50-pos.cnf` en `/etc/mysql/conf.d`, healthcheck `healthcheck.sh --connect --innodb_initialized`. **Sin `ports`** (RF-6). |
| `migrate` | `mi-comercio:${APP_IMAGE_TAG}` | `command: alembic upgrade head`, `env_file: backend.env`, `depends_on: mariadb (service_healthy)`, `restart: "no"`. |
| `app` | `mi-comercio:${APP_IMAGE_TAG}` | `env_file: backend.env`, `PUBLIC_BASE_URL=https://${APP_DOMAIN}${APP_BASE_PATH}` (RF-27, RF-28), `POS_HOST=0.0.0.0`, `POS_WORKERS=1`, `AVATARS_DIR=/data/avatars` (volumen `avatars`), `stop_grace_period: 30s`, `depends_on: migrate (service_completed_successfully)`. **Sin `ports`** (RF-6). |
| `nginx` | `nginx:stable-alpine` | `ports: 80:80, 443:443`, plantillas en `/etc/nginx/templates`, volúmenes `letsencrypt` (solo lectura) y `certbot_webroot`, variables `APP_DOMAIN` y `APP_BASE_PATH`. |
| `certbot` | `certbot/certbot` | `profiles: [tools]`, por lo que no arranca con `up`. Volúmenes `letsencrypt` y `certbot_webroot`. |

- Todos los servicios llevan `TZ=America/Argentina/Buenos_Aires` (RF-9).
- `mariadb`, `app` y `nginx` llevan `restart: unless-stopped`. Esto cubre el arranque al bootear (RF-20) y la recuperación ante caídas (RF-21). Docker está habilitado en systemd.
- Al reiniciar el VPS, Docker levanta los contenedores sin respetar `depends_on`. Si la app arranca antes de que MariaDB esté lista, falla al conectarse, sale, y `unless-stopped` la reintenta hasta que conecta (caso límite «Reinicio del VPS»).
- En `backend.env`, `DATABASE_URL` apunta a `mariadb:3306` (el nombre del servicio en la red interna).
- `SIGTERM` y `stop_grace_period: 30s` hacen que uvicorn termine los pedidos en curso antes de parar. Una venta ya recibida se confirma entera (la venta es atómica). Una que llega durante el corte falla sin persistir nada, así que el cajero puede reintentar.
- `name: ${APP_INSTANCE:?...}`: el nombre del proyecto de compose, y con él el de contenedores, volúmenes y red, sale de `.env.instance` (RF-26).

## Nombre del comercio (RF-25, RF-26)

**Fuente única: la variable `COMPANY_NAME` del entorno `production` en GitHub.** El valor recorre GitHub → imagen → servidor:
1. El job `deploy` corta si `COMPANY_NAME` está vacía y construye con `--build-arg COMPANY_NAME=...`.
2. En el `Dockerfile`, el mismo `ARG COMPANY_NAME` se expone como `VITE_COMPANY_NAME` (bundle del frontend) y como `POS_COMPANY_NAME` (backend: título de `/api/docs` y carpeta de logs, `company.py`).
3. En el servidor, `deploy.sh` obtiene de la **imagen misma** el nombre normalizado, con la función del backend: `docker run --rm --entrypoint python3 mi-comercio:<sha> -c "from infrastructure.web.company import company_slug, get_company_name; print(company_slug(get_company_name()))"`. La carpeta de logs y el prefijo de los volúmenes salen idénticos por construcción.
4. `compose.yml` usa `name: ${APP_INSTANCE}`. `APP_INSTANCE` vive en `.env.instance` y solo lo escriben `deploy.sh init` y `deploy.sh rename`.

Sin reemplazos: `backend.env` no puede definir `POS_COMPANY_NAME` (`deploy.sh config` corta si la encuentra), y compose no se la pasa a la app.

**Arranque:** antes del primer despliegue no hay imagen, pero `mariadb`, `nginx` y el certificado ya necesitan volúmenes (paso 5 del runbook). `deploy.sh init "<mismo texto que COMPANY_NAME>"` normaliza con bash (`iconv -t ASCII//TRANSLIT`, minúsculas y `sed`, con el mismo resultado que `company_slug`), escribe `.env.instance` y crea `.env.image` vacío. Si el texto no coincide con `COMPANY_NAME`, el primer despliegue lo detecta como un cambio de nombre.

**Cambio de nombre** (los volúmenes no se pueden renombrar; caso límite «Cambio de nombre del cliente»):
1. Se edita `COMPANY_NAME` en GitHub y se despliega.
2. `deploy.sh deploy`, después de `docker load` y antes de parar la app, compara el nombre de la imagen con `.env.instance`. Si difieren, sale con código 1: «El nombre cambió de X a Y: correr `sudo /srv/mi-comercio/bin/deploy.sh rename <sha>`». El sitio sigue igual.
3. `deploy.sh rename <sha>`, que corre el operador:
   - `docker compose -p <viejo> down`, sin `-v`;
   - por cada volumen (`db_data`, `avatars`, `letsencrypt` y `certbot_webroot`), crea `<nuevo>_<volumen>` y copia con `docker run --rm --entrypoint cp -v <viejo>_<vol>:/from:ro -v <nuevo>_<vol>:/to mariadb:10.11 -a /from/. /to/`. Después compara la cantidad de archivos y el tamaño;
   - escribe `.env.instance` y aplica los pasos de `deploy <sha>` con la imagen ya cargada;
   - si algo falla, borra los volúmenes nuevos, restaura `.env.instance` y levanta el nombre viejo.
   Los volúmenes viejos no se borran: `status` los lista y el runbook explica cómo borrarlos después de verificar.
4. Se vuelve a correr el job en GitHub: los nombres coinciden, el despliegue queda en verde y en «Deployments».

El nombre de la imagen, `mi-comercio:<sha>`, es el del proyecto y no el del comercio: no cambia con `COMPANY_NAME`, es interno del VPS y lo usan la limpieza y la vuelta atrás. En desarrollo siguen separados `frontend/.env.local` y `backend/.env`.

## Ruta base (RF-27, RF-28, RF-29)

El POS se sirve en `https://<dominio>/mi-comercio/`. El dominio es el nombre de host del VPS (`vps-6785810-x.dattaweb.com`).

**Fuente única: `APP_BASE_PATH=/mi-comercio` en `/srv/mi-comercio/.env`.** De ahí salen:
- **nginx:** las plantillas usan `${APP_BASE_PATH}`;
- **el backend:** compose arma `PUBLIC_BASE_URL=https://${APP_DOMAIN}${APP_BASE_PATH}` en el `environment` de `app`, que le gana a `env_file`. `backend.env` ya no define `PUBLIC_BASE_URL`, y `deploy.sh config` corta si la encuentra, igual que con `POS_COMPANY_NAME`: así no hay dos valores que puedan quedar distintos.

`APP_BASE_PATH` es obligatoria en producción (`:?` en compose) y tiene que cumplir `^/[a-z0-9][a-z0-9-]*$`: empieza con `/`, sin barra final. `deploy.sh config` la valida. Para cambiarla se edita `.env` y se despliega: no hace falta tocar código (RF-27).

**nginx le quita la ruta base** antes de pasarle el pedido a la app: `/mi-comercio/api/sales` llega como `/api/sales`. Así el backend no cambia sus rutas, el contrato sigue con `/api/...` y el chequeo de salud de `deploy.sh` no cambia. Lo que el backend necesita saber de la ruta base es solo lo que devuelve al navegador.

**Backend (RF-28).** La ruta base sale del path de `PUBLIC_BASE_URL`, que queda vacío en desarrollo (`http://localhost:8000`):
- `AuthConfig.base_path` (`security.py`), por ejemplo `/mi-comercio` o `""`;
- las cookies `pos_device` y `pos_session`, y la del estado de OAuth (`SessionMiddleware(path=...)`), usan `path=<base_path>`, o `/` si está vacía;
- las tres redirecciones del callback de Google (`routers/auth.py`) van a `<base_path>/` en lugar de `/`;
- `user_avatar_url` (`schemas.py`) antepone la ruta base: `/mi-comercio/api/auth/users/1/avatar?v=…`. El frontend usa ese valor tal cual en `<img src>`;
- `google_redirect_uri` ya se arma desde `PUBLIC_BASE_URL`, así que incluye la ruta base sin cambios;
- `main.py` le pasa `root_path=<base_path>` a uvicorn, para que `/api/docs` pida `/mi-comercio/openapi.json`. FastAPI marca como obsoleto el `root_path` del constructor y pide fijarlo en el servidor. Se probó: con `root_path`, las rutas sin prefijo siguen respondiendo (Starlette 1.10).

**Frontend (RF-29): rutas relativas.** La app no tiene router: la página siempre es `<ruta base>/`, así que las rutas relativas se resuelven dentro de la ruta base sin configurar nada en el build. Funcionan igual en la raíz (desarrollo) que bajo cualquier ruta.
- `vite.config.ts`: `base: './'`, así los recursos del build quedan como `./assets/…`;
- `shared/lib/httpClient.ts`: `BASE_URL = 'api'`, sin barra inicial;
- `GOOGLE_LOGIN_URL = 'api/auth/google/login'`;
- las plantillas descargables quedan como `./plantilla-*.xlsx`;
- el proxy de Vite en desarrollo no cambia (`/api` → `:8000`).

**La barra final** (caso límite): con `/mi-comercio`, sin la barra, las rutas relativas se resolverían contra la raíz. nginx redirige `/mi-comercio` a `/mi-comercio/` y `/` a `/mi-comercio/`.

**Contrato:** `API-CONTRACT.md` aclara que las rutas son relativas a la ruta base del despliegue, y que `avatar_url` ya la incluye.

## nginx: `deploy/nginx/templates/` (RF-1, RF-2)

nginx renderiza las plantillas `*.template` con `envsubst` al arrancar.

- **`00-http.conf.template`** (puerto 80):
  - `location /.well-known/acme-challenge/` sirve desde `/var/www/certbot`;
  - todo lo demás devuelve `return 301 https://$host$request_uri` (RF-2).
- **`10-https.conf.template`** (puerto 443, `http2`):
  - certificado en `/etc/letsencrypt/live/${APP_DOMAIN}/`;
  - TLS 1.2 y 1.3 según la configuración «intermediate» de Mozilla;
  - `Strict-Transport-Security`;
  - `client_max_body_size 20m`, para la importación de listas de precios y los avatares (el límite por defecto de nginx es 1 MB);
  - `proxy_set_header` de `Host`, `X-Forwarded-For`, `X-Forwarded-Proto` y `X-Forwarded-Prefix`;
  - ruta base (RF-27): `location = /` y `location = ${APP_BASE_PATH}` devuelven 301 a `${APP_BASE_PATH}/`; `location ^~ ${APP_BASE_PATH}/` hace `proxy_pass $upstream$app_uri`, donde `$app_uri` sale de un `map` sobre `$request_uri` que le quita la ruta base; cualquier otra ruta devuelve 404. Se usa `$request_uri` (la URI tal como llegó, sin decodificar y con los parámetros) y no un `rewrite`, que trabaja sobre la URI decodificada y la vuelve a codificar (puede alterar `%2F`). Una URI que nginx normaliza dentro de la ruta base pero que no la trae literal (`/%6Di-comercio/`) devuelve 404.
- **Arranque sin la app** (caso límite «Servidor web sin app»): `resolver 127.0.0.11 valid=10s` y `set $upstream http://app:8000; proxy_pass $upstream;`. nginx resuelve el nombre en cada pedido, no al arrancar, así que levanta aunque la app todavía no exista. Mientras tanto devuelve 502.
- **Primer certificado** (caso límite «Primer certificado»): la plantilla HTTPS se guarda como `10-https.conf.template.disabled` hasta que existe el certificado. `init-cert.sh` la activa.

## Certificados (RF-1, RF-3)

**`deploy/init-cert.sh`** se corre una sola vez y se puede volver a correr sin romper nada:
1. Si ya existe `live/${APP_DOMAIN}/fullchain.pem`, sale.
2. Levanta solo `nginx`, con la configuración HTTP.
3. Corre `docker compose run --rm certbot certonly --webroot -w /var/www/certbot -d $APP_DOMAIN --email $CERTBOT_EMAIL --agree-tos --no-eff-email`. Acepta `--staging`, que agrega `--dry-run`: prueba contra el servidor de pruebas de Let's Encrypt sin guardar nada ni gastar el cupo.
4. Renombra la plantilla HTTPS a `.template`, recrea nginx y corre `nginx -t`. Si falla, vuelve a dejar solo HTTP.

**Regla:** la plantilla HTTPS está activa si y solo si existe el certificado. El repo siempre la trae como `.disabled`. `init-cert.sh` la activa la primera vez, y `deploy.sh` vuelve a aplicar la regla cada vez que copia `config/<sha>/` (y al validar en `config`), porque si no, un despliegue apagaría HTTPS.

**Renovación:**
- `deploy/systemd/app-certbot-renew.service` corre `docker compose run --rm certbot renew --quiet` y después `docker compose exec nginx nginx -s reload`.
- `app-certbot-renew.timer` lo dispara dos veces por día con `RandomizedDelaySec=1h` y `Persistent=true` (RF-3).
- Let's Encrypt renueva cuando faltan menos de 30 días para el vencimiento. Let's Encrypt dejó de mandar mails de vencimiento en 2025, así que una renovación que falla no avisa sola: el runbook indica revisar la fecha una vez por mes («Certificados»).

## Servidor: `deploy/provision.sh` (RF-6, RF-7, RF-9, RF-19, RF-20, RF-22)

Se corre una vez como root en un Debian o Ubuntu recién instalado. Se puede volver a correr sin romper nada y aborta ante cualquier error (`set -euo pipefail`).

**Parte 1: base**
- Instala Docker Engine y el plugin de compose desde el repositorio oficial de Docker, más `nftables`, `curl` y `sudo` (lo necesita el sudoers de `deploy`; una imagen mínima de Debian puede no traerlo). Habilita `docker.service`, que arranca al bootear (RF-20).
- Copia `deploy/docker/daemon.json` a `/etc/docker/`: `log-driver: json-file`, `max-size: 10m`, `max-file: 3` (RF-22).
- Pone la zona horaria del host en `America/Argentina/Buenos_Aires` (RF-9; la usan los temporizadores y los logs del host).
- Crea un swap de 1 GB con `vm.swappiness=10`.
- Crea el usuario `deploy` (**fuera del grupo `docker`**, que equivale a root, y con la contraseña bloqueada), con `~/.ssh` en 700 y `authorized_keys` en 600, vacío. La clave pública de `deploy` la carga el operador siguiendo el runbook.
- Con `--ssh-endurecido` crea además `operador` (con sudo y contraseña) y le copia las claves de root. Sin la opción, el operador administra como root (RF-7, DT-1).
- Crea `/srv/mi-comercio` con sus subcarpetas, copia la configuración e instala `deploy.sh` en `/srv/mi-comercio/bin/`, con dueño root y permisos 755.

**Parte 2: seguridad y servicios**
- **Firewall (RF-6):** nftables en una tabla propia `inet app_filter` (`deploy/nftables/app_filter.nft`), **sin `flush ruleset`** para no borrar las reglas que crea Docker. Solo deja entrar a los puertos de SSH, 80 y 443, conexiones establecidas, loopback e ICMP (imprescindible en IPv6). Los puertos de SSH no están fijos en el archivo (`@SSH_PORTS@`): `provision.sh` los detecta (los `Port` de `sshd -T`, los puertos donde escucha `sshd` según `ss`, los de `ssh.socket` si está activo y el de la sesión SSH actual, de `SSH_CONNECTION`), suma los de `--puerto-ssh <N>` y escribe el archivo final. Si no encuentra ninguno, corta sin tocar el firewall. En DonWeb da 22 y 5189, y el panel solo deja pasar el 5189 (caso límite «SSH en un puerto no estándar»). La carga `app-firewall.service` al bootear, ordenado después de `nftables.service`, cuya configuración por defecto vacía todo el ruleset. Aunque el firewall falle, ni MariaDB ni la app publican puertos.
- **SSH (RF-7):** por ahora **no se toca**: el operador administra como root con la contraseña de DonWeb (decisión del operador del 2026-12-17; deuda técnica DT-1 en `docs/DEUDA-TECNICA.md`). `deploy` no puede entrar con contraseña porque la tiene bloqueada (`passwd -l`): solo con su clave `restrict`. El endurecimiento queda implementado detrás de `provision.sh --ssh-endurecido`: `deploy/ssh/10-app.conf` en `sshd_config.d/`: `PasswordAuthentication no`, `KbdInteractiveAuthentication no`, `PermitRootLogin no` y `AllowUsers operador deploy`. El prefijo `10-` le gana a `50-cloud-init.conf`. Antes de tocar nada verifica que `operador` tenga una clave y contraseña; valida con `sshd -t` y confirma los valores efectivos con `sshd -T`.
- **sudoers (RF-19):** `deploy ALL=(root) NOPASSWD: /srv/mi-comercio/bin/deploy.sh`, sin ningún otro permiso.
- Instala y habilita `app-certbot-renew.timer`.
- Corre `apt-get clean`.

Los secretos no los crea el script. `.env` y `backend.env` los completa el operador a mano siguiendo el runbook (RF-8).

## CI/CD: `.github/workflows/ci.yml`

Se dispara con `push` a cualquier rama y con `pull_request`.

**Job `backend` (RF-10):**
- `services: mariadb:10.11`, la misma versión que desarrollo y producción, con base y usuario de prueba.
- Python 3.12 con `actions/setup-python` y Poetry 1.8.5.
- `poetry install` y `poetry run alembic upgrade head` contra el servicio: prueba las migraciones en una base real antes de que lleguen a producción (caso límite «CI en verde pero fallo en el VPS»).
- `poetry run pytest` con `POS_TEST_DB_URL` y `DATABASE_URL`. Hoy no hay tests con la marca `integration`. La CI queda preparada para cuando existan.

**Job `frontend` (RF-10):** Node 20, `npm ci`, `npm run typecheck`, `npm test` y `npm run build`.

**Job `deploy` (RF-13, RF-16, RF-17, RF-18, RF-19):**
- `needs: [backend, frontend]` e `if: github.event_name == 'push' && github.ref == 'refs/heads/main'`. Un merge a `main` es un push, así que se despliega solo cuando los dos jobs están en verde (RF-13).
- `environment: production` con `url: https://${{ vars.APP_DOMAIN }}/` (redirige a la ruta base). GitHub registra en «Deployments» qué commit quedó desplegado (RF-16).
- `concurrency: { group: deploy-production, cancel-in-progress: false }`. Un segundo merge espera al primero sin cancelarlo (RF-17).
- Pasos:
  1. Corta si `vars.COMPANY_NAME` está vacía y corre `docker build --build-arg COMPANY_NAME="${{ vars.COMPANY_NAME }}" -t mi-comercio:${{ github.sha }} .` (RF-18, RF-26).
  2. Configura SSH con `VPS_SSH_KEY` (archivo temporal con permisos 600, que nunca se imprime), `VPS_KNOWN_HOSTS` y el puerto `vars.VPS_SSH_PORT` (22 si está vacía; corta si no es un número).
  3. `tar -cz -C deploy compose.yml nginx mariadb | ssh deploy@$VPS_HOST sudo /srv/mi-comercio/bin/deploy.sh config <sha>`: sube y valida la configuración de esa versión (RF-24). Si es inválida, el job termina en rojo antes de tocar nada.
  4. `docker save mi-comercio:<sha> | gzip | ssh deploy@$VPS_HOST sudo /srv/mi-comercio/bin/deploy.sh deploy <sha>`: la imagen viaja por stdin, sin registry, y `deploy` aplica la configuración ya validada.
  5. `curl -fsSL https://<dominio>/` sigue la redirección hasta la ruta base y toma la URL final (`%{url_effective}`); después `curl -fsS <URL final>api/auth/device`. Prueban de punta a punta nginx, TLS, la redirección de la raíz y la app (RF-1, RF-16, RF-27), sin repetir la ruta base en GitHub.
- Si cualquier paso falla, el job queda en rojo y el despliegue figura como fallido en GitHub (RF-15).

## `deploy/deploy.sh` (RF-14, RF-15, RF-16, RF-17, RF-22, RF-24)

**`init "<nombre>"`** (RF-26): normaliza el nombre, escribe `.env.instance` (si ya existe con otro valor, sale con código 1 y remite a `rename`) y crea `.env.image` vacío si falta. Los demás subcomandos salen con código 1 si falta `.env.instance`.

**`config <sha>`** (RF-24): toma el `flock` y descomprime desde stdin en `/srv/mi-comercio/config/<sha>.staged/`. Corta si `backend.env` define `POS_COMPANY_NAME` (RF-26) o `PUBLIC_BASE_URL` (RF-27), y si `APP_BASE_PATH` de `.env` no cumple el formato. Después valida, sin tocar nada de lo que está corriendo:
- `docker compose -f config/<sha>.staged/compose.yml config -q`;
- `nginx -t` en un contenedor temporal `nginx:stable-alpine`, con las plantillas nuevas, el volumen `letsencrypt` en solo lectura, `APP_DOMAIN` y `APP_BASE_PATH`. La imagen renderiza las plantillas antes de correr `nginx -t`.

Si las dos validaciones pasan, renombra la carpeta a `config/<sha>/`. Si alguna falla, la borra y sale con código 1: la configuración activa queda igual.

**Validaciones de seguridad de `config`** (corre como root con datos de GitHub, RF-19):
- El tar se revisa antes de extraerlo: tope de 5 MB, solo archivos y carpetas comunes (sin enlaces) y solo rutas de una lista permitida (`compose.yml`, `nginx/templates/*`, `mariadb/*.cnf`).
- El `compose.yml` normalizado no puede pedir `privileged`, `network_mode`/`pid`/`ipc`/`uts`/`userns_mode: host`, `cap_add`, `devices` ni `security_opt`, ni montar rutas del host fuera de `/srv/mi-comercio/nginx` y `/srv/mi-comercio/mariadb`. Sin esto, un `compose.yml` del repo daría root sobre el VPS.
- La versión tiene que ser un sha válido, y `.env.instance` tiene que existir.

**`deploy <sha>`:**
1. `flock -n /srv/mi-comercio/deploy.lock`, o espera hasta 10 minutos (RF-17).
2. Recibe la imagen desde stdin en un archivo en disco y, **antes** de `docker load`, revisa que `manifest.json` e `index.json` traigan solo el tag `mi-comercio:<sha>`: `docker load` pisa cualquier tag del archivo, y una imagen con el nombre de `nginx` o `mariadb` reemplazaría a las oficiales. Verifica que existan `mi-comercio:<sha>` y `config/<sha>/`. Compara el nombre normalizado de la imagen con `.env.instance`; si difieren, sale con código 1 sin parar nada y remite a `rename` (RF-26).
3. Guarda el tag activo de `.env.image` como `PREV`.
4. `docker compose stop app`. Acá empieza el corte, aceptado por la spec.
5. Copia `config/<sha>/` sobre `/srv/mi-comercio/` (`compose.yml`, `nginx/templates/`, `mariadb/50-pos.cnf`). Antes compara sumas de verificación para saber qué cambió (RF-24). Si cambió `50-pos.cnf`, recrea MariaDB con `docker compose up -d --wait --force-recreate mariadb`, porque el archivo se monta suelto y un `restart` seguiría viendo el viejo. Aprovecha el corte.
6. Corre `APP_IMAGE_TAG=<sha> docker compose run --rm migrate` (RF-14). Si falla, vuelve a aplicar `config/<PREV>/`, levanta `app` con `PREV` y sale con código 1 (RF-15). La versión anterior solo arranca si la migración no llegó a aplicarse; si no, el runbook explica la recuperación (caso límite «Migración fallida»).
7. Escribe `APP_IMAGE_TAG=<sha>` en `.env.image` y corre `docker compose up -d app`.
8. Chequeo de salud: hasta 30 segundos esperando que `docker compose exec -T app python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/auth/device')"` responda. `GET /api/auth/device` responde 200 sin sesión y ya está en el contrato, así que no hace falta un endpoint nuevo. Si no responde, sale con código 1 (RF-16, RF-15).
9. Aplica el resto de la configuración (RF-24):
   - si cambiaron las plantillas de nginx, `docker compose up -d --force-recreate nginx`;
   - si cambió `compose.yml`, `docker compose up -d --remove-orphans`, que recrea solo los servicios cuya definición cambió.
10. Conserva 3 versiones, incluida la activa, y borra las demás imágenes `mi-comercio` y carpetas `config/<sha>/`. Después corre `docker image prune -f` (RF-22). El orden es el de llegada de `config/<sha>`, que es el orden de los despliegues: la fecha de construcción de la imagen no sirve, porque un build que solo cambia etiquetas la repite.

**`rollback <sha> [--downgrade <revisión>]`** (RF-15):
- Si se pasa `--downgrade`, primero corre `alembic downgrade <revisión>` con la imagen **activa**, que es la que tiene esos scripts.
- Después vuelve a aplicar `config/<sha>/` de esa versión, con la misma lógica de los pasos 5 y 9, escribe `<sha>` en `.env.image`, hace `up -d app` y corre el chequeo de salud.
- `--help` advierte que el downgrade puede borrar datos y que no hay respaldos.

**`rename <sha>`** (RF-26): ver «Nombre del comercio».

**`status`:** muestra el tag activo, `APP_INSTANCE`, las imágenes disponibles, `docker compose ps` y los volúmenes de nombres anteriores que queden por borrar.

## Protección de `main` (RF-11, RF-12)

Un ruleset de GitHub sobre `main`, configurado a mano y documentado en el runbook:
- exige PR con los checks `backend` y `frontend` en verde;
- 0 aprobaciones (hay un único desarrollador);
- bloquea push directo y force push;
- **sin bypass para administradores**.

## Secretos (RF-19)

- Secretos del entorno `production`: `VPS_HOST`, `VPS_SSH_KEY` (clave nueva, solo para el usuario `deploy`) y `VPS_KNOWN_HOSTS` (huella del servidor).
- Variables (no secretas): `APP_DOMAIN`, `COMPANY_NAME` (RF-26) y `VPS_SSH_PORT` (en DonWeb, 5189). `VPS_KNOWN_HOSTS` se genera con `ssh-keyscan -p <puerto>`, que con un puerto distinto de 22 imprime `[<dominio>]:<puerto> ...`. La ruta base no va en GitHub: vive en `/srv/mi-comercio/.env` (RF-27).
- El entorno `production` solo acepta despliegues desde `main`. Los PR de forks no reciben secretos.
- Los secretos de la app y de MariaDB **no pasan por GitHub**: viven solo en `/srv/mi-comercio/.env` y `/srv/mi-comercio/backend.env`.
- El usuario `deploy` no está en el grupo `docker` y solo puede ejecutar `deploy.sh` con sudo.
- Su clave pública se carga en `~deploy/.ssh/authorized_keys` con la opción `restrict`, que desactiva reenvío de puertos, agente, X11 y terminal interactiva. GitHub solo puede correr comandos sueltos por SSH, y el único con sudo es `deploy.sh`.
- `deploy.sh` no se sincroniza desde GitHub. Corre como root, así que si GitHub pudiera reemplazarlo, tendría control total del servidor.

## Backend `[BE]`

- **Dominio, aplicación e infraestructura:** sin cambios de código. `load_auth_config` (`backend/infrastructure/web/security.py`) ya obliga a que `PUBLIC_BASE_URL` sea https fuera de localhost, `COOKIE_SECURE` vale `true` por defecto y `google_redirect_uri` se arma desde la URL pública. RF-5 se cumple con la configuración de producción.
- **Ruta base (RF-28):** ver «Ruta base». Cambian `security.py`, `routers/auth.py`, `schemas.py`, `app.py` (`SessionMiddleware`) y `main.py`.
- **Migración y `SCHEMA-DB.md`:** sin cambios. **`API-CONTRACT.md`:** la aclaración de la ruta base.
- **Test nuevo (RF-5):** `tests/unit/infrastructure/test_auth_config.py`. Comprueba que:
  - con `COOKIE_SECURE` sin definir, `cookie_secure` es `True`;
  - con una `PUBLIC_BASE_URL` `http://` que no sea localhost, `load_auth_config` falla;
  - `google_redirect_uri` es `https://<dominio>/api/auth/google/callback` (con ruta base, `https://<dominio>/mi-comercio/api/auth/google/callback`);
  - `set_device_cookie` y `set_session_cookie` emiten `Secure` y `HttpOnly`.
- **Nombre del comercio (RF-25):** `infrastructure/web/company.py`, en infraestructura porque es configuración del entorno:
  - `get_company_name()` lee `POS_COMPANY_NAME`. En producción la fija la imagen desde `COMPANY_NAME` (RF-26); en desarrollo, `backend/.env`. Si no está definida o queda vacía, devuelve `POS`.
  - `company_slug(name)` normaliza el nombre para usarlo en rutas: minúsculas, sin acentos (NFKD), cualquier carácter que no sea letra o número pasa a `-`, sin guiones repetidos ni en los extremos. Si queda vacío, devuelve `pos`. Ejemplos: «Almacén Don José» → `almacen-don-jose`, «Kiosco 24/7» → `kiosco-24-7`.
  - `logging_config.py` escribe en `~/.local/share/<company_slug>/pos.log`, en lugar de `kiosco-pos`.
  - `app.py` usa el nombre como `title` de FastAPI (`/api/docs`) y una descripción genérica: «API REST del punto de venta».
  - `pyproject.toml`: `name = "mi-comercio-web-backend"` y descripción genérica. No cambia dependencias; `poetry check --lock` confirma que el lock sigue válido.
  - `backend/.env.example` documenta `POS_COMPANY_NAME` para desarrollo, junto a las variables `POS_*` opcionales.
- **Test nuevo (RF-28):** `tests/unit/infrastructure/test_base_path.py`. Comprueba que:
  - `base_path` sale del path de `PUBLIC_BASE_URL`: `/mi-comercio`, con o sin barra final, y `""` sin path;
  - las cookies llevan `Path=/mi-comercio`, o `Path=/` sin ruta base;
  - el callback redirige a `/mi-comercio/` (y a `/mi-comercio/?device_error=…` ante un error);
  - `avatar_url` incluye la ruta base;
  - `/api/docs` apunta a `<ruta base>/openapi.json`.
- **Test nuevo (RF-25):** `tests/unit/infrastructure/test_company.py`. Comprueba el valor por defecto (sin variable y con variable vacía), el nombre configurado, la normalización (acentos, espacios, símbolos y un nombre sin letras ni números) y que el título de la app sea el nombre configurado.

## Frontend `[FE]`

- **Features, endpoints, estado y atajos:** sin cambios. La API se consume desde el mismo origen (RF-4).
- **Ruta base (RF-29):** rutas relativas (`base: './'`, `api`, `api/auth/google/login`, `./plantilla-*.xlsx`). Ver «Ruta base».
- **Nombre del comercio (RF-26):** `DeviceLoginView.tsx` y `LoginView.tsx` tienen «Trade Manager POS» fijo, e `index.html` también en el `<title>`. Pasan a usar `appConfig.companyName` (`src/app/config.ts`, que ya usa `AppHeader.tsx`). El `<title>` queda genérico y `main.tsx` lo reemplaza con `document.title` al arrancar.
- **Build:** `VITE_COMPANY_NAME` sale del build arg `COMPANY_NAME` de la imagen, tomado de la variable `COMPANY_NAME` de GitHub (RF-26).
- **Verificación (RF-4, RF-29):** recorrido manual en `https://<dominio>/mi-comercio/`, con la foto de un usuario visible. Autorizar un equipo con Google, entrar con PIN, vender, cerrar caja y recargar la página.

## Documentación

**`deploy/README.md` (runbook en español):**
1. VPS y dominio (el nombre de host del VPS; cómo pasar a un dominio propio).
2. `provision.sh`.
3. `.env` (con `APP_BASE_PATH`) y `backend.env` con secretos nuevos (RF-8), y `deploy.sh init "<COMPANY_NAME>"` (RF-26).
4. Callback en Google Cloud, con la ruta base (`https://<dominio>/mi-comercio/api/auth/google/callback`).
5. `init-cert.sh`.
6. Clave de despliegue: generarla en la máquina del operador (`ssh-keygen -t ed25519`), cargar la pública en `~deploy/.ssh/authorized_keys` del VPS con `restrict` y la privada como secreto `VPS_SSH_KEY`.
7. Configuración de GitHub.
8. Primer despliegue.
9. Cambio del PIN de `Administrador` (RF-8).
10. Vuelta atrás (RF-15).
11. Recuperación si un contenedor no vuelve solo (RF-21).
12. Chequeo de certificados (RF-3).
13. Disco, memoria e imágenes (`df -h`, `free -h`, `docker system df`) (RF-22).
14. Qué se sincroniza solo (RF-24) y qué requiere volver a correr `provision.sh` (`deploy.sh`, `daemon.json`, temporizadores, firewall, SSH).
15. Cambio de la ruta base: `APP_BASE_PATH`, callback de Google y nueva autorización de las cajas (RF-27).
16. Cambio de nombre del cliente: `COMPANY_NAME`, `deploy.sh rename` y borrado de los volúmenes viejos (RF-26).

**Otros:**
- `docs/README.md`: agregar `deploy/` y `DEUDA-TECNICA.md` al mapa, y `[INFRA]` a los prompts por fase.
- `docs/DEUDA-TECNICA.md`: DT-1, endurecer el acceso SSH (RF-7).
- `README.md` de la raíz: una línea que remita a `deploy/README.md`.

## Decisiones técnicas

| Decisión | Alternativa descartada | Por qué |
|---|---|---|
| Nombre del comercio en una variable de GitHub, que viaja en la imagen | Nombre en el `.env` del servidor, o una variable distinta por componente | Decisión del operador. Una sola fuente para frontend, backend, logs, contenedores y volúmenes (RF-26). El servidor lee el nombre de la imagen con la misma función del backend, así que no hay dos normalizaciones distintas. |
| Cambio de nombre con `deploy.sh rename` manual | Copiar los volúmenes automáticamente durante el despliegue | Decisión del operador. Copiar la base sin respaldos conviene hacerlo con el operador presente. El despliegue frena antes de tocar nada. |
| Ruta base en `.env` del VPS, y `PUBLIC_BASE_URL` armada por compose | Una variable de GitHub, o la ruta escrita en `backend.env` y en `.env` | Una sola fuente (RF-27). Cambiarla no requiere reconstruir la imagen, y GitHub no tiene que saberla. |
| nginx le quita la ruta base a cada pedido | Montar la app de FastAPI bajo la ruta base | El backend y el contrato no cambian sus rutas, y el chequeo de salud y el desarrollo siguen igual. |
| Frontend con rutas relativas | `base` de Vite y la URL de la API fijadas en el build | Una sola imagen sirve en la raíz o en cualquier ruta, sin build args. Es posible porque la app no tiene router. |
| Nombre de host del VPS como dominio | Registrar un `.com` o `.com.ar` | Decisión del operador: sin costo ni trámite. Un dominio propio se puede adoptar después cambiando `APP_DOMAIN`, el certificado y el callback de Google. |
| Docker Compose como único orquestador | systemd por servicio, Swarm o Kubernetes | Un solo VPS y un solo operador. Compose ya se usa en desarrollo, y `restart: unless-stopped` cubre el arranque al bootear y la recuperación ante caídas (RF-20, RF-21). |
| Todo en contenedores | Instalar en el sistema | Decisión del operador. Da la misma base que desarrollo, Python fijo en la imagen (la distro del VPS no importa) y vuelta atrás por tag. Cuesta unos 100 MB de RAM por el daemon de Docker. |
| nginx + certbot | Caddy | Decisión del operador. Es el estándar de la industria. El costo es resolver aparte el primer certificado y la recarga después de renovar. |
| MariaDB 10.11 | 11.8 | La misma versión que `docker-compose.yml` de desarrollo y que la CI. |
| Imagen enviada por SSH (`docker save`) | Registry (GHCR) | No requiere token de lectura en el VPS ni depende de si el repo es privado y de su cupo. RF-19 queda más simple. Cada despliegue transfiere ~100 MB comprimidos, irrelevante frente a 1 TB. |
| Dockerfile autocontenido en varias etapas | Copiar el `dist` del artefacto de la CI | `docker build .` funciona igual en cualquier lado. Cuesta alrededor de un minuto más de CI. |
| Temporizador del host para renovar | Contenedor de certbot en bucle más una recarga periódica de nginx | No deja un proceso Python residente (~50 MB) y recarga solo después de renovar. |
| Plantillas de nginx con `envsubst` y `resolver` | Configuración fija con `upstream app` | El dominio sale de `.env` sin editar archivos, y nginx arranca aunque la app no exista. |
| Parar, migrar y arrancar en `deploy.sh` | `docker compose up -d` con `depends_on` | Con `up -d`, la versión vieja seguiría atendiendo mientras se migra, contra un esquema nuevo. |
| Repositorio oficial de Docker | Paquetes `docker.io` de la distro | Versión al día de compose v2 en cualquier distro. |
| `deploy` fuera del grupo `docker` y solo `deploy.sh` por sudo | `deploy` dentro del grupo `docker` | El grupo `docker` equivale a root. Así el acceso de GitHub queda limitado a desplegar (RF-19). |
| Sincronizar `deploy/` (compose, nginx, MariaDB) en cada despliegue, validando antes de aplicar | Copiar la configuración a mano o hacer `git pull` en el VPS | A mano es fácil olvidarse y el VPS queda distinto del repo. `git pull` necesita credenciales del repo en el VPS. Validar antes evita que una plantilla rota tire abajo el sitio (RF-24). |
| Administrar como root con contraseña, por ahora | SSH solo con clave desde el primer día | Decisión del operador (RF-7). El endurecimiento ya está hecho y probado detrás de `--ssh-endurecido`, y queda como deuda técnica DT-1. El acceso de GitHub no cambia: solo con clave y solo `deploy.sh`. |
| `deploy.sh` y el aprovisionamiento fuera de la sincronización | Sincronizar también `deploy.sh` y la configuración del host | `deploy.sh` corre como root. Si GitHub pudiera reemplazarlo, una credencial filtrada daría control total del servidor (RF-19). |
| nftables en una tabla propia | `flush ruleset` o ufw | `flush ruleset` borra las reglas de Docker y rompe la red de los contenedores. Además, ni la base ni la app publican puertos, así que no dependen del firewall. |

## Riesgos y dudas

- **Root con contraseña (DT-1).** Es lo primero que prueban los ataques automáticos. Mitigación mientras tanto: el runbook pide cambiar la contraseña de DonWeb por una larga y aleatoria.
- **Memoria.** Estimación: sistema 150 + Docker 100 + MariaDB 220 + app 120 + nginx 10 ≈ 600 MB. Entra en 1 GB con el swap y MariaDB ajustada, pero un `docker load` durante la venta suma presión. Se acepta el riesgo por el corte breve de cada despliegue.
- **Venta duplicada.** La API no tiene clave de idempotencia. Una venta confirmada justo durante el corte podría duplicarse al reintentar. Es un riesgo residual, aceptado en la spec.
- **Vuelta atrás con migraciones.** Un downgrade puede borrar datos y no hay respaldos. El runbook lo advierte.
- **Sin conflictos con las constituciones.** Raíz §7: la verificación conjunta corre en la CI. Backend §8: RF-5 y RF-25 tienen sus tests. Frontend §10: no se agregan tests de frontend.
- [NECESITA ACLARACIÓN] Confirmar que las imágenes base (`python`, `node`, `mariadb`, `nginx`, `certbot`), el repositorio oficial de Docker y las acciones oficiales de GitHub no cuentan como «dependencias nuevas» para la regla de aprobación.
- **Nombre de host del proveedor.** `dattaweb.com` no está en la Public Suffix List, así que, para Let's Encrypt, todos los clientes de DonWeb comparten el cupo semanal de certificados nuevos. Si `init-cert.sh` falla por límite de cupo («too many certificates»), se reintenta días después. Las renovaciones no consumen ese cupo.
- Resuelto (2026-12-17): el email de Let's Encrypt (`CERTBOT_EMAIL`) lo carga el operador en `/srv/mi-comercio/.env` en T19 y no va en el repositorio; Let's Encrypt lo pide para registrar la cuenta.

## Cobertura de RF

| RF | Entorno | Dónde se cubre | Verificación |
|---|---|---|---|
| RF-1 | INFRA | nginx (HTTPS) + `init-cert.sh` | `curl -I https://<dominio>` con certificado válido |
| RF-2 | INFRA | Plantilla HTTP de nginx (301) | `curl -I http://<dominio>` → 301 a https |
| RF-3 | INFRA | Temporizador `app-certbot-renew` | `certbot renew --dry-run` en verde y temporizador activo |
| RF-4 | FE | FastAPI sirve `dist/` y `httpClient` usa `api` relativa | Recorrido manual en `https://<dominio>/mi-comercio/` |
| RF-5 | BE | `load_auth_config` + `backend.env` | `test_auth_config.py` + cookies `Secure` en el navegador |
| RF-6 | INFRA | Sin `ports` en `mariadb` ni `app`, nftables con los puertos de SSH detectados | `nmap -p 1-65535 <dominio>`: solo el puerto SSH, 80 y 443 |
| RF-7 | INFRA | `deploy` con la contraseña bloqueada y clave `restrict`; root con contraseña nueva (DT-1) | Una contraseña incorrecta es rechazada; `deploy` no entra con contraseña ni abre terminal |
| RF-8 | INFRA | Runbook: secretos nuevos y cambio de PIN | PIN `1234` rechazado, `SECRET_KEY` distinta de la de desarrollo |
| RF-9 | INFRA | `tzdata` + `TZ` en la imagen, en compose y en el host | Una venta de prueba muestra la hora de Argentina |
| RF-10 | INFRA | Jobs `backend` y `frontend` | Push a una rama: checks visibles |
| RF-11 | INFRA | Ruleset con checks obligatorios | PR con un test roto queda en rojo y sin merge |
| RF-12 | INFRA | Ruleset: PR obligatorio, sin push directo | `git push origin main` rechazado |
| RF-13 | INFRA | Job `deploy` con `needs` + `if` en `main` | Merge → despliegue sin intervención |
| RF-14 | INFRA | `deploy.sh`, paso 6 (`migrate`) | Merge con una migración → base en el head nuevo |
| RF-15 | INFRA | Job en rojo + `deploy.sh rollback` + runbook | Despliegue roto a propósito → rojo → vuelta atrás manual |
| RF-16 | INFRA | Chequeo de salud + entorno `production` | «Deployments» muestra el commit y el dominio responde |
| RF-17 | INFRA | `concurrency` + `flock` | Dos merges seguidos: el segundo espera |
| RF-18 | INFRA | `docker build` en la CI, `docker load` en el VPS | El VPS no tiene Node ni compila nada |
| RF-19 | INFRA | Secretos del entorno + `deploy` restringido | Revisar secretos y sudoers; el repo no tiene secretos |
| RF-20 | INFRA | `docker.service` habilitado + `restart: unless-stopped` | `reboot` → la app responde sola |
| RF-21 | INFRA | `restart: unless-stopped` + runbook | El proceso de la app termina (`kill 1` dentro del contenedor) → vuelve sola. `docker kill` es una parada manual y no reinicia |
| RF-22 | INFRA | `daemon.json`, limpieza de imágenes y rotación de logs | Después de 4 despliegues quedan 3 imágenes `mi-comercio` |
| RF-23 | INFRA | Volúmenes `db_data`, `avatars`, `letsencrypt` y `certbot_webroot` | `down` y `up -d` → datos, avatares y certificado intactos |
| RF-24 | INFRA | `deploy.sh config` (validación) + pasos 5 y 9 de `deploy` + paso 3 del job | Un cambio en una plantilla de nginx llega con el merge; una plantilla rota deja el job en rojo y el sitio sigue funcionando |
| RF-25 | BE | `company.py` + `POS_COMPANY_NAME` en el Dockerfile | `test_company.py` + `docker run` con un nombre de prueba: logs en `~/.local/share/<slug>/` |
| RF-26 | INFRA | `COMPANY_NAME` → `Dockerfile` → `.env.instance` + `name: ${APP_INSTANCE}` + `deploy.sh init/rename` | Mismo nombre en header, `/api/docs`, logs, contenedores y volúmenes; un cambio de nombre frena el despliegue y `rename` lo aplica conservando los datos |
| RF-27 | INFRA | `APP_BASE_PATH` en `.env` + plantillas de nginx + `PUBLIC_BASE_URL` en compose + validación en `deploy.sh config` | `curl -I https://<dominio>/` y `…/mi-comercio` → 301 a `/mi-comercio/`; `…/mi-comercio/` → 200 |
| RF-28 | BE | `AuthConfig.base_path`: cookies, redirecciones, `avatar_url` y `root_path` | `test_base_path.py` + el login con Google vuelve a `/mi-comercio/` |
| RF-29 | FE | Rutas relativas (`base: './'`, `api`) | Recorrido manual bajo `/mi-comercio/` y `npm run dev` en la raíz |
