# Tareas 001 — Despliegue en VPS DonWeb con CI/CD de GitHub

Spec: [`spec.md`](spec.md) · Plan: [`plan.md`](plan.md)

Cada tarea dura menos de 30 minutos. Están ordenadas por dependencia: una tarea solo usa lo que dejaron hechas las anteriores. Se trabaja una por vez y se para al terminarla.

| Fase | Tareas | Quién | Qué |
|---|---|---|---|
| A — Repositorio | T1–T16 (incluye T2a, T2b, T4a, T16a, la ruta base T16b–T16e, T16f, T16g, T16h y T16i) | El agente | Archivos del repositorio. El backend va primero (constitución §4). |
| B — Configuración | T17–T21 | El usuario, con el runbook | DonWeb, el VPS y GitHub. El agente no tiene acceso al VPS ni a la configuración de GitHub. |
| C — Verificación | T22–T27 | El usuario, con el agente | Primer despliegue y verificación de los RF sobre el servidor. |

Ningún commit ni `git push` sin pedido explícito. Los pasos que requieren push los dispara el usuario.

## Antes de empezar

Estas dudas bloquean algunas tareas:

- [x] Confirmar que las imágenes base (`python`, `node`, `mariadb`, `nginx`, `certbot`), el repositorio oficial de Docker y las acciones oficiales de GitHub no cuentan como «dependencias nuevas». Bloquea **T2**, **T4**, **T5**, **T7** y **T12**. Aprobado por el usuario el 2026-12-17.
- [x] Definir el email para Let's Encrypt (`CERTBOT_EMAIL`). Bloquea **T19**. Resuelto el 2026-12-17: lo carga el usuario en `/srv/mi-comercio/.env` en T19; no va en el repositorio.
- [x] Elegir el dominio (única duda abierta de la spec). Bloquea **T17**. Resuelto el 2026-12-17: el nombre de host del VPS, `vps-6785810-x.dattaweb.com`, con la ruta base `/mi-comercio` (RF-27 a RF-29, tareas T16b a T16e).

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
  - Hecho cuando: `docker build -t mi-comercio:test .` termina sin errores. Con `docker run --rm mi-comercio:test`:
    - `date +%z` imprime `-0300`;
    - `id -un` imprime `pos`;
    - `ls /app/frontend/dist/index.html` existe.

    `docker image ls mi-comercio:test` muestra menos de 400 MB.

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
  - Hecho cuando: con `docker build --build-arg VITE_COMPANY_NAME="Almacén Don José" -t mi-comercio:test .`, `docker run --rm mi-comercio:test python3 -c "from infrastructure.web.logging_config import setup_logging; print(setup_logging())"` imprime `/home/pos/.local/share/almacen-don-jose/pos.log`, y con `-e POS_COMPANY_NAME=Otro` imprime `/home/pos/.local/share/otro/pos.log`. Sin el build arg, la ruta es `/home/pos/.local/share/pos/pos.log`.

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
    - con `docker build --build-arg COMPANY_NAME="Almacén Don José" -t mi-comercio:test .`, el bundle contiene el nombre y, en la imagen, `company_slug(get_company_name())` imprime `almacen-don-jose` y `setup_logging()` imprime `/home/pos/.local/share/almacen-don-jose/pos.log`;
    - en una copia de `/srv/mi-comercio` con `APP_INSTANCE=almacen-don-jose` en `.env.instance`, `config -q` es válido y sin `.env.instance` falla con un mensaje claro;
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
  - crea `/srv/mi-comercio`, copia la configuración e instala `bin/deploy.sh` con dueño root. `.env.image` y `.env.instance` no los crea: los crea `deploy.sh init` (T9).
  - RF: RF-9, RF-20, RF-22
  - Hecho cuando: `bash -n deploy/provision.sh` no da errores y, leído en el diff, cada paso verifica si ya está hecho antes de hacerlo y el script usa `set -euo pipefail`.
  - Nota (2026-12-17): además de lo pedido, el script:
    - copia las claves SSH de root a `operador` si este no tiene ninguna, para que no quede afuera cuando T8 desactive root;
    - pide la contraseña de `operador` si no tiene (la usa sudo) y bloquea la de `deploy`;
    - crea `/srv/mi-comercio/.env` y `backend.env` (600) desde los `.example` solo si no existen;
    - copia `compose.yml`, nginx y mariadb a `/srv/mi-comercio` **solo la primera vez**, porque después los actualiza cada despliegue;
    - instala también `bin/init-cert.sh`.
    Se probó en contenedores `debian:12` (dos corridas, idempotente) y `ubuntu:24.04` (repositorio de Docker), con `systemctl` simulado. Timezone y swap no se pudieron probar en contenedor.

- [x] **T8 [INFRA]** Completar `deploy/provision.sh`, parte 2:
  - nftables en la tabla `inet app_filter`, sin `flush ruleset`, con entrada solo a 22, 80 y 443;
  - `sshd` con `PasswordAuthentication no`, `PermitRootLogin no` y `AllowUsers operador deploy`;
  - sudoers: `deploy` solo puede ejecutar `/srv/mi-comercio/bin/deploy.sh`;
  - habilita `app-certbot-renew.timer`;
  - corre `apt-get clean`.
  - RF: RF-3, RF-6, RF-7, RF-19
  - Hecho cuando: `bash -n` no da errores, y extrayendo las reglas y el sudoers a archivos temporales, `nft -c -f` y `visudo -cf` los validan. El script no contiene `flush ruleset`.
  - Antes de desactivar root y las contraseñas en `sshd`, verificar que `operador` tenga al menos una clave en `authorized_keys` y contraseña para sudo; si no, abortar sin tocar `sshd` (evita quedar afuera del VPS). Validar con `sshd -t` antes de recargar.
  - Nota (2026-12-17): las reglas, el sudoers y la configuración de SSH quedaron como archivos propios, en lugar de escritos dentro del script: `deploy/nftables/app_filter.nft`, `deploy/sudoers/app-deploy` y `deploy/ssh/10-app.conf`. `provision.sh` los valida antes de instalarlos (`nft -c`, `visudo -cf`, `sshd -t` y `sshd -T`).
    - Se agregó `deploy/systemd/app-firewall.service`, que carga la tabla al bootear. No se usa `nftables.service`, porque su configuración por defecto en Debian vacía todo el ruleset.
    - `app-certbot-renew.service` suma `ConditionPathExists=/srv/mi-comercio/.env.instance`: hasta `deploy.sh init`, el temporizador se saltea sin marcar error.
    - Probado en `debian:12` con `NET_ADMIN`:
      - el firewall aplicado dos veces deja una sola tabla, con `policy drop` y entrada a 22, 80 y 443;
      - SSH aborta si `operador` no tiene clave o contraseña, y le gana a un `50-cloud-init.conf` con `PasswordAuthentication yes`;
      - `deploy` puede correr `deploy.sh` como root y se le rechaza `ls /root` y `bash`.

- [x] **T9 [INFRA]** Crear `deploy/deploy.sh` con los subcomandos `init` y `config <sha>`:
  - `init "<nombre>"` (RF-26): normaliza el nombre en bash (`iconv -t ASCII//TRANSLIT`, minúsculas, `sed`; vacío → error), escribe `APP_INSTANCE` en `.env.instance` (si ya existe con otro valor, sale con código 1 y remite a `rename`) y crea `.env.image` vacío si falta. El alias `dc` usa `--env-file .env.image` y compose falla si el archivo no existe; con `APP_IMAGE_TAG` vacío, `compose.yml` usa el tag `sin-version`;
  - todos los subcomandos, salvo `init` y `--help`, salen con código 1 si falta `.env.instance`;
  - `config`: toma el `flock` y corta si `backend.env` define `POS_COMPANY_NAME`;
  - descomprime desde stdin en `/srv/mi-comercio/config/<sha>.staged/`;
  - valida con `docker compose -f <staged>/compose.yml config -q` y con `nginx -t` en un contenedor temporal `nginx:stable-alpine` (plantillas nuevas, volumen `letsencrypt` en solo lectura y `APP_DOMAIN`). Si el certificado ya existe, valida con la plantilla HTTPS activada (regla de T6);
  - si las dos validaciones pasan, renombra la carpeta a `config/<sha>/`; si alguna falla, la borra y sale con código 1.
  - RF: RF-24
  - Hecho cuando: `init "Almacén Don José"` escribe `APP_INSTANCE=almacen-don-jose`, y para una lista de nombres de prueba da lo mismo que `company_slug`. Localmente, `tar -cz -C deploy compose.yml nginx mariadb | deploy/deploy.sh config test` deja `config/test/` con los archivos. Una plantilla de nginx con un error de sintaxis sale con código 1, no deja carpeta y no toca la configuración activa.
  - Nota (2026-12-17): `config` suma validaciones de seguridad, porque corre como root con datos que manda GitHub (RF-19):
    - el tar se revisa **antes** de extraerlo: tope de 5 MB, solo archivos y carpetas comunes (rechaza enlaces simbólicos y duros) y solo rutas de una lista permitida (`compose.yml`, `nginx/templates/*` y `mariadb/*.cnf`), así que rechaza `..` y rutas absolutas;
    - el `compose.yml` normalizado no puede pedir `privileged`, `network_mode/pid/ipc/uts/userns_mode: host`, `cap_add`, `devices` ni `security_opt`, ni montar rutas del host fuera de `/srv/mi-comercio/nginx` y `/srv/mi-comercio/mariadb` (por ejemplo `/` o el socket de Docker);
    - la versión tiene que ser un sha válido.
    Normalización: igual a `company_slug` en 11 nombres en español (acentos, ñ, ü, símbolos). Difiere solo en letras que NFKD no descompone (`Ærø Straße`: bash `aero-strasse`, Python `r-strae`); el primer despliegue detecta esa diferencia (T10). Con certificado, la plantilla HTTPS se valida activa; sin certificado queda `.disabled` y no se evalúa hasta que exista (al activarla, `init-cert.sh` corre `nginx -t` y vuelve atrás si falla).

- [x] **T10 [INFRA]** Agregar a `deploy/deploy.sh` el subcomando `deploy <sha>`:
  - `flock`;
  - `gunzip | docker load` desde stdin;
  - obtiene de la imagen el nombre normalizado (`company_slug(get_company_name())`) y lo compara con `.env.instance`; si difieren, sale con código 1 antes de parar la app, con el mensaje que remite a `rename` (RF-26);
  - guarda el tag anterior (`PREV`);
  - `stop app`;
  - copia `config/<sha>/` sobre `/srv/mi-comercio/`, comparando sumas de verificación para saber qué cambió; si cambió `50-pos.cnf`, reinicia `mariadb` y espera a que esté sana. Regla de T6: la plantilla HTTPS queda activa (`10-https.conf.template`) si existe el certificado, y como `.disabled` si no; el repo siempre la trae como `.disabled`, así que sin esta regla un despliegue apagaría HTTPS;
  - `run --rm migrate` con el tag nuevo. Si falla, vuelve a aplicar `config/<PREV>/`, levanta `PREV` y sale con código 1;
  - escribe `.env.image` y hace `up -d app`;
  - chequeo de salud con `exec -T app python3`, hasta 30 segundos. Si no responde, sale con código 1;
  - si cambiaron las plantillas de nginx, `up -d --force-recreate nginx`; si cambió `compose.yml`, `up -d --remove-orphans`.
  - RF: RF-14, RF-15, RF-16, RF-17, RF-24, RF-26
  - Hecho cuando: localmente, con el compose de T4 y `config/test/` de T9, `docker save mi-comercio:test | gzip | deploy/deploy.sh deploy test` deja la app sana con el tag `test` en `.env.image`. Un cambio en una plantilla de nginx dentro de `config/test/` termina recreando nginx con la plantilla nueva. Una imagen cuya migración falla a propósito sale con código 1 y la app sigue con el tag anterior. Dos ejecuciones simultáneas no corren en paralelo.
  - Nota (2026-12-17): antes de `docker load`, la imagen se guarda en disco (tope de 2 GB) y se revisa que `manifest.json` e `index.json` traigan **solo** el tag `mi-comercio:<sha>`. `docker load` pisa cualquier tag que venga en el archivo, y una imagen llamada `nginx:stable-alpine` o `mariadb:10.11` reemplazaría a las oficiales.
    - Como `50-pos.cnf` se monta como archivo suelto, MariaDB se recrea (`up -d --wait --force-recreate`) en lugar de `restart`.
    - nginx queda siempre levantado al final, porque en el primer despliegue puede no estar corriendo.
    - La limpieza de imágenes y carpetas `config/` queda para T11.
    - Probado localmente con `APP_DIR` en el scratchpad:
      - primer despliegue sano en 25 s, con `APP_IMAGE_TAG=test` y redirección 301 en el puerto 80;
      - un cambio de plantilla y de `50-pos.cnf` recrea nginx (aparece la cabecera nueva) y MariaDB (`max_connections` 41); un despliegue sin cambios no recrea nada;
      - un cambio en `compose.yml` recrea el servicio afectado;
      - una migración que falla sale con código 1, vuelve a `config/test2/` y la app sigue con `test2` (alembic en `0008_user_avatar`);
      - con otro nombre de comercio sale con código 1, remite a `rename` y no toca la app;
      - se rechazan: un tag distinto del sha, una imagen que además trae `nginx:stable-alpine`, stdin vacío, datos que no son una imagen y la falta de `config/<sha>`;
      - dos despliegues simultáneos: el segundo espera y empieza cuando termina el primero.

- [x] **T11 [INFRA]** Agregar a `deploy/deploy.sh`:
  - limpieza de imágenes `mi-comercio` y de carpetas `config/<sha>/` al terminar `deploy`, conservando las 3 más nuevas, y `docker image prune -f`;
  - `rollback <sha> [--downgrade <rev>]`, que también vuelve a aplicar `config/<sha>/` de esa versión;
  - `rename <sha>` (RF-26): `down` del proyecto viejo sin `-v`, copia de `db_data`, `avatars`, `letsencrypt` y `certbot_webroot` a volúmenes `<nuevo>_*` con `mariadb:10.11` como imagen auxiliar, comparación de cantidad de archivos y tamaño, `.env.instance` nuevo y los pasos de `deploy <sha>` con la imagen ya cargada; si algo falla, borra los volúmenes nuevos, restaura `.env.instance` y levanta el nombre viejo. Los volúmenes viejos no se borran;
  - `status`, que lista además `APP_INSTANCE` y los volúmenes de nombres anteriores;
  - `--help`, con la advertencia de que el downgrade puede perder datos.
  - RF: RF-15, RF-22, RF-24, RF-26
  - Hecho cuando: localmente, después de 4 despliegues con tags distintos quedan 3 imágenes `mi-comercio` y 3 carpetas `config/`. `rollback <tag-anterior>` deja la app sana con ese tag, y `status` muestra el tag activo y las imágenes disponibles. Con una imagen construida con otro `COMPANY_NAME`, `deploy` sale con código 1 sin parar la app, y `rename <sha>` deja todo con el nombre nuevo, con los datos de la base y los avatares intactos y los volúmenes viejos listados en `status`.
  - Nota (2026-12-17): las 3 versiones que se conservan son las 3 últimas cuya configuración llegó (`config/<sha>`), más la activa. No se ordena por fecha de construcción de la imagen, porque un build que solo cambia etiquetas, o un build reproducible, la repite.
    - `deploy`, `rollback` y `rename` comparten los pasos desde la imagen cargada (`activate_version`). Si la migración falla, `rollback` también vuelve a la versión que estaba.
    - Con terminal, `rollback --downgrade` y `rename` piden escribir `si`; sin terminal siguen, y la advertencia está en `--help`.
    - `rename` no pisa volúmenes `<nuevo>_*` que ya existan, y crea los nuevos con las etiquetas de compose.
    - Probado localmente:
      - 4 despliegues dejan 3 imágenes y 3 carpetas `config/`;
      - `rollback v3` queda sano con `v3`;
      - con `v5`, que agrega una columna, `rollback v4` sin `--downgrade` falla y vuelve a `v5`, y con `--downgrade 0008_user_avatar` baja la base y queda en `v4`;
      - con otro `COMPANY_NAME`, `deploy` sale con código 1 sin reiniciar la app;
      - `rename` copia los 4 volúmenes (cantidad de entradas y bytes iguales), conserva una tabla y un avatar de control, deja contenedores, volúmenes y logs con `kiosco-nuevo`, y `status` lista los volúmenes viejos;
      - un `rename` cuya migración falla borra los volúmenes nuevos, restaura `.env.instance` y levanta el nombre anterior;
      - se rechazan un `rename` hacia volúmenes existentes y otro con el mismo nombre, y responder `no` a la confirmación no toca nada.

- [x] **T12 [INFRA]** Crear `.github/workflows/ci.yml` con `on: [push, pull_request]` y dos jobs:
  - **`backend`:** servicio `mariadb:10.11`, Python 3.12, Poetry 1.8.5, `poetry install`, `alembic upgrade head` y `pytest` con `POS_TEST_DB_URL` y `DATABASE_URL`;
  - **`frontend`:** Node 20, `npm ci`, `npm run typecheck`, `npm test` y `npm run build`.
  - RF: RF-10
  - Hecho cuando: el YAML se parsea sin errores (`python3 -c "import yaml,sys; yaml.safe_load(open(sys.argv[1]))" .github/workflows/ci.yml`) y los jobs se llaman exactamente `backend` y `frontend`, los nombres que usa el ruleset de T21. La prueba real en GitHub es T20.
  - Nota (2026-12-17): acciones oficiales en su versión mayor vigente: `checkout@v7`, `setup-python@v7`, `setup-node@v7` y `cache@v6`.
    - `permissions: contents: read`.
    - Sin `concurrency` a nivel de workflow, para no cancelar un despliegue (T13).
    - El entorno virtual de Poetry va en `backend/.venv`, cacheado por `poetry.lock`.
    - Simulado en contenedores limpios (copia sin `.env`, `.venv` ni `node_modules`):
      - `backend`: `python:3.12-slim`, Poetry 1.8.5 y `mariadb:10.11` con las mismas credenciales; migraciones hasta `0008_user_avatar` y 40 tests en verde;
      - `frontend`: `node:20-alpine`; typecheck, 3 tests y build en verde.

- [x] **T13 [INFRA]** Agregar a `ci.yml` el job `deploy`:
  - `needs: [backend, frontend]` e `if: github.event_name == 'push' && github.ref == 'refs/heads/main'`;
  - `environment: production` con la URL del dominio;
  - `concurrency` sin cancelar;
  - pasos:
    1. corta si `vars.COMPANY_NAME` está vacía y corre `docker build --build-arg COMPANY_NAME=...`;
    2. configura SSH con `VPS_SSH_KEY` y `VPS_KNOWN_HOSTS`;
    3. `tar -cz -C deploy compose.yml nginx mariadb | ssh deploy@VPS sudo /srv/mi-comercio/bin/deploy.sh config <sha>`;
    4. `docker save | gzip | ssh deploy@VPS sudo /srv/mi-comercio/bin/deploy.sh deploy <sha>`;
    5. `curl -fsS` a `/` y a `/api/auth/device` del dominio.
  - RF: RF-13, RF-16, RF-17, RF-18, RF-19, RF-24, RF-26
  - Hecho cuando: el YAML se parsea sin errores, ningún secreto aparece escrito en el archivo (solo `${{ secrets.* }}`) y la clave SSH se escribe en un archivo temporal con permisos 600 sin imprimirse en el log.
  - Nota (2026-12-17):
    - `shell: bash` en los tres jobs: así GitHub usa `-eo pipefail`, y un `docker save` que falla no pasa por éxito aunque `ssh` termine bien.
    - Variables y secretos llegan a los scripts por `env`, nunca con expresiones dentro de `run`.
    - Un primer paso corta si falta `COMPANY_NAME`, `APP_DOMAIN`, `VPS_HOST`, `VPS_SSH_KEY` o `VPS_KNOWN_HOSTS`.
    - La clave va a `$RUNNER_TEMP/ssh` (600) con `StrictHostKeyChecking yes` y `BatchMode`, y un paso `if: always()` la borra.
    - `VPS_KNOWN_HOSTS` tiene que generarse con el mismo valor que `VPS_HOST` (`ssh-keyscan <VPS_HOST>`): la huella se busca por ese nombre.
    - Con varios merges seguidos, la `concurrency` de GitHub deja solo el último en espera; como incluye a los anteriores, se despliega igual.
    - Simulado contra un servidor SSH en un contenedor, con el `sudoers` y el drop-in de SSH del repo, la clave con `restrict` y un `deploy.sh` de prueba. Los pasos del YAML se corrieron con `bash -eo pipefail`:
      - `config` y `deploy` llegan como root con el sha, el tar con los archivos esperados y la imagen con el tag `mi-comercio:<sha>`;
      - la clave queda en 600, no aparece en el log y se borra al final;
      - fallan, con el borrado de la clave igual: una huella distinta («Host key verification failed»), un `docker save` que falla y un `deploy.sh` que sale con error;
      - la clave no puede usar sudo para otro comando, abrir una terminal, hacer túneles ni entrar como root.
    - No se probaron la construcción de la imagen (ya probada en T2/T4a) ni el `curl` final, que necesitan GitHub y el dominio (T20 y T22).

- [x] **T14 [INFRA]** Escribir `deploy/README.md` (runbook), parte 1:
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
  - Nota (2026-12-17): cada comando dice dónde se corre ([tu máquina], [VPS] o [VPS, root]). El alias `dc` lleva `sudo`, porque `/srv/mi-comercio` es de root y `operador` no está en el grupo `docker`.
    - Los secretos se generan con `openssl rand -hex`: en hexadecimal, `DB_PASSWORD` entra en `DATABASE_URL` sin escapar, y un Debian mínimo puede no traer `python3`.
    - El paso 2 indica no cerrar la sesión de root hasta probar `operador`, cómo revertir el drop-in de SSH, y copiar `deploy/` a `operador` para volver a correr `provision.sh`.
    - El paso 7 compara la huella de `ssh-keyscan` con la del VPS, exige el mismo valor en `VPS_HOST` y `VPS_KNOWN_HOSTS`, borra la clave privada local, y crea el ruleset después del primer push de la rama (GitHub solo ofrece como obligatorios los checks que ya vio).
    - Probados localmente:
      - las verificaciones de `.env` y `backend.env` dan 0 o vacío con la plantilla y 1 con valores reales;
      - la línea `restrict` de `authorized_keys`;
      - el resto de los comandos sale de los scripts ya probados (T7 a T13).
    - Los textos de las pantallas de Google Cloud y de GitHub (entornos, rulesets) se verifican al hacer T19 a T21.

- [x] **T15 [INFRA]** Escribir `deploy/README.md`, parte 2:
  - vuelta atrás, con y sin migración, y la advertencia de pérdida de datos;
  - qué hacer si un contenedor no vuelve solo;
  - qué hacer si falla un despliegue en horario de atención;
  - chequeo de certificados (`certbot certificates`, `systemctl list-timers`);
  - disco, memoria e imágenes (`df -h`, `free -h`, `docker system df`);
  - qué se sincroniza solo con cada despliegue (`compose.yml`, plantillas de nginx, `50-pos.cnf`) y qué requiere volver a correr `provision.sh` (`deploy.sh`, `daemon.json`, temporizadores, firewall, SSH);
  - cambio de nombre del cliente: editar `COMPANY_NAME`, desplegar, correr `deploy.sh rename <sha>`, volver a correr el job y borrar los volúmenes viejos después de verificar.
  - RF: RF-3, RF-15, RF-21, RF-22, RF-24, RF-26
  - Hecho cuando: cada procedimiento tiene sus comandos y su verificación, y la vuelta atrás remite a `deploy.sh rollback` de T11.
  - Nota (2026-12-17): se sumaron dos secciones:
    - «Migración fallida a mitad de camino» (caso límite de la spec): MariaDB no deshace el DDL; se corrige hacia adelante o a mano antes de `rollback`;
    - una tabla de «qué paso del job falló → en qué estado quedó el sitio → qué hacer».
    - La vuelta atrás con migración muestra cómo leer el head de cada imagen sin base (`docker run --entrypoint alembic mi-comercio:<sha> heads`, probado), y recuerda que el próximo merge vuelve a desplegar `main`.
    - «Disco» advierte no usar `docker system prune --volumes` ni `docker volume prune`.
    - Corrección: Let's Encrypt dejó de mandar mails de vencimiento en 2025, así que `CERTBOT_EMAIL` ya no es una alerta. Se corrigieron el runbook, `deploy/.env.example`, el mensaje de `init-cert.sh` y `plan.md`, y el runbook indica revisar el vencimiento una vez por mes.

- [x] **T16 [INFRA]** Documentación del repositorio:
  - en `docs/README.md`, agregar `deploy/` al mapa y `[INFRA]` a los prompts por fase;
  - en `README.md` de la raíz, una línea que remita a `deploy/README.md` para producción.
  - RF: — (RNF Documentación)
  - Hecho cuando: los enlaces apuntan a archivos que existen y `git diff` solo muestra esos cambios.
  - Nota (2026-12-17): además se actualizó la fila de la spec 001 en «Specs» de `docs/README.md` (decía «0 de 27 hechas»), como pide `AGENTS.md` cuando cambia el estado de una spec. Las rutas nuevas existen. `git diff` de los dos README muestra solo estos cambios.

- [x] **T16a [FE]** Quitar el nombre fijo «Trade Manager POS» del frontend y usar `appConfig.companyName` (`frontend/src/app/config.ts`, que sale de `VITE_COMPANY_NAME` y, en la imagen, de `COMPANY_NAME`):
  - `src/features/auth/components/DeviceLoginView.tsx` y `src/features/auth/components/LoginView.tsx`: el título de la marca muestra `appConfig.companyName`;
  - `index.html`: un `<title>` genérico (`POS`) y, al arrancar (`src/main.tsx`), `document.title = appConfig.companyName`.
  - RF: RF-26
  - Hecho cuando: `npm run typecheck`, `npm test` y `npm run build` en verde; `grep -rn "Trade Manager" frontend --exclude-dir=node_modules --exclude-dir=dist` no encuentra nada; con `VITE_COMPANY_NAME="Almacén Don José" npm run build`, el bundle contiene el nombre; y en la imagen construida con `COMPANY_NAME="Almacén Don José"`, el header, las dos pantallas de login y la pestaña del navegador muestran ese nombre.
  - Nota (2026-12-17):
    - Typecheck, 3 tests y build en verde, y no queda «Trade Manager» en el frontend.
    - Con `VITE_COMPANY_NAME="Almacén Don José"` el bundle contiene el nombre. La imagen construida con `COMPANY_NAME` trae el mismo bundle (mismo hash) y `POS_COMPANY_NAME` con ese valor.
    - Con la app de la imagen y Chrome headless, la pantalla de autorización del equipo y la pestaña (`<title>`) muestran «Almacén Don José» (captura revisada).
    - La pantalla de PIN y el header necesitan un equipo autorizado con Google, así que su verificación visual queda para el recorrido de T23. El header ya usaba `appConfig.companyName`, y la pantalla de PIN tiene el mismo cambio que la de autorización.

- [x] **T16b [BE]** Ruta base en el backend (RF-28), según «Ruta base» del plan:
  - `security.py`: `AuthConfig.base_path`, que sale del path de `PUBLIC_BASE_URL` (sin barra final; `""` si no tiene path). Las cookies `pos_device` y `pos_session` y su borrado usan `path=<base_path>`, o `/` si está vacía;
  - `app.py`: `SessionMiddleware(path=...)` con la misma ruta;
  - `routers/auth.py`: las tres redirecciones del callback de Google van a `<base_path>/`;
  - `schemas.py`: `user_avatar_url` antepone la ruta base. Las llamadas de `routers/auth.py` y `routers/admin.py` la pasan;
  - `main.py`: `root_path=<base_path>` en `uvicorn.run`;
  - `API-CONTRACT.md`: las rutas son relativas a la ruta base del despliegue, y `avatar_url` ya la incluye;
  - test nuevo `tests/unit/infrastructure/test_base_path.py`.
  - RF: RF-28
  - Hecho cuando: `poetry run pytest` en verde, con `test_base_path.py` comprobando lo de la sección «Backend» del plan (base_path con y sin barra y vacía, `Path` de las cookies, redirecciones del callback con y sin error, `avatar_url` y la URL de `openapi.json` en `/api/docs`). Sin ruta base, el comportamiento es idéntico al actual (los tests existentes siguen en verde).
  - Hecho el 2026-12-17:
    - `poetry run pytest`: 62 tests en verde (40 previos y 22 de `test_base_path.py`);
    - `AuthConfig.base_path` y `cookie_path` salen de `base_path_from_url(PUBLIC_BASE_URL)`;
    - `user_avatar_url(user, base_path)` exige la ruta base, que pasan los 10 endpoints que devuelven usuarios (`config.base_path`);
    - la cookie del estado de OAuth también usa `cookie_path`;
    - `main.py` pasa `root_path` a uvicorn. El test arma la app con `TestClient(root_path=…)` y comprueba que las rutas sin prefijo, como las deja nginx, siguen respondiendo;
    - `API-CONTRACT.md` (§1, §2) y `backend/.env.example` documentan la ruta base.

- [x] **T16c [FE]** Rutas relativas en el frontend (RF-29):
  - `vite.config.ts`: `base: './'`;
  - `shared/lib/httpClient.ts`: `BASE_URL = 'api'`;
  - `features/auth/services/authService.ts`: `GOOGLE_LOGIN_URL = 'api/auth/google/login'`;
  - `CategoryImportModal.tsx` y `FormatGuide.tsx`: `./plantilla-*.xlsx`;
  - actualizar los comentarios que hablan de `/api`.
  - RF: RF-4, RF-29
  - Hecho cuando:
    - `npm run typecheck`, `npm test` y `npm run build` en verde;
    - `dist/index.html` referencia `./assets/…`;
    - `grep -rnE "['\"\`]/(api|plantilla)" frontend/src` solo encuentra comentarios;
    - con `npm run dev` y el backend local, la app sigue funcionando en la raíz (login con PIN y una consulta de productos).
  - Hecho el 2026-12-17:
    - `npm run typecheck`, `npm test` (3 tests) y `npm run build` en verde; `dist/index.html` referencia `./assets/…` y el bundle no tiene ninguna ruta `/api` fija;
    - el `grep` solo encuentra comentarios que citan rutas del contrato, que son relativas a la ruta base (`API-CONTRACT.md` §1);
    - con `npm run dev` y el backend local, a través del proxy de Vite: `/api/auth/device` 200, `/api/auth/users` 401 sin equipo, las dos plantillas 200, `/api/auth/google/login` 302 a Google y `/api/docs` sigue pidiendo `/openapi.json`;
    - Chrome headless en `http://localhost:5173/` muestra la pantalla «Ingresar con Google», que solo aparece si `api/auth/device` respondió (un error de red lleva al login con «Reintentar»);
    - no se probó el login con PIN: el equipo de desarrollo no estaba autorizado y autorizarlo requiere Google. Ese recorrido queda para T23 (y se puede repetir en desarrollo desde el navegador).

- [x] **T16d [INFRA]** Ruta base en el servidor (RF-27):
  - `deploy/.env.example`: `APP_BASE_PATH=/mi-comercio`, con su formato;
  - `deploy/compose.yml`: `APP_BASE_PATH` obligatoria para nginx, y `PUBLIC_BASE_URL: https://${APP_DOMAIN}${APP_BASE_PATH}` en el `environment` de `app`;
  - `deploy/backend.env.example`: sin `PUBLIC_BASE_URL`, con una nota de que la arma compose;
  - `deploy/nginx/templates/10-https.conf.template.disabled`: redirecciones de `/` y de la ruta base sin barra, `location ^~ ${APP_BASE_PATH}/` con `rewrite` y `X-Forwarded-Prefix`, y 404 para el resto;
  - `deploy/deploy.sh config`: valida `APP_BASE_PATH` (`^/[a-z0-9][a-z0-9-]*$`), corta si `backend.env` define `PUBLIC_BASE_URL` y pasa `APP_BASE_PATH` al `nginx -t`.
  - RF: RF-27
  - Hecho cuando: en una copia de `/srv/mi-comercio` en el scratchpad, con un certificado autofirmado en el volumen `letsencrypt` y una imagen construida con T16b y T16c, `deploy.sh config` y `deploy`:
    - `https://localhost/` y `https://localhost/mi-comercio` redirigen a `/mi-comercio/`;
    - `/mi-comercio/` sirve la SPA y sus `./assets`;
    - `/mi-comercio/api/auth/device` responde 200;
    - `/mi-comercio/api/docs` carga `/mi-comercio/openapi.json`;
    - `/otra-cosa` responde 404;
    - `deploy.sh config` rechaza una `APP_BASE_PATH` inválida y un `backend.env` con `PUBLIC_BASE_URL`.
  - Hecho el 2026-12-17, con la imagen `mi-comercio:v1` (T16b y T16c) desplegada con `deploy.sh config` y `deploy` en `srv-pos` del scratchpad (29 s):
    - `/` y `/mi-comercio` → 301 a `/mi-comercio/` (conserva `?x=1`); `/mi-comercio/` 200 y sus dos `./assets` 200; `/mi-comercio/api/auth/device` 200; `/mi-comercio/api/auth/users` 401; `/mi-comercio/api/docs` pide `'/mi-comercio/openapi.json'`, que responde 200; `/otra-cosa`, `/api/auth/device`, `/%6Di-comercio/…` y `/mi-comercio-x/` → 404; HSTS también en los 404;
    - nginx usa un `map` sobre `$request_uri` en lugar de `rewrite` (ver plan). Con un servidor de eco detrás de la misma plantilla, la app recibe exactamente la URI sin el prefijo: parámetros, `caf%C3%A9%20con%20leche` y `%2F` intactos. Los segmentos `..` se pasan sin normalizar, igual que el `proxy_pass` anterior;
    - en la app, `PUBLIC_BASE_URL=https://pos.ejemplo.com.ar/mi-comercio` (armada por compose); `/mi-comercio/api/auth/google/login` deja `pos_oauth` con `path=/mi-comercio` y manda a Google el `redirect_uri` `https://pos.ejemplo.com.ar/mi-comercio/api/auth/google/callback`;
    - `deploy.sh config` rechaza `APP_BASE_PATH` vacía, ausente, sin `/`, con barra final, con mayúsculas, espacios, `;`, `.`, `/`, `/-x` y `/mi/comercio`, y un `backend.env` con `PUBLIC_BASE_URL`. `deploy` con una ruta inválida corta antes de tocar la app;
    - cambiar `APP_BASE_PATH` a `/otra-ruta` en `.env` y desplegar la misma versión mueve el sitio (`/` → `/otra-ruta/`, `/mi-comercio/` → 404) sin tocar código: compose recrea nginx y la app porque cambió su entorno (RF-27). Se volvió a `/mi-comercio` y después se bajó todo con `down -v`.

- [x] **T16e [INFRA]** CI y documentación de la ruta base (RF-27):
  - `ci.yml`: `environment.url` con barra final, y «Probar el sitio» con `curl -fsSL` a la raíz, tomando la URL final para probar `api/auth/device`;
  - runbook:
    - convención `<ruta base>`;
    - paso 3: `APP_BASE_PATH`, y `PUBLIC_BASE_URL` fuera de `backend.env`;
    - paso 4: URI de Google con la ruta base;
    - pasos 5, 8 y 9 y «Operación»: URLs con `/mi-comercio/`;
  - `README.md` de la raíz: la URL de producción con la ruta base.
  - RF: RF-16, RF-27
  - Hecho cuando: el YAML se parsea; la simulación de «Probar el sitio» contra la copia local de T16d sigue la redirección y prueba `api/auth/device` bajo la ruta base; y `grep -n "PUBLIC_BASE_URL" deploy/README.md deploy/backend.env.example` solo encuentra la explicación de que la arma compose.
  - Hecho el 2026-12-17:
    - `ci.yml`: `environment.url` con barra final; «Probar el sitio» sigue la redirección de la raíz (solo https), exige que termine en una ruta base con barra final y prueba `<URL final>api/auth/device`. La ruta base no se repite en GitHub;
    - el script del paso, extraído del YAML, contra la copia local de T16d (con un envoltorio de `curl` para el dominio de prueba y el certificado autofirmado): sitio sano → `/mi-comercio/` y `api/auth/device` 200, exit 0; app parada → 502, exit 22; una URL final sin ruta base, sin barra final o de otro host → exit 1 con `::error::`;
    - runbook: convención `<ruta base>`; paso 1 sin DNS (nombre de host del VPS, cupo compartido de Let's Encrypt y cómo pasar a un dominio propio); paso 3 con `APP_BASE_PATH` y sin `PUBLIC_BASE_URL`, con verificaciones probadas en la copia local (`grep` de `APP_BASE_PATH`, `PUBLIC_BASE_URL` ausente y `dc config | grep PUBLIC_BASE_URL`); paso 4 con el callback `https://vps-6785810-x.dattaweb.com/mi-comercio/api/auth/google/callback`; pasos 5, 8 y 9 y «Operación» con URLs bajo la ruta base; sección nueva «Cambiar la ruta base»;
    - `README.md` de la raíz con la URL `https://<dominio>/mi-comercio/`; el índice del runbook en el plan suma «Cambio de la ruta base»;
    - YAML parseado; `PUBLIC_BASE_URL` en `deploy/README.md` y `deploy/backend.env.example` solo aparece para explicar que la arma compose y para verificarlo.

- [x] **T16f [INFRA]** Administración como root con contraseña, por ahora (RF-7, decisión del operador del 2026-12-17; deuda técnica DT-1 en `docs/DEUDA-TECNICA.md`):
  - `provision.sh`: el endurecimiento de SSH y el usuario `operador` pasan a la opción `--ssh-endurecido`. Sin ella, no toca `sshd` ni crea `operador`. `deploy` se crea siempre, con la contraseña bloqueada;
  - `provision.sh` instala `sudo` si falta: lo necesitan el sudoers de `deploy` y `visudo`;
  - runbook: entrar como root (convenciones, pasos 2 y 6, y «Qué se actualiza solo»), cambiar la contraseña de DonWeb en el paso 2 y remitir a DT-1;
  - `docs/README.md`: `DEUDA-TECNICA.md` en el mapa.
  - RF: RF-7, RF-19
  - Hecho cuando: en un contenedor Debian con `sshd` y root con contraseña (sin clave):
    - `provision.sh` termina en 0 sin tocar `sshd_config.d/` ni crear `operador`, y root sigue entrando con su contraseña;
    - una contraseña incorrecta es rechazada;
    - `deploy` no entra con contraseña, entra con su clave `restrict` sin terminal, y solo puede correr `deploy.sh` con sudo;
    - `provision.sh --ssh-endurecido` sin clave en root corta antes de tocar `sshd`, como hasta ahora;
    - `sudo` queda instalado aunque la imagen no lo traiga.
  - Hecho el 2026-12-17, en `debian:12` con `openssh-server` (root con contraseña por `50-cloud-init.conf`, sin clave y sin `sudo`), con `systemctl`, swap, zona horaria, firewall y la instalación de `docker-ce` reemplazados:
    - sin opciones: exit 0, `sudo` instalado, sin `operador`, `deploy` con la contraseña bloqueada (`L`) y el sudoers solo para `deploy.sh`; `sshd_config.d` sin cambios. Una segunda corrida también da 0;
    - root entra con la contraseña correcta y es rechazado con una incorrecta; `deploy` es rechazado con contraseña; con su clave `restrict` corre `sudo deploy.sh status`, otro `sudo` pide contraseña y no abre terminal («PTY allocation request failed»);
    - `--ssh-endurecido` con root sin clave: avisa, corta con exit 1 antes de tocar `sshd` y root sigue entrando. Con clave en root y `operador` con contraseña: instala `10-app.conf`, `operador` entra con clave (grupo `sudo`) y root queda rechazado con contraseña y con clave, como en T8;
    - una opción desconocida corta con error, y `--help` muestra la cabecera;
    - runbook: convenciones con root, paso 1 sin `ssh-copy-id`, paso 2 con `passwd` primero, subida a `/root/deploy` y verificaciones como root; paso 6 y «Qué se actualiza solo» con `root@<dominio>`.

- [x] **T16g [INFRA]** Renombrar la carpeta del servidor de `/srv/pos` a `/srv/mi-comercio` (pedido del operador, 2026-12-17; no cambia la spec: la ruta es del plan):
  - reemplazo en `provision.sh`, `deploy.sh`, `init-cert.sh`, el sudoers de `deploy`, `app-certbot-renew.service`, `ci.yml`, `compose.yml`, los `.env.example`, el runbook, el plan, las tareas y la nota de la spec. No cambian el nombre de la imagen ni el usuario de la base (`pos`);
  - en el VPS, donde ya había corrido `provision.sh` con `/srv/pos`: volver a subir `deploy/`, correr `provision.sh` y borrar `/srv/pos`, que solo tenía plantillas vacías.
  - RF: RF-19, RF-24
  - Hecho cuando: no queda ninguna mención de `/srv/pos`; el sudoers y la CI apuntan a la misma ruta; en un contenedor, `provision.sh` nuevo sobre el anterior reemplaza el sudoers y la unidad, y `deploy` puede correr `sudo /srv/mi-comercio/bin/deploy.sh` (el comando de la CI) pero no la ruta vieja.
  - Hecho el 2026-12-17:
    - 91 reemplazos en 13 archivos; `bash -n` de los tres scripts en verde; ninguna mención restante;
    - en `debian:12` con `sshd`: el `provision.sh` de `294be62` (`/srv/pos`) y después el nuevo terminan en 0. El sudoers pasa a `/srv/mi-comercio/bin/deploy.sh` y la unidad a `WorkingDirectory=/srv/mi-comercio`. Borrar `/srv/pos` y volver a correr también da 0;
    - por SSH con la clave `restrict`, `sudo /srv/mi-comercio/bin/deploy.sh status` corre el script real (que avisa que falta `.env.instance`, como corresponde antes de `init`), y `sudo /srv/pos/bin/deploy.sh` pide contraseña. `init-cert.sh` usa la ruta nueva por defecto.

- [x] **T16h [INFRA]** Puerto SSH no estándar (caso límite «SSH en un puerto no estándar»). En el VPS de DonWeb, `sshd` escucha en 22 y 5189 y el firewall del panel solo deja pasar el 5189; el firewall de `provision.sh` solo abría el 22 y dejó afuera al operador (2026-12-17):
  - `deploy/nftables/app_filter.nft`: los puertos de SSH pasan a `@SSH_PORTS@`, en una regla aparte de la web (80 y 443);
  - `provision.sh`: detecta los puertos de SSH (`sshd -T`, `ss`, `ssh.socket` activo y la sesión actual de `SSH_CONNECTION`), acepta `--puerto-ssh <N>` (repetible), escribe el archivo final y lo valida con `nft -c` antes de instalarlo. Sin ningún puerto, corta sin tocar el firewall;
  - CI: variable `VPS_SSH_PORT` (22 si está vacía, corta si no es un número) como `Port` de la configuración SSH;
  - runbook: `<puerto SSH>` en las convenciones; `ssh -p`, `scp -P` y `ssh-keyscan -p` en todos los comandos; `VPS_SSH_PORT` en el paso 7. `docs/SERVIDOR.md` sin el arreglo manual del 5189.
  - RF: RF-6, RF-7, RF-19
  - Hecho cuando: en `debian:12` con `sshd` escuchando en 22 y 5189, `provision.sh` deja `tcp dport { 22, 5189 }` y se sigue entrando por los dos; con `sshd` solo en 5189, la regla es `{ 5189 }`; `--puerto-ssh` suma un puerto; sin ningún puerto detectable, corta y el firewall no cambia; un puerto inválido es rechazado; volver a correrlo no cambia nada. La configuración SSH de la CI, probada contra el contenedor en el 5189 con la salida de `ssh-keyscan -p 5189` en `known_hosts`, entra como `deploy`.
  - Hecho el 2026-12-18, en `debian:12` con `openssh-server`, `nftables` e `iproute2` (sin systemd: `systemctl` simulado, `ssh.socket` inactivo):
    - `sshd` en 22 y 5189: regla `{ 22, 5189 }` y la web aparte en `{ 80, 443 }`. Desde afuera del contenedor entran el 22 y el 5189; otro `sshd` en el 2222, fuera de la lista, queda bloqueado. Sin sesión SSH avisa que no puede confirmar el puerto del operador;
    - volver a correrlo no modifica `/etc/nftables.d/app_filter.nft` y deja una sola tabla;
    - `sshd` solo en 5189: `dport 5189`. `--puerto-ssh 2222` suma el 2222. Con `SSH_CONNECTION` en el puerto 4422, lo suma y no avisa;
    - `--puerto-ssh` con 70000, `abc`, 0, vacío o sin valor: corta con el error;
    - sin `sshd` ni sesión: corta con «no se encontró en qué puerto escucha SSH», y la tabla y el archivo instalados no cambian;
    - configuración SSH de la CI con `Port 5189`: entra como `deploy` (clave `restrict`); con `VPS_SSH_PORT` vacía usa el 22 y da `Connection timed out`. La validación del paso «Verificar» rechaza `abc` y `51.89`;
    - OpenSSH también aceptó la huella sin la forma `[host]:puerto`, así que el runbook no la pone como causa de `Host key verification failed`. Lo que sí falla es generarla sin `-p`: con el 22 cerrado, `ssh-keyscan` no devuelve nada.
  - En el VPS: volver a subir `deploy/` y correr `provision.sh`. Reemplaza el arreglo manual del 5189 por la regla generada (`{ 22, 5189 }`).

- [x] **T16i [INFRA]** Renombrar la imagen de la app a `mi-comercio` (pedido del operador, 2026-12-18; no cambia la spec: el nombre de la imagen es del plan). Va después de T22 porque el pedido llegó con la app ya desplegada (`b77ba11`).
  - reemplazo en `deploy.sh` (`IMAGE_REPO`), `compose.yml`, `ci.yml`, el `Dockerfile`, el runbook, el plan y todas las tareas, incluidas las notas de las ya hechas: el nombre anterior no queda en el repositorio. No cambian el resto de los nombres con `pos` (cookies, variables `POS_*`, `50-pos.cnf`, el usuario de base por defecto ni la clave `pos_deploy`);
  - transición en el VPS, **antes** de mergear: `deploy.sh` corre como root y no llega con el despliegue, así que el `deploy.sh` viejo rechazaría la imagen nueva y el `deploy.sh` nuevo no vería la vieja. Pasos: agregarle a la imagen activa el tag `mi-comercio:<sha>` (`docker tag`) y sacarle el anterior (`docker rmi`, que solo quita el nombre); cambiar a `mi-comercio:` la imagen de `/srv/mi-comercio/compose.yml` y de cada `/srv/mi-comercio/config/<sha>/compose.yml`, para que `dc` y `rollback` encuentren la imagen; subir `deploy/` de la rama, correr `provision.sh` y mergear.
  - Nota (2026-12-18): al editar en el VPS, `/srv/mi-comercio/compose.yml` quedó vacío y `dc` y `deploy.sh status` respondían `empty compose file`; los contenedores siguieron andando. Se arregla copiando la versión de la rama con `install -m 644 -o root -g root`. Para cambiar los `config/<sha>/compose.yml`, `sed -i`: redirigir la salida de `sed` al mismo archivo lo vacía.
  - RF: RF-19, RF-22
  - Hecho cuando: `grep` no encuentra el nombre anterior en el repositorio ni en `/srv/mi-comercio`; `bash -n deploy/deploy.sh` y `docker compose config` pasan; después del merge, el job `deploy` queda en verde, `dc images` muestra solo `mi-comercio` para la app y `deploy.sh status` lista `mi-comercio:b77ba11` y la versión nueva.
  - Hecho el 2026-12-18:
    - en el repositorio, `grep -rn` no encuentra el nombre anterior; `bash -n deploy/deploy.sh` pasa, y `docker compose config` con un `.env` de prueba da `mi-comercio:<tag>` en `migrate` y `app`;
    - en el VPS, la imagen activa tiene solo el tag `mi-comercio:b77ba11…`, `/srv/mi-comercio/bin/deploy.sh` tiene `IMAGE_REPO="mi-comercio"` y `/srv/mi-comercio/compose.yml` volvió a tener la versión de la rama (5449 bytes);
    - el operador la dio por completa antes del merge; el job `deploy` del merge confirma el primer despliegue con `mi-comercio`.

## Fase B — Configuración (usuario)

- [x] **T17 [INFRA]** Verificar el VPS de DonWeb (Debian o Ubuntu) y su nombre de host `vps-6785810-x.dattaweb.com`, que hace de dominio: no hace falta registrar un dominio ni crear registros DNS. Cargar la clave SSH del operador.
  - RF: RF-1 (requisito previo)
  - Hecho cuando: `dig +short vps-6785810-x.dattaweb.com` devuelve la IP del VPS y `ssh -p 5189 root@<dominio>` entra (el puerto SSH de DonWeb es el 5189, ver T16h). El usuario `operador` lo crea `provision.sh` en T18, con las claves de root.
  - Hecho el 2026-12-18: `dig +short` devuelve `201.32.137.64` y el 5189 responde desde afuera; el usuario confirmó la entrada por SSH.

- [x] **T18 [INFRA]** Cambiar la contraseña de root que entregó DonWeb por una larga y aleatoria, copiar `deploy/` al VPS y correr `provision.sh` como root (sin `--ssh-endurecido`: ver DT-1). Si ya había corrido con `/srv/pos` (antes de T16g), volver a correrlo y borrar `/srv/pos`.
  - RF: RF-6, RF-7, RF-9, RF-20
  - Hecho cuando:
    - `docker compose version` responde;
    - `systemctl is-enabled docker` devuelve `enabled`;
    - `timedatectl` muestra `America/Argentina/Buenos_Aires` y `swapon --show` lista 1 GB;
    - `nft list table inet app_filter` existe y deja entrar al puerto SSH (5189 en DonWeb);
    - `ssh root@<dominio>` entra con la contraseña nueva y es rechazado con una incorrecta;
    - `passwd -S deploy` muestra `L` (contraseña bloqueada).
  - Hecho el 2026-12-18, confirmado por el usuario: contraseña de root nueva, `provision.sh` corrido de nuevo con la versión de T16h y las seis comprobaciones en verde.

- [x] **T19 [INFRA]** Completar `/srv/mi-comercio/.env` y `/srv/mi-comercio/backend.env` (permisos 600) siguiendo el paso 3 del runbook, y registrar el callback en Google Cloud. Después:
  - `sudo /srv/mi-comercio/bin/deploy.sh init "<COMPANY_NAME>"`;
  - `dc up -d mariadb nginx`;
  - `init-cert.sh --staging`, y si sale bien, `init-cert.sh` sin `--staging`.
  - RF: RF-1, RF-5, RF-8, RF-23
  - Hecho cuando:
    - `stat` muestra los dos archivos en 600;
    - la `SECRET_KEY` es distinta de la de desarrollo;
    - `.env` tiene `APP_BASE_PATH=/mi-comercio`, y `backend.env` no define `PUBLIC_BASE_URL` (la arma compose);
    - `curl -I https://<dominio>/` redirige a `/mi-comercio/` con un certificado válido de Let's Encrypt (en `/mi-comercio/`, 502 es esperable: la app todavía no está desplegada);
    - el callback `https://<dominio>/mi-comercio/api/auth/google/callback` aparece en la consola de Google.
  - Hecho el 2026-12-18. Desde afuera: `https://<dominio>/` da 301 a `/mi-comercio/`, `http://<dominio>/` da 301 a https, `/mi-comercio/` da 502 (sin app) y el certificado es de Let's Encrypt de producción (emisor YE1, vence el 2027-03-18). El usuario confirmó los permisos, los valores de los dos archivos y el callback en Google.
  - `mariadb` no había quedado levantado: se levantó después de T20 con `dc up -d --wait mariadb`. Queda `healthy`, y el usuario de la app (`admin`) entra a `comercio-db`.

- [x] **T20 [INFRA]** En GitHub:
  - generar la clave de despliegue y cargar la pública en `~deploy/.ssh/authorized_keys` del VPS con `restrict`, siguiendo el paso 6 del runbook;
  - crear el entorno `production`, limitado a `main`;
  - cargar los secretos `VPS_HOST`, `VPS_SSH_KEY` (la privada de esa clave) y `VPS_KNOWN_HOSTS` (`ssh-keyscan -p 5189 <dominio>`);
  - cargar las variables `APP_DOMAIN`, `COMPANY_NAME` (que normalizado dé el mismo `APP_INSTANCE` de `deploy.sh init`) y `VPS_SSH_PORT` (5189);
  - pushear una rama con los cambios de la fase A (push que dispara el usuario).
  - RF: RF-10, RF-19
  - Hecho cuando: `ssh -p 5189 -i <clave> deploy@<dominio> sudo /srv/mi-comercio/bin/deploy.sh status` responde, `ssh -p 5189 -i <clave> deploy@<dominio> sudo ls /root` es rechazado, `backend` y `frontend` quedan en verde en esa rama, `deploy` aparece omitido y los secretos se ven en el entorno sin su valor.
  - Hecho el 2026-12-18, confirmado por el usuario: clave de despliegue cargada con `restrict`, entorno `production` limitado a `main`, y los tres secretos y las tres variables cargados. Por SSH con la clave de despliegue, `deploy.sh status` responde (`kiosco-sonia`, sin versión activa) y `sudo -n ls /root` es rechazado. Rama `feat/001-despliegue-vps` pusheada con `backend` y `frontend` en verde.

- [x] **T21 [INFRA]** Crear el ruleset de `main`:
  - PR obligatorio con `backend` y `frontend` en verde;
  - 0 aprobaciones;
  - bloquea push directo y force push;
  - sin bypass para administradores.
  - RF: RF-11, RF-12
  - Hecho cuando: `git push origin main` con un commit local es rechazado y el PR de T20 muestra los dos checks como obligatorios.
  - Hecho el 2026-12-18, confirmado por el usuario: ruleset `main` activo, el push directo a `main` es rechazado y el PR de `feat/001-despliegue-vps` muestra `backend` y `frontend` como Required.

## Fase C — Primer despliegue y verificación

- [x] **T22 [INFRA]** Mergear el PR de T20. Es el primer despliegue automático.
  - RF: RF-1, RF-2, RF-13, RF-14, RF-16, RF-18, RF-27
  - Hecho cuando:
    - el job `deploy` queda en verde sin intervención;
    - «Deployments» muestra el commit en `production`;
    - `curl -I https://<dominio>/mi-comercio/` devuelve 200, y `https://<dominio>/` devuelve 301 a `/mi-comercio/`;
    - `curl -I http://<dominio>` devuelve 301 a https;
    - `dc run --rm migrate alembic current` muestra el head;
    - el VPS no tiene Node ni código fuente: solo imágenes.
  - Hecho el 2026-12-18 con el commit `b77ba11`: el job `deploy` queda en verde y «Deployments» lo muestra en `production`. `/mi-comercio/` da 200, `/` da 301 a `/mi-comercio/` y `http://` da 301 a https; `/mi-comercio/api/auth/device` da 200. `alembic current` muestra `0008_user_avatar (head)`. La app no tiene Node y en el VPS solo hay imágenes (`mi-comercio`, `mariadb`, `nginx`). Como `VPS_HOST` es un secreto con el mismo valor que `APP_DOMAIN`, GitHub tapa el dominio en el log y no muestra la URL del entorno; el commit queda registrado igual (RF-16).

- [ ] **T23 [FE]** Desde una caja: cambiar el PIN de `Administrador` y hacer el recorrido manual (autorizar el equipo con Google, entrar con PIN, vender, revisar la hora de la venta, cerrar caja y recargar la página).
  - RF: RF-4, RF-5, RF-8, RF-9, RF-28, RF-29
  - Hecho cuando:
    - el recorrido se completa en `https://<dominio>/mi-comercio/`, y la SPA y la API (`/mi-comercio/api`) se sirven desde el mismo origen;
    - el login con Google vuelve a `/mi-comercio/`, y la foto de un usuario se ve;
    - el PIN `1234` es rechazado;
    - la venta muestra la hora de Argentina;
    - las cookies `pos_device` y `pos_session` tienen `Secure`, `HttpOnly` y `Path=/mi-comercio`.

- [ ] **T24 [INFRA]** Probar la CI con un PR que rompe un test a propósito.
  - RF: RF-10, RF-11
  - Hecho cuando: el PR queda en rojo y no se puede mergear, y al revertir el cambio queda en verde. Después se cierra sin mergear.

- [ ] **T25 [INFRA]** Probar el despliegue en estas situaciones:
  - dos merges triviales seguidos: el segundo despliegue espera al primero (RF-17);
  - un despliegue que falla a propósito: el job queda en rojo y se recupera con `deploy.sh rollback` siguiendo el runbook (RF-15);
  - con 4 despliegues hechos, quedan 3 imágenes `mi-comercio` (RF-22);
  - un merge que solo cambia una plantilla de nginx (por ejemplo, una cabecera) llega al VPS y la cabecera aparece en `curl -I` (RF-24);
  - un PR con una plantilla de nginx rota, mergeado a propósito: el job queda en rojo en el paso `config` y el sitio sigue respondiendo con la configuración anterior (RF-24);
  - cambio de `COMPANY_NAME` en GitHub: el job queda en rojo sin cortar el sitio; `deploy.sh rename <sha>` deja header, `/api/docs`, logs, contenedores y volúmenes con el nombre nuevo, con las ventas intactas, y al volver a correr el job queda en verde (RF-26).
  - RF: RF-15, RF-17, RF-22, RF-24, RF-26
  - Hecho cuando: se cumplen las seis situaciones y `deploy.sh status` muestra el tag correcto.

- [ ] **T26 [INFRA]** Probar operación, seguridad y persistencia:
  - `reboot`: la app vuelve sola (RF-20);
  - el proceso de la app termina (`dc exec app sh -c 'kill 1'`): vuelve sola (RF-21). `docker kill` no sirve para esta prueba, porque Docker lo toma como parada manual;
  - `nmap -p 1-65535 <dominio>` desde afuera: solo el puerto SSH (5189), 80 y 443 (RF-6);
  - SSH como root con una contraseña incorrecta, o como `deploy` con contraseña: rechazado (RF-7);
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
  - Hecho cuando: los 29 RF tienen resultado «cumple» y la fila de la spec en `docs/README.md` dice «Implementada».

## Comprobación de cobertura

| RF | Tareas |
|---|---|
| RF-1 | T5, T6, T17, T19, T22 |
| RF-2 | T5, T22 |
| RF-3 | T6, T8, T15, T26 |
| RF-4 | T16c, T23 |
| RF-5 | T1, T19, T23 |
| RF-6 | T3, T4, T8, T18, T26 |
| RF-7 | T8, T16f, T18, T26 |
| RF-8 | T14, T19, T23 |
| RF-9 | T2, T4, T7, T18, T23 |
| RF-10 | T12, T20, T24 |
| RF-11 | T21, T24 |
| RF-12 | T21 |
| RF-13 | T13, T22 |
| RF-14 | T4, T10, T22 |
| RF-15 | T10, T11, T15, T25 |
| RF-16 | T10, T13, T16e, T22 |
| RF-17 | T10, T13, T25 |
| RF-18 | T2, T13, T22 |
| RF-19 | T8, T13, T14, T16f, T16g, T16i, T20 |
| RF-20 | T4, T7, T18, T26 |
| RF-21 | T4, T15, T26 |
| RF-22 | T3, T7, T11, T15, T16i, T25 |
| RF-23 | T4, T5, T19, T26 |
| RF-24 | T9, T10, T11, T13, T15, T16g, T25 |
| RF-25 | T2a, T2b, T4a |
| RF-26 | T4a, T6, T9, T10, T11, T13, T15, T16a, T19, T20, T25 |
| RF-27 | T16d, T16e, T19, T22 |
| RF-28 | T16b, T23 |
| RF-29 | T16c, T23 |

Los 29 RF de la spec (RF-1 a RF-29) aparecen en al menos una tarea, además de T27.
