# Tareas 001 — Despliegue en VPS DonWeb con CI/CD de GitHub

Spec: [`spec.md`](spec.md) · Plan: [`plan.md`](plan.md)

Cada tarea dura menos de 30 minutos. Están ordenadas por dependencia: una tarea solo usa lo que dejaron hechas las anteriores. Se trabaja una por vez y se para al terminarla.

| Fase | Tareas | Quién | Qué |
|---|---|---|---|
| A — Repositorio | T1–T16 (incluye T2a, T2b, T4a y T16a) | El agente | Archivos del repositorio. El backend va primero (constitución §4). |
| B — Configuración | T17–T21 | El usuario, con el runbook | DonWeb, el VPS y GitHub. El agente no tiene acceso al VPS ni a la configuración de GitHub. |
| C — Verificación | T22–T27 | El usuario, con el agente | Primer despliegue y verificación de los RF sobre el servidor. |

Ningún commit ni `git push` sin pedido explícito. Los pasos que requieren push los dispara el usuario.

## Antes de empezar

Estas dudas bloquean algunas tareas:

- [x] Confirmar que las imágenes base (`python`, `node`, `mariadb`, `nginx`, `certbot`), el repositorio oficial de Docker y las acciones oficiales de GitHub no cuentan como «dependencias nuevas». Bloquea **T2**, **T4**, **T5**, **T7** y **T12**. Aprobado por el usuario el 2026-12-17.
- [ ] Definir el email para Let's Encrypt (`CERTBOT_EMAIL`). Bloquea **T19**.
- [ ] Elegir el dominio (única duda abierta de la spec). Bloquea **T17**.

## Fase A — Repositorio

- [x] **T1 [BE]** Crear `backend/tests/unit/infrastructure/test_auth_config.py`. Tiene que comprobar:
  - que `cookie_secure` vale `True` si `COOKIE_SECURE` no está definida;
  - que `load_auth_config` falla con una `PUBLIC_BASE_URL` `http://` que no sea localhost;
  - que `google_redirect_uri` es `https://<dominio>/api/auth/google/callback`;
  - que `set_device_cookie` y `set_session_cookie` emiten `Secure` y `HttpOnly`.

  No toca código de producción.
  - RF: RF-5
  - Hecho cuando: `poetry run pytest` (desde `backend/`) está en verde, incluye los tests nuevos y la cobertura de `domain/` sigue en 100 %.
  - Nota (2026-12-17): los 27 tests pasan (6 nuevos). `poetry run pytest --cov` da 71,04 % en `domain/` con y sin los tests nuevos: la cobertura ya estaba por debajo del 100 % antes de esta spec y T1 no la cambia. Queda como deuda aparte, fuera de la spec 001 (`price_calculator.py`, `sale_query_repository.py` y `repositories.py` en 0 %, `product_repository.py` en 87 %).

- [x] **T2 [INFRA]** Crear el `Dockerfile` de la raíz y el `.dockerignore`. El Dockerfile tiene tres etapas:
  - `frontend`: `node:20-alpine`, `npm ci` y `npm run build`, con el nombre del comercio como build arg (`ARG COMPANY_NAME` desde T4a);
  - `deps`: `python:3.12-slim`, Poetry 1.8.5, `poetry export --only main` y venv en `/opt/venv`;
  - final: `python:3.12-slim` con `tzdata`, `TZ=America/Argentina/Buenos_Aires`, usuario `pos` con HOME escribible, `/app/backend` y `/app/frontend/dist`, y `CMD ["python3", "main.py"]`.

  El `.dockerignore` sigue la lista del plan.
  - RF: RF-9, RF-18
  - Hecho cuando: `docker build -t pos-app:test .` termina sin errores. Con `docker run --rm pos-app:test`:
    - `date +%z` imprime `-0300`;
    - `id -un` imprime `pos`;
    - `ls /app/frontend/dist/index.html` existe.

    `docker image ls pos-app:test` muestra menos de 400 MB.

- [x] **T2a [BE]** Nombre del comercio configurable en el backend:
  - crear `backend/infrastructure/web/company.py` con `get_company_name()` (lee `POS_COMPANY_NAME`, `POS` por defecto) y `company_slug(name)`;
  - `logging_config.py` escribe en `~/.local/share/<company_slug>/pos.log`;
  - `app.py` usa el nombre como título de `/api/docs`, con una descripción genérica;
  - `pyproject.toml` con `name` y `description` genéricos;
  - documentar `POS_COMPANY_NAME` en `backend/.env.example` y actualizar la ruta de los logs en el `README.md` de la raíz;
  - crear `backend/tests/unit/infrastructure/test_company.py`.
  - RF: RF-25
  - Hecho cuando: `poetry run pytest` está en verde e incluye los tests nuevos, `poetry check --lock` no da errores y no queda `kiosco-pos` en el código ni en el `README.md`.

- [x] **T2b [INFRA]** En la etapa final del `Dockerfile`, `ARG VITE_COMPANY_NAME` y `ENV POS_COMPANY_NAME=${VITE_COMPANY_NAME}`. Actualizar el comentario de la ruta de los logs.
  - RF: RF-25
  - Nota: desde T4a el build arg se llama `COMPANY_NAME` y alimenta frontend y backend (RF-26).
  - Hecho cuando: con `docker build --build-arg VITE_COMPANY_NAME="Almacén Don José" -t pos-app:test .`, `docker run --rm pos-app:test python3 -c "from infrastructure.web.logging_config import setup_logging; print(setup_logging())"` imprime `/home/pos/.local/share/almacen-don-jose/pos.log`, y con `-e POS_COMPANY_NAME=Otro` imprime `/home/pos/.local/share/otro/pos.log`. Sin el build arg, la ruta es `/home/pos/.local/share/pos/pos.log`.

- [x] **T3 [INFRA]** Crear `deploy/mariadb/50-pos.cnf` y `deploy/docker/daemon.json`:
  - `50-pos.cnf` (sección `[mysqld]`): `innodb_buffer_pool_size=128M`, `performance_schema=OFF` y `max_connections=40`;
  - `daemon.json`: `log-driver json-file`, `max-size 10m` y `max-file 3`.
  - RF: RF-6, RF-22
  - Hecho cuando: `python3 -m json.tool deploy/docker/daemon.json` lo parsea sin errores y el `.cnf` tiene esos valores, cada uno con un comentario en español que lo explica.

- [x] **T4 [INFRA]** Crear `deploy/compose.yml` con los servicios `mariadb`, `migrate` y `app`:
  - volúmenes `db_data` y `avatars`;
  - healthcheck de MariaDB;
  - `depends_on` con `service_healthy` y `service_completed_successfully`;
  - `restart: unless-stopped` en `mariadb` y `app`, y `"no"` en `migrate`;
  - `TZ` en todos los servicios;
  - `stop_grace_period: 30s` en la app;
  - sin `ports` en ninguno de los tres.

  También crear `deploy/.env.example` y `deploy/backend.env.example`, sin secretos reales.
  - RF: RF-6, RF-9, RF-14, RF-20, RF-21, RF-23
  - Hecho cuando: localmente, con los `.example` copiados y la imagen de T2, se cumple todo esto:
    - `docker compose -f deploy/compose.yml config` es válido;
    - `up -d` corre `migrate` y termina con código 0;
    - la app responde a `/api/auth/device` desde `docker compose exec app`;
    - `docker compose ps` no muestra puertos publicados;
    - si el proceso de la app termina (`docker compose exec app sh -c 'kill 1'`), la app vuelve sola.
  - Nota (2026-12-17): el criterio original era `docker compose kill app`, pero Docker toma `kill` y `stop` como paradas manuales y no aplica `restart: unless-stopped` hasta el próximo `up -d`. La caída real del RF-21 (el proceso termina solo) sí reinicia: se verificó con `kill 1` desde adentro del contenedor (`RestartCount` pasó a 1 y la app respondió 200).

- [x] **T4a [INFRA]** Nombre del comercio centralizado en contenedores y volúmenes:
  - `Dockerfile`: un solo `ARG COMPANY_NAME=POS` que se expone como `VITE_COMPANY_NAME` (frontend) y `POS_COMPANY_NAME` (backend);
  - `compose.yml`: `name: ${APP_INSTANCE:?...}`, con `--env-file .env.instance` documentado en el encabezado; la app no recibe `POS_COMPANY_NAME` de compose;
  - `backend.env.example`: nota de que `POS_COMPANY_NAME` no va ahí; `deploy/.env.example`: nota sobre `.env.instance`; `backend/.env.example`: `POS_COMPANY_NAME` solo para desarrollo;
  - `.gitignore`: `backend.env`.
  - RF: RF-25, RF-26
  - Hecho cuando:
    - con `docker build --build-arg COMPANY_NAME="Almacén Don José" -t pos-app:test .`, el bundle contiene el nombre y, en la imagen, `company_slug(get_company_name())` imprime `almacen-don-jose` y `setup_logging()` imprime `/home/pos/.local/share/almacen-don-jose/pos.log`;
    - en una copia de `/srv/pos` con `APP_INSTANCE=almacen-don-jose` en `.env.instance`, `config -q` es válido y sin `.env.instance` falla con un mensaje claro;
    - `up -d` crea los volúmenes `almacen-don-jose_db_data` y `almacen-don-jose_avatars` y los contenedores `almacen-don-jose-*`; `migrate` termina con código 0, `/api/auth/device` responde 200 y no hay puertos publicados;
    - `git check-ignore deploy/backend.env` lo confirma.

- [x] **T5 [INFRA]** Crear `deploy/nginx/templates/00-http.conf.template` y `10-https.conf.template.disabled`, y agregar los servicios `nginx` y `certbot` a `compose.yml`:
  - plantilla HTTP: desafío ACME y 301 a https;
  - plantilla HTTPS: TLS «intermediate», HSTS, `client_max_body_size 20m`, cabeceras `X-Forwarded-*`, `resolver 127.0.0.11` y `proxy_pass` con variable;
  - `nginx` publica los puertos 80 y 443;
  - `certbot` va en el perfil `tools`;
  - volúmenes `letsencrypt` y `certbot_webroot`.
  - RF: RF-1, RF-2, RF-23
  - Hecho cuando:
    - `docker compose config` es válido;
    - `docker compose up -d nginx` arranca con la app apagada;
    - `curl -I http://localhost` devuelve 301;
    - con un certificado autofirmado de prueba en el volumen y la plantilla HTTPS activada, `docker compose exec nginx nginx -t` pasa.

- [x] **T6 [INFRA]** Crear `deploy/init-cert.sh` y `deploy/systemd/app-certbot-renew.{service,timer}`:
  - el script se puede volver a correr sin romper nada y acepta `--staging`;
  - el service corre `certbot renew` y recarga nginx, con las mismas opciones de compose que el alias `dc` (incluido `--env-file .env.instance`);
  - el timer corre dos veces por día con `RandomizedDelaySec=1h` y `Persistent=true`.
  - RF: RF-1, RF-3
  - Hecho cuando: `bash -n deploy/init-cert.sh` no da errores, `systemd-analyze verify` sobre las dos unidades no reporta errores de sintaxis y el script sale sin hacer nada si el certificado ya existe (probado con un `fullchain.pem` falso en el volumen).
  - Nota (2026-12-17): regla para T9 y T10: la plantilla HTTPS está activa si y solo si existe el certificado. `init-cert.sh` la aplica la primera vez, y `deploy.sh` tiene que volver a aplicarla en cada copia de `config/<sha>/`. `--staging` usa `certbot --dry-run`, que prueba contra el servidor de pruebas sin guardar ningún certificado; así, la corrida real posterior no encuentra un certificado de prueba y lo emite. Si el certificado existe pero HTTPS no quedó activo, el script solo lo activa.

- [x] **T7 [INFRA]** Crear `deploy/provision.sh`, parte 1. Hace lo siguiente:
  - instala Docker Engine y el plugin de compose desde el repositorio oficial, más `nftables` y `curl`, y habilita `docker.service`;
  - copia `daemon.json`;
  - pone la zona horaria del host;
  - crea un swap de 1 GB con `vm.swappiness=10`;
  - crea los usuarios `operador` y `deploy` (este último fuera del grupo `docker`), con `~deploy/.ssh` en 700 y `authorized_keys` vacío en 600;
  - crea `/srv/pos`, copia la configuración e instala `bin/deploy.sh` con dueño root. `.env.image` y `.env.instance` no los crea: los crea `deploy.sh init` (T9).
  - RF: RF-9, RF-20, RF-22
  - Hecho cuando: `bash -n deploy/provision.sh` no da errores y, leído en el diff, cada paso verifica si ya está hecho antes de hacerlo y el script usa `set -euo pipefail`.
  - Nota (2026-12-17): además de lo pedido, el script:
    - copia las claves SSH de root a `operador` si este no tiene ninguna, para que no quede afuera cuando T8 desactive root;
    - pide la contraseña de `operador` si no tiene (la usa sudo) y bloquea la de `deploy`;
    - crea `/srv/pos/.env` y `backend.env` (600) desde los `.example` solo si no existen;
    - copia `compose.yml`, nginx y mariadb a `/srv/pos` **solo la primera vez**, porque después los actualiza cada despliegue;
    - instala también `bin/init-cert.sh`.
    Se probó en contenedores `debian:12` (dos corridas, idempotente) y `ubuntu:24.04` (repositorio de Docker), con `systemctl` simulado. Timezone y swap no se pudieron probar en contenedor.

- [x] **T8 [INFRA]** Completar `deploy/provision.sh`, parte 2:
  - nftables en la tabla `inet app_filter`, sin `flush ruleset`, con entrada solo a 22, 80 y 443;
  - `sshd` con `PasswordAuthentication no`, `PermitRootLogin no` y `AllowUsers operador deploy`;
  - sudoers: `deploy` solo puede ejecutar `/srv/pos/bin/deploy.sh`;
  - habilita `app-certbot-renew.timer`;
  - corre `apt-get clean`.
  - RF: RF-3, RF-6, RF-7, RF-19
  - Hecho cuando: `bash -n` no da errores, y extrayendo las reglas y el sudoers a archivos temporales, `nft -c -f` y `visudo -cf` los validan. El script no contiene `flush ruleset`.
  - Antes de desactivar root y las contraseñas en `sshd`, verificar que `operador` tenga al menos una clave en `authorized_keys` y contraseña para sudo; si no, abortar sin tocar `sshd` (evita quedar afuera del VPS). Validar con `sshd -t` antes de recargar.
  - Nota (2026-12-17): las reglas, el sudoers y la configuración de SSH quedaron como archivos propios, en lugar de escritos dentro del script: `deploy/nftables/app_filter.nft`, `deploy/sudoers/app-deploy` y `deploy/ssh/10-app.conf`. `provision.sh` los valida antes de instalarlos (`nft -c`, `visudo -cf`, `sshd -t` y `sshd -T`).
    - Se agregó `deploy/systemd/app-firewall.service`, que carga la tabla al bootear. No se usa `nftables.service`, porque su configuración por defecto en Debian vacía todo el ruleset.
    - `app-certbot-renew.service` suma `ConditionPathExists=/srv/pos/.env.instance`: hasta `deploy.sh init`, el temporizador se saltea sin marcar error.
    - Probado en `debian:12` con `NET_ADMIN`:
      - el firewall aplicado dos veces deja una sola tabla, con `policy drop` y entrada a 22, 80 y 443;
      - SSH aborta si `operador` no tiene clave o contraseña, y le gana a un `50-cloud-init.conf` con `PasswordAuthentication yes`;
      - `deploy` puede correr `deploy.sh` como root y se le rechaza `ls /root` y `bash`.

- [x] **T9 [INFRA]** Crear `deploy/deploy.sh` con los subcomandos `init` y `config <sha>`:
  - `init "<nombre>"` (RF-26): normaliza el nombre en bash (`iconv -t ASCII//TRANSLIT`, minúsculas, `sed`; vacío → error), escribe `APP_INSTANCE` en `.env.instance` (si ya existe con otro valor, sale con código 1 y remite a `rename`) y crea `.env.image` vacío si falta. El alias `dc` usa `--env-file .env.image` y compose falla si el archivo no existe; con `APP_IMAGE_TAG` vacío, `compose.yml` usa el tag `sin-version`;
  - todos los subcomandos, salvo `init` y `--help`, salen con código 1 si falta `.env.instance`;
  - `config`: toma el `flock` y corta si `backend.env` define `POS_COMPANY_NAME`;
  - descomprime desde stdin en `/srv/pos/config/<sha>.staged/`;
  - valida con `docker compose -f <staged>/compose.yml config -q` y con `nginx -t` en un contenedor temporal `nginx:stable-alpine` (plantillas nuevas, volumen `letsencrypt` en solo lectura y `APP_DOMAIN`). Si el certificado ya existe, valida con la plantilla HTTPS activada (regla de T6);
  - si las dos validaciones pasan, renombra la carpeta a `config/<sha>/`; si alguna falla, la borra y sale con código 1.
  - RF: RF-24
  - Hecho cuando: `init "Almacén Don José"` escribe `APP_INSTANCE=almacen-don-jose`, y para una lista de nombres de prueba da lo mismo que `company_slug`. Localmente, `tar -cz -C deploy compose.yml nginx mariadb | deploy/deploy.sh config test` deja `config/test/` con los archivos. Una plantilla de nginx con un error de sintaxis sale con código 1, no deja carpeta y no toca la configuración activa.
  - Nota (2026-12-17): `config` suma validaciones de seguridad, porque corre como root con datos que manda GitHub (RF-19):
    - el tar se revisa **antes** de extraerlo: tope de 5 MB, solo archivos y carpetas comunes (rechaza enlaces simbólicos y duros) y solo rutas de una lista permitida (`compose.yml`, `nginx/templates/*` y `mariadb/*.cnf`), así que rechaza `..` y rutas absolutas;
    - el `compose.yml` normalizado no puede pedir `privileged`, `network_mode/pid/ipc/uts/userns_mode: host`, `cap_add`, `devices` ni `security_opt`, ni montar rutas del host fuera de `/srv/pos/nginx` y `/srv/pos/mariadb` (por ejemplo `/` o el socket de Docker);
    - la versión tiene que ser un sha válido.
    Normalización: igual a `company_slug` en 11 nombres en español (acentos, ñ, ü, símbolos). Difiere solo en letras que NFKD no descompone (`Ærø Straße`: bash `aero-strasse`, Python `r-strae`); el primer despliegue detecta esa diferencia (T10). Con certificado, la plantilla HTTPS se valida activa; sin certificado queda `.disabled` y no se evalúa hasta que exista (al activarla, `init-cert.sh` corre `nginx -t` y vuelve atrás si falla).

- [ ] **T10 [INFRA]** Agregar a `deploy/deploy.sh` el subcomando `deploy <sha>`:
  - `flock`;
  - `gunzip | docker load` desde stdin;
  - obtiene de la imagen el nombre normalizado (`company_slug(get_company_name())`) y lo compara con `.env.instance`; si difieren, sale con código 1 antes de parar la app, con el mensaje que remite a `rename` (RF-26);
  - guarda el tag anterior (`PREV`);
  - `stop app`;
  - copia `config/<sha>/` sobre `/srv/pos/`, comparando sumas de verificación para saber qué cambió; si cambió `50-pos.cnf`, reinicia `mariadb` y espera a que esté sana. Regla de T6: la plantilla HTTPS queda activa (`10-https.conf.template`) si existe el certificado, y como `.disabled` si no; el repo siempre la trae como `.disabled`, así que sin esta regla un despliegue apagaría HTTPS;
  - `run --rm migrate` con el tag nuevo. Si falla, vuelve a aplicar `config/<PREV>/`, levanta `PREV` y sale con código 1;
  - escribe `.env.image` y hace `up -d app`;
  - chequeo de salud con `exec -T app python3`, hasta 30 segundos. Si no responde, sale con código 1;
  - si cambiaron las plantillas de nginx, `up -d --force-recreate nginx`; si cambió `compose.yml`, `up -d --remove-orphans`.
  - RF: RF-14, RF-15, RF-16, RF-17, RF-24, RF-26
  - Hecho cuando: localmente, con el compose de T4 y `config/test/` de T9, `docker save pos-app:test | gzip | deploy/deploy.sh deploy test` deja la app sana con el tag `test` en `.env.image`. Un cambio en una plantilla de nginx dentro de `config/test/` termina recreando nginx con la plantilla nueva. Una imagen cuya migración falla a propósito sale con código 1 y la app sigue con el tag anterior. Dos ejecuciones simultáneas no corren en paralelo.

- [ ] **T11 [INFRA]** Agregar a `deploy/deploy.sh`:
  - limpieza de imágenes `pos-app` y de carpetas `config/<sha>/` al terminar `deploy`, conservando las 3 más nuevas, y `docker image prune -f`;
  - `rollback <sha> [--downgrade <rev>]`, que también vuelve a aplicar `config/<sha>/` de esa versión;
  - `rename <sha>` (RF-26): `down` del proyecto viejo sin `-v`, copia de `db_data`, `avatars`, `letsencrypt` y `certbot_webroot` a volúmenes `<nuevo>_*` con `mariadb:10.11` como imagen auxiliar, comparación de cantidad de archivos y tamaño, `.env.instance` nuevo y los pasos de `deploy <sha>` con la imagen ya cargada; si algo falla, borra los volúmenes nuevos, restaura `.env.instance` y levanta el nombre viejo. Los volúmenes viejos no se borran;
  - `status`, que lista además `APP_INSTANCE` y los volúmenes de nombres anteriores;
  - `--help`, con la advertencia de que el downgrade puede perder datos.
  - RF: RF-15, RF-22, RF-24, RF-26
  - Hecho cuando: localmente, después de 4 despliegues con tags distintos quedan 3 imágenes `pos-app` y 3 carpetas `config/`. `rollback <tag-anterior>` deja la app sana con ese tag, y `status` muestra el tag activo y las imágenes disponibles. Con una imagen construida con otro `COMPANY_NAME`, `deploy` sale con código 1 sin parar la app, y `rename <sha>` deja todo con el nombre nuevo, con los datos de la base y los avatares intactos y los volúmenes viejos listados en `status`.

- [ ] **T12 [INFRA]** Crear `.github/workflows/ci.yml` con `on: [push, pull_request]` y dos jobs:
  - **`backend`:** servicio `mariadb:10.11`, Python 3.12, Poetry 1.8.5, `poetry install`, `alembic upgrade head` y `pytest` con `POS_TEST_DB_URL` y `DATABASE_URL`;
  - **`frontend`:** Node 20, `npm ci`, `npm run typecheck`, `npm test` y `npm run build`.
  - RF: RF-10
  - Hecho cuando: el YAML se parsea sin errores (`python3 -c "import yaml,sys; yaml.safe_load(open(sys.argv[1]))" .github/workflows/ci.yml`) y los jobs se llaman exactamente `backend` y `frontend`, los nombres que usa el ruleset de T21. La prueba real en GitHub es T20.

- [ ] **T13 [INFRA]** Agregar a `ci.yml` el job `deploy`:
  - `needs: [backend, frontend]` e `if: github.event_name == 'push' && github.ref == 'refs/heads/main'`;
  - `environment: production` con la URL del dominio;
  - `concurrency` sin cancelar;
  - pasos:
    1. corta si `vars.COMPANY_NAME` está vacía y corre `docker build --build-arg COMPANY_NAME=...`;
    2. configura SSH con `VPS_SSH_KEY` y `VPS_KNOWN_HOSTS`;
    3. `tar -cz -C deploy compose.yml nginx mariadb | ssh deploy@VPS sudo /srv/pos/bin/deploy.sh config <sha>`;
    4. `docker save | gzip | ssh deploy@VPS sudo /srv/pos/bin/deploy.sh deploy <sha>`;
    5. `curl -fsS` a `/` y a `/api/auth/device` del dominio.
  - RF: RF-13, RF-16, RF-17, RF-18, RF-19, RF-24, RF-26
  - Hecho cuando: el YAML se parsea sin errores, ningún secreto aparece escrito en el archivo (solo `${{ secrets.* }}`) y la clave SSH se escribe en un archivo temporal con permisos 600 sin imprimirse en el log.

- [ ] **T14 [INFRA]** Escribir `deploy/README.md` (runbook), parte 1:
  1. VPS, dominio y DNS.
  2. `provision.sh`.
  3. `.env` y `backend.env` con secretos **nuevos** (`SECRET_KEY` generada, contraseñas nuevas, `PUBLIC_BASE_URL` https, `COOKIE_SECURE=true` y `DATABASE_URL` con el host `mariadb`), y `deploy.sh init "<COMPANY_NAME>"` con el mismo texto que la variable de GitHub.
  4. Callback en Google Cloud.
  5. `init-cert.sh` (primero con `--staging`).
  6. Clave de despliegue: generarla en la máquina del operador (`ssh-keygen -t ed25519`), cargar la pública en `~deploy/.ssh/authorized_keys` del VPS con la opción `restrict`, y la privada como secreto `VPS_SSH_KEY`.
  7. Entorno, secretos, variables y ruleset en GitHub.
  8. Primer despliegue.
  9. Cambio del PIN de `Administrador`.
  - RF: RF-8, RF-19 (y RNF Documentación)
  - Hecho cuando: los 9 pasos tienen sus comandos exactos y su verificación, no hay ningún secreto real y el alias `dc` está definido al principio.

- [ ] **T15 [INFRA]** Escribir `deploy/README.md`, parte 2:
  - vuelta atrás, con y sin migración, y la advertencia de pérdida de datos;
  - qué hacer si un contenedor no vuelve solo;
  - qué hacer si falla un despliegue en horario de atención;
  - chequeo de certificados (`certbot certificates`, `systemctl list-timers`);
  - disco, memoria e imágenes (`df -h`, `free -h`, `docker system df`);
  - qué se sincroniza solo con cada despliegue (`compose.yml`, plantillas de nginx, `50-pos.cnf`) y qué requiere volver a correr `provision.sh` (`deploy.sh`, `daemon.json`, temporizadores, firewall, SSH);
  - cambio de nombre del cliente: editar `COMPANY_NAME`, desplegar, correr `deploy.sh rename <sha>`, volver a correr el job y borrar los volúmenes viejos después de verificar.
  - RF: RF-3, RF-15, RF-21, RF-22, RF-24, RF-26
  - Hecho cuando: cada procedimiento tiene sus comandos y su verificación, y la vuelta atrás remite a `deploy.sh rollback` de T11.

- [ ] **T16 [INFRA]** Documentación del repositorio:
  - en `docs/README.md`, agregar `deploy/` al mapa y `[INFRA]` a los prompts por fase;
  - en `README.md` de la raíz, una línea que remita a `deploy/README.md` para producción.
  - RF: — (RNF Documentación)
  - Hecho cuando: los enlaces apuntan a archivos que existen y `git diff` solo muestra esos cambios.

- [ ] **T16a [FE]** Quitar el nombre fijo «Trade Manager POS» del frontend y usar `appConfig.companyName` (`frontend/src/app/config.ts`, que sale de `VITE_COMPANY_NAME` y, en la imagen, de `COMPANY_NAME`):
  - `src/features/auth/components/DeviceLoginView.tsx` y `src/features/auth/components/LoginView.tsx`: el título de la marca muestra `appConfig.companyName`;
  - `index.html`: un `<title>` genérico (`POS`) y, al arrancar (`src/main.tsx`), `document.title = appConfig.companyName`.
  - RF: RF-26
  - Hecho cuando: `npm run typecheck`, `npm test` y `npm run build` en verde; `grep -rn "Trade Manager" frontend --exclude-dir=node_modules --exclude-dir=dist` no encuentra nada; con `VITE_COMPANY_NAME="Almacén Don José" npm run build`, el bundle contiene el nombre; y en la imagen construida con `COMPANY_NAME="Almacén Don José"`, el header, las dos pantallas de login y la pestaña del navegador muestran ese nombre.

## Fase B — Configuración (usuario)

- [ ] **T17 [INFRA]** Contratar el VPS (Debian o Ubuntu) y el dominio en DonWeb. Crear el registro A del dominio apuntando a la IP del VPS y cargar la clave SSH del operador.
  - RF: RF-1 (requisito previo)
  - Hecho cuando: `dig +short <dominio>` devuelve la IP del VPS y `ssh root@<dominio>` (o el usuario inicial que da DonWeb) entra con la clave del operador. El usuario `operador` lo crea `provision.sh` en T18, con las claves de root.

- [ ] **T18 [INFRA]** Copiar `deploy/` al VPS y correr `provision.sh` como root.
  - RF: RF-6, RF-7, RF-9, RF-20
  - Hecho cuando:
    - `docker compose version` responde;
    - `systemctl is-enabled docker` devuelve `enabled`;
    - `timedatectl` muestra `America/Argentina/Buenos_Aires` y `swapon --show` lista 1 GB;
    - `nft list table inet app_filter` existe;
    - `ssh operador@<dominio>` entra con clave y `sudo -v` pide su contraseña;
    - `ssh root@<dominio>` y el login con contraseña son rechazados.

- [ ] **T19 [INFRA]** Completar `/srv/pos/.env` y `/srv/pos/backend.env` (permisos 600) siguiendo el paso 3 del runbook, y registrar el callback en Google Cloud. Después:
  - `sudo /srv/pos/bin/deploy.sh init "<COMPANY_NAME>"`;
  - `dc up -d mariadb nginx`;
  - `init-cert.sh --staging`, y si sale bien, `init-cert.sh` sin `--staging`.
  - RF: RF-1, RF-5, RF-8, RF-23
  - Hecho cuando:
    - `stat` muestra los dos archivos en 600;
    - la `SECRET_KEY` es distinta de la de desarrollo;
    - `PUBLIC_BASE_URL` empieza con `https://`;
    - `curl -I https://<dominio>` muestra un certificado válido de Let's Encrypt (502 es esperable: la app todavía no está desplegada);
    - el callback aparece en la consola de Google.

- [ ] **T20 [INFRA]** En GitHub:
  - generar la clave de despliegue y cargar la pública en `~deploy/.ssh/authorized_keys` del VPS con `restrict`, siguiendo el paso 6 del runbook;
  - crear el entorno `production`, limitado a `main`;
  - cargar los secretos `VPS_HOST`, `VPS_SSH_KEY` (la privada de esa clave) y `VPS_KNOWN_HOSTS` (`ssh-keyscan <dominio>`);
  - cargar las variables `APP_DOMAIN` y `COMPANY_NAME` (el mismo texto usado en `deploy.sh init`);
  - pushear una rama con los cambios de la fase A (push que dispara el usuario).
  - RF: RF-10, RF-19
  - Hecho cuando: `ssh -i <clave> deploy@<dominio> sudo /srv/pos/bin/deploy.sh status` responde, `ssh -i <clave> deploy@<dominio> sudo ls /root` es rechazado, `backend` y `frontend` quedan en verde en esa rama, `deploy` aparece omitido y los secretos se ven en el entorno sin su valor.

- [ ] **T21 [INFRA]** Crear el ruleset de `main`:
  - PR obligatorio con `backend` y `frontend` en verde;
  - 0 aprobaciones;
  - bloquea push directo y force push;
  - sin bypass para administradores.
  - RF: RF-11, RF-12
  - Hecho cuando: `git push origin main` con un commit local es rechazado y el PR de T20 muestra los dos checks como obligatorios.

## Fase C — Primer despliegue y verificación

- [ ] **T22 [INFRA]** Mergear el PR de T20. Es el primer despliegue automático.
  - RF: RF-1, RF-2, RF-13, RF-14, RF-16, RF-18
  - Hecho cuando:
    - el job `deploy` queda en verde sin intervención;
    - «Deployments» muestra el commit en `production`;
    - `curl -I https://<dominio>` devuelve 200;
    - `curl -I http://<dominio>` devuelve 301 a https;
    - `dc run --rm migrate alembic current` muestra el head;
    - el VPS no tiene Node ni código fuente: solo imágenes.

- [ ] **T23 [FE]** Desde una caja: cambiar el PIN de `Administrador` y hacer el recorrido manual (autorizar el equipo con Google, entrar con PIN, vender, revisar la hora de la venta, cerrar caja y recargar la página).
  - RF: RF-4, RF-5, RF-8, RF-9
  - Hecho cuando:
    - el recorrido se completa en el dominio, y la SPA y `/api` se sirven desde el mismo origen;
    - el PIN `1234` es rechazado;
    - la venta muestra la hora de Argentina;
    - las cookies `pos_device` y `pos_session` tienen `Secure` y `HttpOnly`.

- [ ] **T24 [INFRA]** Probar la CI con un PR que rompe un test a propósito.
  - RF: RF-10, RF-11
  - Hecho cuando: el PR queda en rojo y no se puede mergear, y al revertir el cambio queda en verde. Después se cierra sin mergear.

- [ ] **T25 [INFRA]** Probar el despliegue en estas situaciones:
  - dos merges triviales seguidos: el segundo despliegue espera al primero (RF-17);
  - un despliegue que falla a propósito: el job queda en rojo y se recupera con `deploy.sh rollback` siguiendo el runbook (RF-15);
  - con 4 despliegues hechos, quedan 3 imágenes `pos-app` (RF-22);
  - un merge que solo cambia una plantilla de nginx (por ejemplo, una cabecera) llega al VPS y la cabecera aparece en `curl -I` (RF-24);
  - un PR con una plantilla de nginx rota, mergeado a propósito: el job queda en rojo en el paso `config` y el sitio sigue respondiendo con la configuración anterior (RF-24);
  - cambio de `COMPANY_NAME` en GitHub: el job queda en rojo sin cortar el sitio; `deploy.sh rename <sha>` deja header, `/api/docs`, logs, contenedores y volúmenes con el nombre nuevo, con las ventas intactas, y al volver a correr el job queda en verde (RF-26).
  - RF: RF-15, RF-17, RF-22, RF-24, RF-26
  - Hecho cuando: se cumplen las seis situaciones y `deploy.sh status` muestra el tag correcto.

- [ ] **T26 [INFRA]** Probar operación, seguridad y persistencia:
  - `reboot`: la app vuelve sola (RF-20);
  - el proceso de la app termina (`dc exec app sh -c 'kill 1'`): vuelve sola (RF-21). `docker kill` no sirve para esta prueba, porque Docker lo toma como parada manual;
  - `nmap <dominio>` desde afuera: solo 22, 80 y 443 (RF-6);
  - SSH con contraseña o como root: rechazado (RF-7);
  - `dc down` y `dc up -d`: se conservan las ventas, los avatares y el certificado (RF-23);
  - `dc run --rm certbot renew --dry-run`: en verde (RF-3).
  - RF: RF-3, RF-6, RF-7, RF-20, RF-21, RF-23
  - Hecho cuando: las seis comprobaciones dan el resultado esperado y quedan anotadas.

- [ ] **T27 [INFRA]** Validación final (fase 6):
  - tabla RF → tarea → verificación → resultado;
  - `poetry run pytest`, `npm run typecheck`, `npm run build` y `npm test` en verde;
  - revisión de los criterios de finalización de la spec;
  - actualizar el estado en `docs/README.md`.
  - RF: todos
  - Hecho cuando: los 26 RF tienen resultado «cumple» y la fila de la spec en `docs/README.md` dice «Implementada».

## Comprobación de cobertura

| RF | Tareas |
|---|---|
| RF-1 | T5, T6, T17, T19, T22 |
| RF-2 | T5, T22 |
| RF-3 | T6, T8, T15, T26 |
| RF-4 | T23 |
| RF-5 | T1, T19, T23 |
| RF-6 | T3, T4, T8, T18, T26 |
| RF-7 | T8, T18, T26 |
| RF-8 | T14, T19, T23 |
| RF-9 | T2, T4, T7, T18, T23 |
| RF-10 | T12, T20, T24 |
| RF-11 | T21, T24 |
| RF-12 | T21 |
| RF-13 | T13, T22 |
| RF-14 | T4, T10, T22 |
| RF-15 | T10, T11, T15, T25 |
| RF-16 | T10, T13, T22 |
| RF-17 | T10, T13, T25 |
| RF-18 | T2, T13, T22 |
| RF-19 | T8, T13, T14, T20 |
| RF-20 | T4, T7, T18, T26 |
| RF-21 | T4, T15, T26 |
| RF-22 | T3, T7, T11, T15, T25 |
| RF-23 | T4, T5, T19, T26 |
| RF-24 | T9, T10, T11, T13, T15, T25 |
| RF-25 | T2a, T2b, T4a |
| RF-26 | T4a, T6, T9, T10, T11, T13, T15, T16a, T19, T20, T25 |

Los 26 RF de la spec (RF-1 a RF-26) aparecen en al menos una tarea, además de T27.
