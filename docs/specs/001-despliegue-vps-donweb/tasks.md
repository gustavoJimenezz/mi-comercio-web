# Tareas 001 — Despliegue en VPS DonWeb con CI/CD de GitHub

Spec: [`spec.md`](spec.md) · Plan: [`plan.md`](plan.md)

Cada tarea dura menos de 30 minutos. Están ordenadas por dependencia: una tarea solo usa lo que dejaron hechas las anteriores. Se trabaja una por vez y se para al terminarla.

- **Fase A (T1–T14):** archivos del repositorio. Las hace el agente. El backend va primero (constitución §4).
- **Fase B (T15–T19):** configuración en DonWeb, en el VPS y en GitHub. Las hace el usuario con la guía del runbook. El agente no tiene acceso al VPS ni a la configuración de GitHub.
- **Fase C (T20–T25):** primer despliegue y verificación de los RF sobre el servidor.

Ningún commit ni `git push` sin pedido explícito. Los pasos que requieren push los dispara el usuario.

## Antes de empezar

Dudas abiertas que bloquean algunas tareas:

- [ ] Confirmar que DonWeb ofrece Debian 13. Bloquea **T10**: la versión de MariaDB de la CI depende de esto (11.8 con Debian 13, 10.11 con Ubuntu 24.04).
- [ ] Confirmar que los paquetes del servidor y las acciones oficiales de GitHub no cuentan como «dependencias nuevas». Bloquea **T5** y **T10**.
- [ ] Tener el dominio elegido (única duda abierta de la spec). Bloquea **T15**.

## Fase A — Repositorio

- [ ] **T1 [BE]** Crear `backend/tests/unit/infrastructure/test_auth_config.py`. Tiene que comprobar cuatro cosas:
  - `cookie_secure` vale `True` si `COOKIE_SECURE` no está definida;
  - `load_auth_config` falla con una `PUBLIC_BASE_URL` `http://` que no sea localhost;
  - `google_redirect_uri` se arma como `https://<dominio>/api/auth/google/callback`;
  - las cookies de equipo y de sesión salen con `Secure` y `HttpOnly`.

  No toca código de producción.
  - RF: RF-5
  - Hecho cuando: `poetry run pytest` (desde `backend/`) está en verde, incluye los tests nuevos y la cobertura de `domain/` sigue en 100 %.

- [ ] **T2 [INFRA]** Crear `deploy/mariadb/50-pos.cnf` con `bind-address=127.0.0.1`, `innodb_buffer_pool_size=128M`, `performance_schema=OFF` y `max_connections=40`. Crear `deploy/journald/pos.conf` con `SystemMaxUse=200M`.
  - RF: RF-6, RF-22
  - Hecho cuando: los dos archivos existen, tienen esos valores, están en la sección correcta (`[mysqld]` y `[Journal]`) y llevan un comentario en español que explica cada valor.

- [ ] **T3 [INFRA]** Crear `deploy/caddy/Caddyfile`:
  - el sitio `{$POS_DOMAIN}` hace `reverse_proxy 127.0.0.1:8000`;
  - `request_body max_size 20MB`;
  - cabecera `Strict-Transport-Security`;
  - logs a stdout, que terminan en journald.
  - RF: RF-1, RF-2, RF-3
  - Hecho cuando: `POS_DOMAIN=pos.ejemplo.com caddy validate --config deploy/caddy/Caddyfile --adapter caddyfile` termina sin errores. Si Caddy no está instalado localmente, se valida en T16 y se deja anotado.

- [ ] **T4 [INFRA]** Crear `deploy/systemd/pos.service`:
  - `User=pos`, `WorkingDirectory=/srv/pos/current/backend` y `ExecStart=/srv/pos/current/.venv/bin/python3 main.py`;
  - `Requires=mariadb.service`, `After=mariadb.service network-online.target` y `WantedBy=multi-user.target`;
  - `Environment` con `TZ=America/Argentina/Buenos_Aires`, `POS_HOST=127.0.0.1`, `POS_PORT=8000` y `POS_WORKERS=1`;
  - `Restart=no`, `KillSignal=SIGTERM` y `TimeoutStopSec=30`.
  - RF: RF-9, RF-20, RF-21
  - Hecho cuando: `systemd-analyze verify deploy/systemd/pos.service` no reporta errores de sintaxis. Los avisos por rutas que no existen en esta máquina se ignoran.

- [ ] **T5 [INFRA]** Crear `deploy/provision.sh`, parte 1. Se corre como root, se puede volver a correr y aborta ante cualquier error (`set -euo pipefail`). Hace lo siguiente:
  - instala `mariadb-server`, `caddy`, `nftables`, `python3-venv` y `curl`;
  - crea los usuarios `pos` (sin login), `deploy` y `operador`;
  - crea `/srv/pos/{releases,venvs,shared/avatars}` con sus dueños y permisos;
  - pone la zona horaria `America/Argentina/Buenos_Aires`;
  - crea un swap de 1 GB con `vm.swappiness=10`;
  - corre `apt-get clean`.
  - RF: RF-9, RF-20 (y RNF Recursos)
  - Hecho cuando: `bash -n deploy/provision.sh` no da errores y, leído en el diff, cada paso verifica si ya está hecho antes de hacerlo (por ejemplo, no recrea el swap si existe).

- [ ] **T6 [INFRA]** Completar `deploy/provision.sh`, parte 2:
  - copia y activa la configuración de T2, T3 y T4 (`systemctl enable mariadb caddy pos`);
  - aplica el firewall con nftables (entrada solo a 22, 80 y 443);
  - deja `sshd` solo con clave (`PasswordAuthentication no`, `PermitRootLogin no`);
  - en sudoers, `deploy` solo puede ejecutar `/srv/pos/bin/deploy.sh`;
  - crea la base `comercio-db` y su usuario si no existen, pidiendo la contraseña por entrada estándar, nunca por argumento.
  - RF: RF-6, RF-7, RF-19
  - Hecho cuando: `bash -n deploy/provision.sh` no da errores, el archivo sudoers pasa `visudo -cf` y las reglas de nftables pasan `nft -c -f` (las dos verificaciones con archivos temporales extraídos del script).

- [ ] **T7 [INFRA]** Crear `deploy/deploy.sh`, parte 1. Recibe `<sha>` y la ruta del tarball, y hace lo siguiente:
  - `flock` sobre `/srv/pos/deploy.lock`;
  - descomprime en `releases/<sha>/` y enlaza `backend/.env` a `shared/backend.env`;
  - si no existe un venv para el hash de `requirements.txt`, lo crea en `venvs/<sha256>/` con `pip install -r`;
  - enlaza `releases/<sha>/.venv` a ese venv.
  - RF: RF-17
  - Hecho cuando: `bash -n deploy/deploy.sh` no da errores y, con `POS_ROOT` en una carpeta temporal y un tarball de prueba, arma la estructura `releases/<sha>/` y el venv. Una segunda corrida con el mismo `requirements.txt` reutiliza el venv sin reinstalar.

- [ ] **T8 [INFRA]** Completar `deploy/deploy.sh`, parte 2:
  - `systemctl stop pos`, `alembic upgrade head` con la versión nueva, cambio del enlace `current` y `systemctl start pos`;
  - si la migración falla, vuelve a levantar la versión anterior y sale con un código distinto de 0;
  - espera hasta 30 segundos a que `GET http://127.0.0.1:8000/api/auth/device` responda 200 y, si no responde, sale con error;
  - escribe `REVISION`;
  - conserva solo las 3 últimas versiones y los venvs que usan.
  - RF: RF-14, RF-15, RF-16, RF-22
  - Hecho cuando: `bash -n` no da errores y, en una carpeta temporal con `systemctl` y `alembic` simulados, cuatro corridas dejan 3 versiones y 1 venv. Una corrida con la migración simulada en falla sale con un código distinto de 0 y deja `current` en la versión anterior.

- [ ] **T9 [INFRA]** Agregar a `deploy/deploy.sh` el subcomando `rollback <sha>`. Si se le pasa `--downgrade <revisión>`, primero corre `alembic downgrade` con el código de la versión actual. Después apunta `current` a la versión pedida, reinicia y verifica la salud.
  - RF: RF-15
  - Hecho cuando: en la carpeta temporal de T8, `deploy.sh rollback <sha-anterior>` deja `current` en esa versión, y la ayuda (`deploy.sh --help`) advierte que el downgrade puede perder datos.

- [ ] **T10 [INFRA]** Crear `.github/workflows/ci.yml` con `on: [push, pull_request]` y dos jobs:
  - **`backend`:** servicio `mariadb:11.8`, Python 3.13, Poetry 1.8.5, `poetry install`, `alembic upgrade head` contra el servicio y `poetry run pytest` con `POS_TEST_DB_URL` y `DATABASE_URL`.
  - **`frontend`:** Node 20, `npm ci`, `npm run typecheck`, `npm test` y `npm run build` con `VITE_COMPANY_NAME` desde `vars`. Sube `frontend/dist` como artefacto.
  - RF: RF-10, RF-18
  - Hecho cuando: el YAML se parsea sin errores (`python3 -c "import yaml,sys; yaml.safe_load(open(sys.argv[1]))" .github/workflows/ci.yml`) y los nombres de los jobs son exactamente `backend` y `frontend`, los que usa el ruleset de T19. La prueba real en GitHub es T19.

- [ ] **T11 [INFRA]** Agregar a `ci.yml` el job `deploy`:
  - `needs: [backend, frontend]` e `if: github.event_name == 'push' && github.ref == 'refs/heads/main'`;
  - `environment: production` con `url: https://${{ vars.POS_DOMAIN }}`;
  - `concurrency: { group: deploy-production, cancel-in-progress: false }`;
  - pasos:
    1. descarga el artefacto;
    2. genera `requirements.txt` con `poetry export --only main`;
    3. arma el tarball con `backend/` (sin `tests/`), `frontend/dist/`, `requirements.txt` y `REVISION`;
    4. configura SSH con `VPS_SSH_KEY` y `VPS_KNOWN_HOSTS`;
    5. sube el tarball con `scp` y corre `sudo /srv/pos/bin/deploy.sh <sha>`;
    6. hace `curl -fsS` a `https://<dominio>/` y a `/api/auth/device`.
  - RF: RF-13, RF-16, RF-17, RF-18, RF-19
  - Hecho cuando: el YAML se parsea sin errores, ningún secreto aparece escrito en el archivo (solo `${{ secrets.* }}`) y la clave SSH se escribe en un archivo temporal con permisos 600 sin imprimirse en el log.

- [ ] **T12 [INFRA]** Escribir `deploy/README.md` (runbook), parte 1:
  1. Contratar el VPS con Debian 13 y crear el registro DNS A del dominio.
  2. Correr `provision.sh`.
  3. Completar `shared/backend.env` con secretos **nuevos**: `SECRET_KEY` generada, contraseñas de base nuevas, `PUBLIC_BASE_URL` https y `COOKIE_SECURE=true`.
  4. Registrar el callback en Google Cloud.
  5. Configurar el entorno `production`, sus secretos y variables, y el ruleset de `main` en GitHub.
  6. Hacer el primer despliegue.
  7. Cambiar el PIN de `Administrador` antes de entregar el sistema.
  - RF: RF-8, RF-19 (y RNF Documentación)
  - Hecho cuando: el runbook cubre los 7 pasos con los comandos exactos, sin ningún secreto real, y cada paso dice cómo verificar que salió bien.

- [ ] **T13 [INFRA]** Escribir `deploy/README.md`, parte 2:
  - vuelta atrás, con y sin migración, y la advertencia de pérdida de datos;
  - rearranque manual ante una caída de la app o de la base;
  - qué hacer si falla un despliegue en horario de atención;
  - chequeos de disco y memoria (`df -h`, `free -h`, `journalctl --disk-usage`).
  - RF: RF-15, RF-21, RF-22
  - Hecho cuando: cada procedimiento tiene sus comandos y su verificación, y el de vuelta atrás remite a `deploy.sh rollback` de T9.

- [ ] **T14 [INFRA]** Documentación del repositorio:
  - en `docs/README.md`, agregar `deploy/` al mapa de la documentación y sumar `[INFRA]` a los prompts por fase;
  - en `README.md` de la raíz, agregar una línea que remita a `deploy/README.md` para producción.
  - RF: — (RNF Documentación)
  - Hecho cuando: los dos enlaces apuntan a archivos que existen y `git diff` solo muestra esos cambios.

## Fase B — Configuración (usuario)

- [ ] **T15 [INFRA]** Contratar en DonWeb el VPS con Debian 13 y el dominio. Crear el registro A del dominio apuntando a la IP del VPS. Cargar la clave SSH del operador.
  - RF: RF-1 (requisito previo)
  - Hecho cuando: `dig +short <dominio>` devuelve la IP del VPS y `ssh operador@<dominio>` entra con clave.

- [ ] **T16 [INFRA]** Copiar `deploy/` al VPS y correr `provision.sh` como root. Si T3 no pudo validarse, validar acá el `Caddyfile`.
  - RF: RF-6, RF-7, RF-9, RF-20
  - Hecho cuando:
    - `timedatectl` muestra `America/Argentina/Buenos_Aires`;
    - `swapon --show` lista 1 GB;
    - `nft list ruleset` solo deja entrar a 22, 80 y 443;
    - `ss -tlnp` muestra MariaDB en `127.0.0.1:3306`;
    - `ssh root@<dominio>` y el login con contraseña son rechazados.

- [ ] **T17 [INFRA]** Completar `/srv/pos/shared/backend.env` siguiendo el paso 3 del runbook (permisos 600, dueño `pos`). Registrar `https://<dominio>/api/auth/google/callback` en Google Cloud.
  - RF: RF-5, RF-8
  - Hecho cuando: `stat` muestra el archivo en 600 y con dueño `pos`, la `SECRET_KEY` es distinta de la de `backend/.env` de desarrollo, `PUBLIC_BASE_URL` empieza con `https://` y el callback aparece en la consola de Google.

- [ ] **T18 [INFRA]** En GitHub:
  - crear el entorno `production`, limitado a la rama `main`;
  - cargar los secretos `VPS_HOST`, `VPS_SSH_KEY` (clave nueva, solo para `deploy`) y `VPS_KNOWN_HOSTS` (`ssh-keyscan <dominio>`);
  - cargar las variables `POS_DOMAIN` y `VITE_COMPANY_NAME`;
  - pushear una rama con los cambios de la fase A (push que dispara el usuario).
  - RF: RF-10, RF-19
  - Hecho cuando: los jobs `backend` y `frontend` corren en esa rama y quedan en verde, el job `deploy` aparece como omitido, y los secretos se ven en la configuración del entorno sin su valor.

- [ ] **T19 [INFRA]** Crear el ruleset de `main` en GitHub:
  - exige PR con los checks `backend` y `frontend` en verde;
  - 0 aprobaciones;
  - bloquea push directo y force push;
  - sin bypass para administradores.
  - RF: RF-11, RF-12
  - Hecho cuando: `git push origin main` con un commit local es rechazado por GitHub y el PR de la rama de T18 muestra los dos checks como obligatorios.

## Fase C — Primer despliegue y verificación

- [ ] **T20 [INFRA]** Mergear el PR de T18. Es el primer despliegue automático.
  - RF: RF-1, RF-2, RF-3, RF-13, RF-14, RF-16, RF-18
  - Hecho cuando:
    - el job `deploy` queda en verde sin intervención;
    - «Deployments» de GitHub muestra el commit en `production`;
    - `curl -I https://<dominio>` da 200 con un certificado válido;
    - `curl -I http://<dominio>` da 308 a https;
    - `alembic current` en el VPS muestra el head;
    - `which node` en el VPS no encuentra Node;
    - en el journal, Caddy muestra el certificado obtenido y gestionado para su renovación.

- [ ] **T21 [FE]** Desde una caja real o de prueba: cambiar el PIN de `Administrador` y hacer el recorrido manual (autorizar el equipo con Google, entrar con PIN, vender, revisar la hora de la venta, cerrar caja, recargar la página).
  - RF: RF-4, RF-5, RF-8, RF-9
  - Hecho cuando:
    - el recorrido se completa en el dominio, y la SPA y `/api` se sirven desde el mismo origen;
    - el login con PIN `1234` es rechazado;
    - la venta muestra la hora de Argentina;
    - en las herramientas de desarrollo del navegador, las cookies `pos_device` y `pos_session` tienen `Secure` y `HttpOnly`.

- [ ] **T22 [INFRA]** Probar la CI con un PR que rompe un test a propósito.
  - RF: RF-10, RF-11
  - Hecho cuando: el PR queda en rojo, GitHub no permite mergearlo, y al revertir el cambio queda en verde. Después se cierra sin mergear.

- [ ] **T23 [INFRA]** Probar el despliegue en tres situaciones:
  - dos merges triviales seguidos: el segundo despliegue espera al primero (RF-17);
  - un despliegue que falla a propósito (por ejemplo, una variable faltante que impide arrancar): el job queda en rojo y se recupera con `deploy.sh rollback` siguiendo el runbook (RF-15);
  - con 4 versiones desplegadas, quedan 3 en `releases/` (RF-22).
  - RF: RF-15, RF-17, RF-22
  - Hecho cuando: se cumplen las tres situaciones y la app termina respondiendo en el dominio con la versión correcta (`REVISION`).

- [ ] **T24 [INFRA]** Probar la operación y la seguridad del servidor:
  - `reboot` del VPS: la app vuelve sola (RF-20);
  - `systemctl kill pos`: se levanta siguiendo el runbook (RF-21);
  - escaneo de puertos desde afuera (`nmap <dominio>`): solo 22, 80 y 443 (RF-6);
  - SSH con contraseña o como root: rechazado (RF-7).
  - RF: RF-6, RF-7, RF-20, RF-21
  - Hecho cuando: las cuatro comprobaciones dan el resultado esperado y quedan anotadas.

- [ ] **T25 [INFRA]** Validación final (fase 6):
  - tabla RF → tarea → verificación → resultado;
  - `poetry run pytest`, `npm run typecheck`, `npm run build` y `npm test` en verde;
  - revisión de los criterios de finalización de la spec;
  - actualizar el estado en `docs/README.md`.
  - RF: todos
  - Hecho cuando: los 22 RF tienen resultado «cumple» y la fila de la spec en `docs/README.md` dice «Implementada».

## Comprobación de cobertura

| RF | Tareas |
|---|---|
| RF-1 | T3, T15, T20 |
| RF-2 | T3, T20 |
| RF-3 | T3, T20 |
| RF-4 | T21 |
| RF-5 | T1, T17, T21 |
| RF-6 | T2, T6, T16, T24 |
| RF-7 | T6, T16, T24 |
| RF-8 | T12, T17, T21 |
| RF-9 | T4, T5, T16, T21 |
| RF-10 | T10, T18, T22 |
| RF-11 | T19, T22 |
| RF-12 | T19 |
| RF-13 | T11, T20 |
| RF-14 | T8, T20 |
| RF-15 | T8, T9, T13, T23 |
| RF-16 | T8, T11, T20 |
| RF-17 | T7, T11, T23 |
| RF-18 | T10, T11, T20 |
| RF-19 | T6, T11, T12, T18 |
| RF-20 | T4, T5, T16, T24 |
| RF-21 | T4, T13, T24 |
| RF-22 | T2, T8, T13, T23 |

Los 22 RF de la spec (RF-1 a RF-22) aparecen en al menos una tarea, además de T25.
