# Runbook de producción

Cómo poner en marcha y operar el POS en un VPS (spec 001: `docs/specs/001-despliegue-vps-donweb/`).

Una vez configurado, el despliegue es automático. Cada merge a `main` con la CI en verde construye la imagen en GitHub y la manda al VPS por SSH. Allí `deploy.sh` migra la base y pone en marcha la versión nueva. Este documento cubre lo que se hace a mano.

## Antes de empezar

### Convenciones

- `<dominio>`: el dominio del sitio, sin `https://`. Hoy es el nombre de host que DonWeb le da al VPS, `vps-6785810-x.dattaweb.com` (paso 1).
- `<ruta base>`: la ruta donde vive el POS dentro del dominio, `/mi-comercio` (`APP_BASE_PATH` en `/srv/mi-comercio/.env`). El sitio queda en `https://<dominio><ruta base>/`, y la raíz del dominio redirige ahí.
- `<IP>`: la IP pública del VPS.
- `<puerto SSH>`: el puerto por el que se entra por SSH desde afuera. En DonWeb es `5189`: el firewall del panel cierra el 22. Va en todos los comandos: `ssh -p`, y `scp -P` / `ssh-keyscan -p` (con mayúscula en `scp`). Para no escribirlo cada vez, se puede agregar en `~/.ssh/config` de tu máquina un bloque `Host mi-comercio` con `HostName <dominio>`, `Port <puerto SSH>` y `User root`, y entrar con `ssh mi-comercio`.
- `<COMPANY_NAME>`: el nombre del comercio tal como se muestra, por ejemplo `Almacén Don José`. Tiene que ser **el mismo texto** en la variable `COMPANY_NAME` de GitHub y en `deploy.sh init`.
- Cada bloque de comandos dice dónde se corre:
  - **[tu máquina]**: la computadora del operador, con el repositorio clonado;
  - **[VPS]**: una sesión SSH como `root` (`ssh -p <puerto SSH> root@<dominio>`, con su contraseña).
- **Por ahora se administra como root con contraseña** (spec 001, RF-7, decisión del operador). Endurecer SSH (entrar como `operador` con clave, sin root ni contraseñas) es la deuda técnica DT-1 de [`docs/DEUDA-TECNICA.md`](../docs/DEUDA-TECNICA.md). Los comandos del VPS llevan `sudo` para que sigan sirviendo cuando se resuelva: como root no hace falta, pero funciona igual.
- El porqué de la carpeta, los archivos de variables, el alias `dc` y los firewalls está en [`docs/SERVIDOR.md`](../docs/SERVIDOR.md).
- Ningún valor de este documento es un secreto real. Los secretos se generan en el momento y viven solo en el VPS o en GitHub.

### Alias `dc`

Todos los comandos de Docker Compose del VPS usan los mismos archivos. `/srv/mi-comercio` es de root, por eso van con `sudo`. Definir el alias una vez, en el VPS, después del paso 3 (necesita `.env.instance` y `.env.image`, que crea `deploy.sh init`). Pegar de a una línea:

```bash
# [VPS]
# Limpia restos de un alias anterior (también si quedó partido en varias líneas).
sed -i -e '/alias dc=/d' -e '/srv\/mi-comercio/d' -e '/srv\/pos/d' ~/.bashrc
unalias dc 2>/dev/null
# Líneas cortas a propósito: una línea larga copiada desde un chat o una web puede
# llegar partida, y el alias queda roto.
D=/srv/mi-comercio
F="--env-file $D/.env --env-file $D/.env.instance"
F="$F --env-file $D/.env.image"
echo "alias dc='sudo docker compose --project-directory $D $F'" >> ~/.bashrc
source ~/.bashrc
dc config -q && echo "compose ok"   # tiene que imprimir «compose ok»
```

Si aparece `flag needs an argument: --env-file` o `Permission denied`, el alias quedó partido: volver a correr el bloque completo. Más detalle en [`docs/SERVIDOR.md`](../docs/SERVIDOR.md#el-alias-dc).

### Qué hay en el VPS

```text
/srv/mi-comercio/         dueño root, permisos 750
  compose.yml             servicios: mariadb, migrate, app, nginx y certbot (llega con cada despliegue)
  nginx/templates/        plantillas de nginx (llegan con cada despliegue)
  mariadb/50-pos.cnf      ajustes de memoria de MariaDB (llega con cada despliegue)
  .env                    secretos de MariaDB, dominio, ruta base y email (600, lo completa el operador)
  backend.env             secretos de la app (600, lo completa el operador)
  .env.instance           APP_INSTANCE: prefijo de contenedores y volúmenes (lo escribe deploy.sh)
  .env.image              APP_IMAGE_TAG: la versión activa (lo escribe deploy.sh)
  config/<sha>/           configuración de las últimas versiones, para volver atrás
  bin/deploy.sh           despliegue (lo instala provision.sh; NO llega desde GitHub)
  bin/init-cert.sh        primer certificado
```

Los datos viven en volúmenes de Docker: `<APP_INSTANCE>_db_data` (base), `<APP_INSTANCE>_avatars`, `<APP_INSTANCE>_letsencrypt` (certificados) y `<APP_INSTANCE>_certbot_webroot`.

## Puesta en marcha

Los pasos van en orden. Cada uno termina con su verificación: no pasar al siguiente hasta que dé lo esperado.

### 1. VPS y dominio

1. Contratar el VPS: Debian 12 o Ubuntu 24.04, 1 GB de RAM como mínimo. DonWeb entrega la contraseña de root: con ella se administra por ahora (ver «Convenciones»).

2. Anotar el nombre de host que DonWeb le asignó al VPS (en el panel, por ejemplo `vps-6785810-x.dattaweb.com`): es el `<dominio>`. Ya resuelve a `<IP>`, así que no hace falta registrar un dominio ni crear registros DNS.
   - Let's Encrypt cuenta el cupo semanal de certificados nuevos por dominio registrado, y `dattaweb.com` lo comparten todos los clientes de DonWeb. Si el paso 5 falla con «too many certificates», reintentar unos días después. Las renovaciones no gastan ese cupo.
   - Para pasar más adelante a un dominio propio: registrarlo (un `.com.ar` se registra en NIC Argentina y requiere CUIT), crear un registro **A** hacia `<IP>` (y AAAA solo si el VPS tiene IPv6: si no, Let's Encrypt lo usaría y fallaría), cambiar `APP_DOMAIN` en `/srv/mi-comercio/.env` y en GitHub, emitir el certificado (paso 5) y agregar el callback nuevo en Google (paso 4).

**Verificación:**

```bash
# [tu máquina]
dig +short <dominio>          # devuelve <IP>
ssh -p <puerto SSH> root@<dominio> true && echo ok   # pide la contraseña de root y entra
```

### 2. Preparar el servidor: `provision.sh`

`provision.sh` instala Docker y `sudo`, fija la zona horaria, crea el swap y el usuario `deploy` (el de GitHub), arma `/srv/mi-comercio` y activa el firewall y el temporizador de renovación de certificados. Por ahora **no toca SSH**: root sigue entrando con contraseña (DT-1).

Primero, cambiar la contraseña de root que entregó DonWeb: probablemente llegó por mail o figura en el panel. La nueva tiene que ser larga y aleatoria (por ejemplo, 24 caracteres generados por un gestor de contraseñas), porque los ataques automáticos prueban contraseñas de root todo el tiempo. Guardarla en el gestor de contraseñas.

```bash
# [VPS]
passwd
```

Después, subir la carpeta `deploy/` del repositorio a `/root/deploy` y correr el script:

```bash
# [tu máquina], desde la raíz del repositorio (main actualizado)
ssh -p <puerto SSH> root@<dominio> 'rm -rf /root/deploy'      # por si quedó de un intento anterior
scp -P <puerto SSH> -r deploy root@<dominio>:/root/deploy
ssh -p <puerto SSH> root@<dominio> 'bash /root/deploy/provision.sh'
```

Termina con `provision: listo.`. Antes muestra `firewall activo: entrada solo a SSH (...)`: **el puerto SSH tiene que estar en esa lista** (en DonWeb, `22, 5189`). `provision.sh` lo detecta solo; si faltara, volver a correrlo con `--puerto-ssh <puerto SSH>`. No cerrar la sesión hasta comprobar desde otra terminal que `ssh -p <puerto SSH>` entra. La carpeta queda en `/root/deploy`: con ella se vuelve a correr `provision.sh` cuando cambia algo que no llega con los despliegues (ver la parte 2).

**Verificación:**

```bash
# [tu máquina]
ssh -p <puerto SSH> root@<dominio>                           # entra con la contraseña nueva
# [VPS]
command -v sudo                              # /usr/bin/sudo
docker compose version                       # responde con la versión del plugin
systemctl is-enabled docker                  # enabled
timedatectl | grep "Time zone"               # America/Argentina/Buenos_Aires
swapon --show                                # /swapfile de 1G
sudo nft list table inet app_filter          # policy drop; entrada a los puertos SSH (22 y 5189 en DonWeb), 80 y 443
systemctl list-timers app-certbot-renew.timer
passwd -S deploy                             # «deploy L …»: sin contraseña, entra solo con su clave
sudo -l -U deploy | tail -1                  # (root) NOPASSWD: /srv/mi-comercio/bin/deploy.sh
# [tu máquina]
ssh -p <puerto SSH> -o PreferredAuthentications=password root@<dominio> true   # con una contraseña incorrecta: Permission denied
```

El alias `dc` se define en el paso 3, después de `deploy.sh init`.

### 3. Secretos y nombre del comercio

`provision.sh` dejó `/srv/mi-comercio/.env` y `/srv/mi-comercio/backend.env` creados desde las plantillas, con permisos 600. Todos los valores son **nuevos**: nunca reutilizar los de desarrollo (RF-8). Las contraseñas van en hexadecimal, porque `DB_PASSWORD` también va dentro de una URL.

Generar los valores. No guardarlos en ningún otro lado: quedan en el VPS.

```bash
# [VPS]
openssl rand -hex 24   # DB_ROOT_PASSWORD
openssl rand -hex 24   # DB_PASSWORD
openssl rand -hex 32   # SECRET_KEY
```

Completar `.env`:

```bash
# [VPS]
sudo nano /srv/mi-comercio/.env
```

| Variable | Valor |
|---|---|
| `DB_ROOT_PASSWORD` | la primera contraseña generada |
| `DB_NAME` / `DB_USER` | `comercio-db` y `pos` por defecto; se pueden cambiar (por ejemplo, `DB_USER=admin`, pero no `root`) siempre que `DATABASE_URL` use los mismos. Fijarlos antes del primer arranque de MariaDB: después cambiarlos requiere otros pasos |
| `DB_PASSWORD` | la segunda contraseña generada |
| `APP_DOMAIN` | `<dominio>` |
| `APP_BASE_PATH` | dejar `/mi-comercio`: es la `<ruta base>` |
| `CERTBOT_EMAIL` | email de la cuenta de Let's Encrypt (lo pide para registrarla) |

Completar `backend.env`. Dejar `GOOGLE_CLIENT_ID` y `GOOGLE_CLIENT_SECRET` para el paso 4.

```bash
# [VPS]
sudo nano /srv/mi-comercio/backend.env
```

| Variable | Valor |
|---|---|
| `DATABASE_URL` | `mysql+pymysql://<DB_USER>:<DB_PASSWORD>@mariadb:3306/<DB_NAME>?charset=utf8mb4`, con los mismos valores de `.env`. El host es `mariadb`, el servicio de compose. |
| `SECRET_KEY` | la clave generada |
| `GOOGLE_ALLOWED_EMAILS` | cuentas de Google que pueden autorizar cajas, separadas por coma |
| `COOKIE_SECURE` | `true` |

`POS_COMPANY_NAME` **no** va en `backend.env`: el nombre sale de GitHub y `deploy.sh` corta si lo encuentra. `PUBLIC_BASE_URL` tampoco: compose la arma con `APP_DOMAIN` y `APP_BASE_PATH` de `.env` (`https://<dominio><ruta base>`), y `deploy.sh` también corta si la encuentra.

Fijar el nombre del comercio. Este paso fija el prefijo de los contenedores y volúmenes:

```bash
# [VPS]
sudo /srv/mi-comercio/bin/deploy.sh init "<COMPANY_NAME>"
```

Definir el alias `dc` (ver «Antes de empezar»): lo usa la verificación.

**Verificación:**

```bash
# [VPS]
sudo stat -c '%a %n' /srv/mi-comercio/.env /srv/mi-comercio/backend.env     # 600 en los dos
sudo grep -E '^(DB_ROOT_PASSWORD|DB_PASSWORD|APP_DOMAIN|CERTBOT_EMAIL)=$' /srv/mi-comercio/.env   # no imprime nada
sudo grep -cE '^SECRET_KEY=.{32,}$' /srv/mi-comercio/backend.env           # 1: definida, de 32 caracteres o más
sudo grep -cE '^APP_BASE_PATH=/[a-z0-9][a-z0-9-]*$' /srv/mi-comercio/.env   # 1: empieza con / y sin barra final
sudo grep -c '^PUBLIC_BASE_URL=' /srv/mi-comercio/backend.env              # 0: la arma compose
# Usuario y contraseña de DATABASE_URL iguales a DB_USER y DB_PASSWORD de .env (no los imprime):
u=$(sudo sed -n 's/^DB_USER=//p' /srv/mi-comercio/.env)
a=$(sudo sed -n 's/^DB_PASSWORD=//p' /srv/mi-comercio/.env)
b=$(sudo sed -nE "s#^DATABASE_URL=[^:]+://$u:([^@]*)@mariadb:.*#\1#p" /srv/mi-comercio/backend.env)
[ -n "$a" ] && [ "$a" = "$b" ] && echo "coinciden" || echo "NO coinciden"
sudo cat /srv/mi-comercio/.env.instance                              # APP_INSTANCE=<nombre normalizado>
dc config -q && echo "compose ok"
dc config | grep PUBLIC_BASE_URL                             # https://<dominio><ruta base>
```

### 4. Inicio de sesión con Google

Las cajas se autorizan con una cuenta de Google de `GOOGLE_ALLOWED_EMAILS`.

1. En [Google Cloud Console](https://console.cloud.google.com/), crear un proyecto o elegir uno.
2. Configurar la pantalla de consentimiento de OAuth (en «Google Auth Platform» o «APIs y servicios»):
   - tipo **Externo**;
   - nombre de la app: el del comercio.
   - Mientras la app esté en modo de prueba, agregar las cuentas de `GOOGLE_ALLOWED_EMAILS` como usuarios de prueba.
3. Crear un cliente OAuth de tipo **Aplicación web**, con este URI de redireccionamiento autorizado, que incluye la ruta base:

   ```text
   https://<dominio><ruta base>/api/auth/google/callback
   ```

   Hoy: `https://vps-6785810-x.dattaweb.com/mi-comercio/api/auth/google/callback`.

4. Copiar el ID de cliente y el secreto en `backend.env`:

   ```bash
   # [VPS]
   sudo nano /srv/mi-comercio/backend.env   # GOOGLE_CLIENT_ID y GOOGLE_CLIENT_SECRET
   ```

**Verificación:**
- En la consola de Google, el cliente muestra el URI exacto: `https`, con la ruta base y sin barra final.
- En el VPS:

  ```bash
  # [VPS]
  sudo grep -E '^GOOGLE_CLIENT_(ID|SECRET)=$' /srv/mi-comercio/backend.env   # no imprime nada
  ```

**Si Google responde `Error 400: redirect_uri_mismatch`:** el URI del callback no está, exactamente igual, en el cliente cuyo ID está en `backend.env`. Pasó el 2026-12-18, al reusar el cliente de desarrollo, que solo tenía el URI de `localhost`. Para arreglarlo:
- Ver qué URI manda la app:

  ```bash
  # [tu máquina]
  curl -s -o /dev/null -w '%{redirect_url}\n' https://<dominio><ruta base>/api/auth/google/login | grep -o 'redirect_uri=[^&]*'
  ```

  Sale codificado: `%3A` es `:` y `%2F` es `/`.

- En la consola nueva, el cliente está en **Google Auth Platform → Clientes**, y los usuarios de prueba en **Público**. La página «Descripción general» solo muestra gráficos.
- Agregar el URI en **«URIs de redireccionamiento autorizados»**, sin borrar el de `localhost` si el cliente también se usa en desarrollo. Google puede tardar unos minutos en aplicarlo.
- «Orígenes autorizados de JavaScript» no hace falta: el login lo hace el backend, no el navegador.

`GOOGLE_ALLOWED_EMAILS` no interviene en este error: la app lo revisa recién cuando Google la devuelve al callback.

### 5. Certificado HTTPS: `init-cert.sh`

Necesita que `<dominio>` resuelva a la IP del VPS (paso 1). Primero se prueba contra el servidor de pruebas de Let's Encrypt, que no guarda nada. El servidor real limita los intentos fallidos.

```bash
# [VPS]
sudo /srv/mi-comercio/bin/init-cert.sh --staging   # prueba: tiene que terminar sin errores
sudo /srv/mi-comercio/bin/init-cert.sh             # certificado real; activa HTTPS en nginx
```

Qué hace por dentro y cómo se renueva: [`docs/CERTIFICADO-HTTPS.md`](../docs/CERTIFICADO-HTTPS.md). `init-cert.sh` levanta nginx si hace falta. Se puede volver a correr: si el certificado ya existe, no hace nada.

**Verificación:**

```bash
# [tu máquina]
curl -sI http://<dominio> | head -3              # 301 a https://<dominio>/
curl -sI https://<dominio>/ | grep -i location   # 301 a https://<dominio><ruta base>/
curl -sI https://<dominio><ruta base>/ | head -1 # 502 Bad Gateway: esperado, la app todavía no está
echo | openssl s_client -connect <dominio>:443 -servername <dominio> 2>/dev/null \
  | openssl x509 -noout -issuer -enddate   # emisor Let's Encrypt, vence en unos 90 días
# [VPS]
dc run --rm certbot renew --dry-run        # la renovación funciona
```

### 6. Clave de despliegue

GitHub entra al VPS como `deploy` con una clave propia, que solo sirve para eso. La clave pública se carga con `restrict`: sin terminal, túneles ni reenvío de agente. El único comando con sudo es `deploy.sh`.

Generar la clave **sin contraseña**, porque la usa GitHub sin intervención:

```bash
# [tu máquina]
ssh-keygen -t ed25519 -N '' -C 'github-deploy' -f ~/.ssh/pos_deploy
scp -P <puerto SSH> ~/.ssh/pos_deploy.pub root@<dominio>:
```

Cargar la clave pública:

```bash
# [VPS]
printf 'restrict %s\n' "$(cat ~/pos_deploy.pub)" | sudo tee /home/deploy/.ssh/authorized_keys >/dev/null
sudo chown deploy:deploy /home/deploy/.ssh/authorized_keys
sudo chmod 600 /home/deploy/.ssh/authorized_keys
rm ~/pos_deploy.pub
```

**Verificación:**

```bash
# [tu máquina]
ssh -p <puerto SSH> -i ~/.ssh/pos_deploy deploy@<dominio> sudo /srv/mi-comercio/bin/deploy.sh status   # muestra APP_INSTANCE y «Versión activa: ninguna»
ssh -p <puerto SSH> -i ~/.ssh/pos_deploy deploy@<dominio> sudo -n ls /root                     # rechazado: a password is required
ssh -p <puerto SSH> -i ~/.ssh/pos_deploy -tt deploy@<dominio> true                             # «PTY allocation request failed»: sin terminal
```

La clave privada se carga en GitHub en el paso 7 y después se borra de tu máquina. Si se pierde, se genera otra repitiendo este paso.

### 7. GitHub: entorno, secretos, variables y ruleset

En el repositorio, **Settings → Environments → New environment** `production`. En «Deployment branches and tags», elegir **Selected branches and tags** y agregar `main`. Así ningún otro branch puede usar los secretos.

**Secretos del entorno** (Environment secrets):

| Secreto | Valor |
|---|---|
| `VPS_HOST` | `<dominio>` |
| `VPS_SSH_KEY` | el contenido completo de `~/.ssh/pos_deploy`, con las líneas `BEGIN` y `END` |
| `VPS_KNOWN_HOSTS` | la salida de `ssh-keyscan -p <puerto SSH> -t ed25519 <dominio>` (ver abajo). Con un puerto distinto de 22 empieza con `[<dominio>]:<puerto SSH>`: se carga tal cual. Si sale vacía, faltó el `-p` (el 22 está cerrado) |

`VPS_KNOWN_HOSTS` tiene que generarse con **el mismo valor** que `VPS_HOST`: si uno es la IP y el otro el dominio, la conexión falla. Antes de cargarlo, comparar la huella con la del VPS:

```bash
# [tu máquina]
ssh-keyscan -p <puerto SSH> -t ed25519 <dominio> 2>/dev/null | tee /tmp/vps_known_hosts | ssh-keygen -lf -
# [VPS]: tiene que mostrar la misma huella SHA256
ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub
```

**Variables del entorno** (Environment variables), no secretas:

| Variable | Valor |
|---|---|
| `APP_DOMAIN` | `<dominio>` |
| `COMPANY_NAME` | `<COMPANY_NAME>`, el mismo texto que en `deploy.sh init` |
| `VPS_SSH_PORT` | `<puerto SSH>` (`5189` en DonWeb). Si queda vacía, la CI usa el 22 |

Borrar las copias locales:

```bash
# [tu máquina]
rm ~/.ssh/pos_deploy ~/.ssh/pos_deploy.pub /tmp/vps_known_hosts
```

**Ruleset de `main`.** Va después de que la CI corrió al menos una vez, porque GitHub solo ofrece como checks obligatorios los que ya vio. Primero pushear una rama con los cambios y esperar a que corran `backend` y `frontend`. Después, en **Settings → Rules → Rulesets → New branch ruleset**:
- nombre: `main`; **Enforcement status: Active**;
- **Bypass list vacía**, sin excepción para administradores;
- **Target branches:** «Include default branch»;
- reglas:
  - **Restrict deletions**;
  - **Block force pushes**;
  - **Require a pull request before merging**, con 0 aprobaciones;
  - **Require status checks to pass**, agregando `backend` y `frontend`.

**Verificación:**
- En «Environments → production», los tres secretos aparecen sin mostrar su valor, y las tres variables con el suyo.
- En la rama pusheada, `backend` y `frontend` quedan en verde, y `deploy` aparece omitido porque no es `main`.
- Un push directo a `main` es rechazado:

  ```bash
  # [tu máquina]
  git switch main && git commit --allow-empty -m "prueba ruleset" && git push origin main
  # rechazado por el ruleset; después descartar el commit:
  git reset --hard origin/main
  ```

### 8. Primer despliegue

Abrir un PR de la rama del paso 7 hacia `main`, esperar los dos checks en verde y mergear. El merge dispara el job `deploy`:
1. construye la imagen con `COMPANY_NAME`;
2. manda la configuración (`deploy.sh config`) y la imagen (`deploy.sh deploy`);
3. prueba el sitio con `curl`: sigue la redirección de la raíz hasta la ruta base y consulta `api/auth/device`.

**Verificación:**
- En **Actions**, el job `deploy` queda en verde. En **Deployments** aparece el commit en `production`.
- En el sitio:

  ```bash
  # [tu máquina]
  curl -sI https://<dominio><ruta base>/ | head -1   # 200
  curl -sI https://<dominio>/ | grep -i location     # https://<dominio><ruta base>/
  curl -sI http://<dominio> | head -3                # 301 a https
  # [VPS]
  sudo /srv/mi-comercio/bin/deploy.sh status          # versión activa = sha del merge; app, mariadb y nginx «Up»
  dc run --rm migrate alembic current         # muestra la última revisión (head)
  ```

Si `deploy` falla con «el nombre del comercio cambió», el texto de `COMPANY_NAME` no coincide con el de `deploy.sh init`. Corregir la variable de GitHub y volver a correr el job. Si el texto de GitHub es el correcto, ver «Cambio de nombre» en la parte 2.

### 9. Cambiar el PIN de `Administrador`

La migración inicial crea el usuario `Administrador` con el PIN `1234`. Cambiarlo antes de usar el sistema:
1. Desde la caja, abrir `https://<dominio><ruta base>/` (o `https://<dominio>`, que redirige ahí) y autorizar el equipo con una cuenta de `GOOGLE_ALLOWED_EMAILS`.
2. Entrar como `Administrador` con el PIN `1234`.
3. En el menú del engranaje, **Editar mi perfil**, ingresar el PIN actual (`1234`) y guardar un PIN nuevo de 4 dígitos.

**Verificación:** salir, y volver a entrar como `Administrador`. El PIN `1234` tiene que ser rechazado y el nuevo, aceptado.

## Operación

### Vuelta atrás

`deploy.sh` conserva las 3 últimas versiones recibidas (imagen y configuración), incluida la activa. Solo se puede volver a una de esas.

Primero, ver la versión activa y las disponibles:

```bash
# [VPS]
sudo /srv/mi-comercio/bin/deploy.sh status
```

El sha de cada versión también figura en **Deployments** de GitHub, con su commit.

**Sin migración de por medio.** Es el caso más común: la versión nueva no cambió el esquema de la base.

```bash
# [VPS]
sudo /srv/mi-comercio/bin/deploy.sh rollback <sha>
```

Vuelve a aplicar la configuración de esa versión, la pone en marcha y espera el chequeo de salud. Si la base tiene una revisión que esa versión no conoce, la migración falla con «Can't locate revision». En ese caso `rollback` vuelve solo a la versión que estaba, y hay que usar `--downgrade`.

**Con migración de por medio.**

> **ATENCIÓN: un downgrade puede BORRAR DATOS**, por ejemplo las columnas o tablas nuevas y lo que se cargó en ellas desde el despliegue. **No hay respaldos.** Si la versión nueva solo tiene un error de código, suele ser mejor corregirlo con un commit nuevo (hacia adelante) que bajar la base.

1. Ver en qué revisión está la base y cuál es el head de la versión de destino:

   ```bash
   # [VPS]
   dc run --rm migrate alembic current                                           # revisión actual de la base
   sudo docker run --rm --network none --entrypoint alembic mi-comercio:<sha> heads   # head de la versión de destino
   ```

2. Volver atrás bajando la base hasta esa revisión. El downgrade lo corre la versión **activa**, que es la que tiene los scripts para deshacer sus migraciones. Con terminal, pide escribir `si`:

   ```bash
   # [VPS]
   sudo /srv/mi-comercio/bin/deploy.sh rollback <sha> --downgrade <revisión>
   ```

**Verificación:**

```bash
# [VPS]
sudo /srv/mi-comercio/bin/deploy.sh status              # versión activa = <sha>; app «Up»
dc run --rm migrate alembic current             # la revisión de destino (con --downgrade)
# [tu máquina]
curl -sI https://<dominio><ruta base>/ | head -1   # 200
```

La vuelta atrás no cambia GitHub. El próximo merge a `main` vuelve a desplegar lo último de `main`: antes de mergear, revertir o corregir allí lo que falló.

### Si falla un despliegue en horario de atención

El job `deploy` queda en rojo. El paso que falló indica en qué estado quedó el sitio:

| Paso que falló | Estado del sitio | Qué hacer |
|---|---|---|
| «Verificar la configuración del entorno», «Construir la imagen», «Configurar SSH» o «Enviar la configuración» | Intacto: no se tocó nada | Corregir la causa (variable de GitHub, Dockerfile, SSH, plantilla) y volver a correr el job |
| «Desplegar», con «el nombre del comercio cambió» | Intacto | Ver «Cambio de nombre del comercio» |
| «Desplegar», con «la migración ... falló» | `deploy.sh` volvió solo a la versión anterior | Ver el log de la migración, corregir con un commit nuevo y mergear. Ver «Migración fallida a mitad de camino» |
| «Desplegar», con «la app ... no respondió» | Versión nueva instalada pero sin responder: **sitio caído** | Volver atrás ya mismo con `deploy.sh rollback <sha anterior>` y después investigar |
| «Probar el sitio» | La app responde por dentro, pero no desde Internet | Revisar nginx, el certificado y el DNS (ver abajo) |

Si «Enviar la configuración» falla con un error de SSH:

| Mensaje | Causa probable |
|---|---|
| `Connection timed out` | `VPS_SSH_PORT` vacía o con otro puerto (la CI usa el 22, que el panel de DonWeb cierra), o el firewall del VPS no tiene el puerto SSH (ver [`docs/SERVIDOR.md`](../docs/SERVIDOR.md#firewalls-hay-dos)) |
| `Host key verification failed` | `VPS_KNOWN_HOSTS` generado con otro host que `VPS_HOST`, o el servidor se reinstaló y cambió su huella: volver a generarlo (paso 7) |
| `Permission denied (publickey)` | `VPS_SSH_KEY` no corresponde a la clave pública de `~deploy/.ssh/authorized_keys` (paso 6) |

Para ver el motivo en el VPS:

```bash
# [VPS]
sudo /srv/mi-comercio/bin/deploy.sh status
dc logs --tail 100 app
dc logs --tail 50 nginx
```

**Ventas en curso.** Un despliegue corta la app por menos de un minuto: el cajero ve un error al cobrar. Antes de repetir una venta que dio error, revisarla en el historial de ventas: si ya figura, no repetirla.

**Verificación:** `curl -sI https://<dominio><ruta base>/` devuelve 200, y `deploy.sh status` muestra la versión esperada.

### Migración fallida a mitad de camino

MariaDB no deshace los cambios de esquema si una migración falla a la mitad: la base puede quedar con parte de los cambios aplicados.

```bash
# [VPS]
dc run --rm migrate alembic current          # revisión registrada (la anterior a la que falló)
dc logs --tail 100 app                        # si la app anterior arrancó o no
```

- **Si la app anterior arrancó** (`deploy.sh` vuelve a ella solo): el sitio funciona. Corregir la migración con un commit nuevo que tolere los cambios que quedaron a medias (por ejemplo, que no falle si la columna ya existe) y mergear.
- **Si no arrancó:** revisar el esquema a mano y deshacer lo que la migración dejó a medias, hasta que coincida con la revisión registrada. Después, `deploy.sh rollback <sha anterior>`.

  ```bash
  # [VPS]: abre la consola de MariaDB como root (la contraseña es DB_ROOT_PASSWORD de /srv/mi-comercio/.env)
  dc exec mariadb mariadb -uroot -p comercio-db
  ```

**Verificación:** `dc run --rm migrate alembic current` muestra la revisión esperada, y la app responde.

### Si un contenedor no vuelve solo

Los contenedores tienen `restart: unless-stopped`: vuelven solos si se caen o si se reinicia el VPS (RF-20, RF-21). Si uno sigue caído:

```bash
# [VPS]
dc ps -a                                     # estado de cada servicio
dc logs --tail 100 <servicio>                # app, mariadb o nginx
sudo docker inspect -f '{{.RestartCount}} reinicios, estado {{.State.Status}}' <APP_INSTANCE>-<servicio>-1
```

Causas habituales:
- **La app reinicia en bucle y los logs dicen que no conecta a la base:** revisar `dc logs mariadb`. Si MariaDB está sana, revisar `DATABASE_URL` en `backend.env`.
- **El sistema mató un proceso por falta de memoria:** `sudo journalctl -k --since today | grep -i "out of memory\|killed process"`. Ver «Disco, memoria e imágenes».
- **Disco lleno:** `df -h /`. Ver «Disco, memoria e imágenes».
- **Se paró a mano** con `dc stop` o `docker stop`: no vuelve solo hasta un `up`.

Para levantarlo:

```bash
# [VPS]
dc up -d <servicio>
```

Si nada de eso funciona, un reinicio completo del VPS levanta todo en orden (`sudo reboot`).

**Verificación:** `dc ps` muestra el servicio «Up» (mariadb «healthy»), y `curl -sI https://<dominio><ruta base>/` devuelve 200.

### Certificados

El temporizador `app-certbot-renew.timer` intenta renovar dos veces por día. Certbot solo renueva cuando le queda menos de un tercio de la vigencia (unos 30 días en un certificado de 90), y después recarga nginx (RF-3). Cómo funciona todo esto, con bibliografía: [`docs/CERTIFICADO-HTTPS.md`](../docs/CERTIFICADO-HTTPS.md).

> **Nadie avisa si la renovación falla.** Let's Encrypt dejó de mandar mails de vencimiento en 2025, y el sistema no tiene alertas. Revisar la fecha de vencimiento una vez por mes con los comandos de abajo: si faltan menos de 10 días, la renovación automática está fallando (con los certificados de 45 días que llegan en 2028, certbot renovará unos 15 días antes).

```bash
# [VPS]
dc run --rm certbot certificates                          # dominio y fecha de vencimiento
systemctl list-timers app-certbot-renew.timer             # próxima ejecución
sudo journalctl -u app-certbot-renew.service --since "-7 days"   # resultado de las últimas
```

Renovar a mano, por ejemplo si faltan menos de 10 días:

```bash
# [VPS]
dc run --rm certbot renew --dry-run          # prueba
sudo systemctl start app-certbot-renew.service
```

**Verificación:**

```bash
# [tu máquina]
echo | openssl s_client -connect <dominio>:443 -servername <dominio> 2>/dev/null | openssl x509 -noout -enddate
```

La fecha tiene que estar a más de 30 días. Si la renovación falla, revisar que el DNS siga apuntando al VPS y que el puerto 80 responda: `curl -sI http://<dominio>` tiene que devolver 301.

### Disco, memoria e imágenes

El VPS tiene poco disco y 1 GB de RAM.
- `deploy.sh` conserva solo 3 versiones (RF-22).
- Los logs de los contenedores rotan a 10 MB × 3 archivos por contenedor.
- El swap de 1 GB amortigua los picos de memoria.

```bash
# [VPS]
df -h /                       # espacio libre en disco
free -h                       # memoria y swap en uso
sudo docker system df         # imágenes, contenedores y volúmenes
sudo docker system df -v | sed -n '/VOLUME NAME/,/^$/p'   # tamaño de cada volumen (la base, los avatares)
sudo journalctl --disk-usage  # logs del sistema
```

Si falta espacio:

```bash
# [VPS]
sudo docker image prune -f                 # imágenes sin uso que no tienen tag
sudo journalctl --vacuum-size=200M         # recorta los logs del sistema
sudo /srv/mi-comercio/bin/deploy.sh status         # ¿quedaron volúmenes de un nombre anterior para borrar?
```

> **NUNCA correr `docker system prune --volumes` ni `docker volume prune`.** Borran volúmenes, y en los volúmenes están la base, los avatares y los certificados. No hay respaldos.

Si la memoria se agota seguido (`free -h` con el swap casi lleno, o procesos matados en `journalctl -k`), conviene un VPS con más RAM.

**Verificación:** `df -h /` con al menos 1 GB libre, y `free -h` con el swap lejos del límite.

### Qué se actualiza solo y qué no

| Llega con cada despliegue (merge a `main`) | Requiere volver a correr `provision.sh` |
|---|---|
| La app: backend y frontend, en la imagen | `deploy.sh` e `init-cert.sh` (corren como root: GitHub no puede reemplazarlos, RF-19) |
| `deploy/compose.yml` | `deploy/docker/daemon.json` (rotación de logs de Docker) |
| `deploy/nginx/templates/` | Temporizador de certificados (`deploy/systemd/app-certbot-renew.*`) |
| `deploy/mariadb/50-pos.cnf` | Firewall (`deploy/nftables/`, `deploy/systemd/app-firewall.service`) |
| | SSH (`deploy/ssh/`) y sudoers (`deploy/sudoers/`) |
| | Zona horaria y swap |

`deploy.sh config` valida lo que llega antes de aplicarlo (RF-24). Una plantilla de nginx o un `compose.yml` con errores dejan el job en rojo, y el sitio sigue con la configuración anterior.

Para aplicar un cambio de la columna derecha, después de mergearlo:

```bash
# [tu máquina], desde la raíz del repositorio actualizado (git pull de main)
ssh -p <puerto SSH> root@<dominio> 'rm -rf /root/deploy'
scp -P <puerto SSH> -r deploy root@<dominio>:/root/deploy
ssh -p <puerto SSH> root@<dominio> 'bash /root/deploy/provision.sh'
```

`provision.sh` se puede volver a correr: solo cambia lo que difiere. Con `--ssh-endurecido` además deja SSH solo con clave y sin root (DT-1): antes de usarlo, cargar una clave en `/root/.ssh/authorized_keys`, y no cerrar la sesión hasta probar en otra terminal que `operador` entra y puede usar `sudo`.

**Verificación:**

```bash
# [VPS]
sudo cmp /root/deploy/deploy.sh /srv/mi-comercio/bin/deploy.sh && echo "deploy.sh al día"
sudo nft list table inet app_filter      # si cambió el firewall
systemctl list-timers app-certbot-renew.timer
```

### Cambiar la ruta base

La ruta base sale solo de `APP_BASE_PATH` en `/srv/mi-comercio/.env` (RF-27). De ahí la toman nginx y la `PUBLIC_BASE_URL` del backend: no hace falta tocar código ni GitHub.

1. En Google Cloud, **agregar** al cliente OAuth el URI nuevo, `https://<dominio><ruta nueva>/api/auth/google/callback`, sin borrar todavía el actual.
2. Editar la variable (empieza con `/`, sin barra final, solo minúsculas, números y guiones):

   ```bash
   # [VPS]
   sudo nano /srv/mi-comercio/.env          # APP_BASE_PATH=<ruta nueva>
   ```

3. En GitHub, **Actions**, volver a correr el último job `deploy` de `main` («Re-run jobs»). `deploy.sh` valida la ruta, y compose recrea nginx y la app con el valor nuevo. Corta la app por menos de un minuto.
4. Cada caja tiene que volver a autorizarse con Google: las cookies del equipo y de la sesión valen solo para la ruta en la que se crearon.
5. Después de verificar, borrar el URI viejo en Google Cloud.

**Verificación:**

```bash
# [tu máquina]
curl -sI https://<dominio>/ | grep -i location      # https://<dominio><ruta nueva>/
curl -sI https://<dominio><ruta nueva>/ | head -1   # 200
# [VPS]
dc config | grep PUBLIC_BASE_URL                    # https://<dominio><ruta nueva>
```

### Cambio de nombre del comercio

El nombre sale de la variable `COMPANY_NAME` de GitHub (RF-26). De él sale el prefijo de los contenedores y volúmenes (`APP_INSTANCE`). Los volúmenes de Docker no se pueden renombrar, así que el cambio copia los datos a volúmenes nuevos. Requiere al operador presente y **corta el sitio unos minutos**: hacerlo fuera del horario de atención.

1. En GitHub, editar la variable `COMPANY_NAME` del entorno `production`.
2. Volver a correr el último job `deploy` (**Actions → Re-run jobs**), o mergear un cambio. El job queda en rojo a propósito, con «el nombre del comercio cambió de X a Y», y el sitio sigue igual. Anotar el sha del job.
3. En el VPS, aplicar el cambio. `rename` para el sitio, copia los 4 volúmenes, compara la copia (cantidad de entradas y bytes) y despliega la versión con el nombre nuevo. Pide escribir `si`. Si algo falla, borra lo nuevo y vuelve a levantar el nombre anterior.

   ```bash
   # [VPS]
   sudo /srv/mi-comercio/bin/deploy.sh rename <sha>
   ```

4. Volver a correr el job en GitHub: ahora los nombres coinciden, y el despliegue queda en verde y registrado en **Deployments**.

**Verificación:**

```bash
# [VPS]
sudo cat /srv/mi-comercio/.env.instance                # APP_INSTANCE=<nombre nuevo>
sudo /srv/mi-comercio/bin/deploy.sh status             # contenedores con el nombre nuevo, «Up»; lista los volúmenes viejos
# [tu máquina]
curl -sI https://<dominio><ruta base>/ | head -1  # 200
```

Desde una caja, comprobar que el header muestra el nombre nuevo y que están las ventas, el catálogo y los usuarios de siempre.

5. **Recién después de verificar los datos**, borrar los volúmenes viejos. `rename` imprime los comandos exactos, y `status` los lista:

   ```bash
   # [VPS]
   sudo docker volume rm <nombre viejo>_db_data <nombre viejo>_avatars <nombre viejo>_letsencrypt <nombre viejo>_certbot_webroot
   ```

   Mientras no se borren, ocupan disco y permiten volver atrás: restaurar `APP_INSTANCE=<nombre viejo>` en `/srv/mi-comercio/.env.instance`, poner `COMPANY_NAME` como antes y desplegar. Así se vuelve a los datos del momento del cambio: **se pierde lo cargado después**.
