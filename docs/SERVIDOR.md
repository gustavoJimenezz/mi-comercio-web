# Guía del servidor

> **El proxy nginx, los certificados y la preparación del servidor pasaron al repositorio `vps-web-server-dw`** (en el VPS, `/srv/vps-web-server-dw`). Lo que esta guía dice sobre nginx, certbot y `provision.sh` describe cómo estaba antes; los conceptos siguen valiendo, y los comandos vigentes están en el README de ese repositorio.

Explica cómo está armado el VPS de producción y por qué. Los pasos para instalarlo y operarlo están en el runbook, [`deploy/README.md`](../deploy/README.md); esta guía no los repite. El certificado HTTPS tiene su propia guía: [`CERTIFICADO-HTTPS.md`](CERTIFICADO-HTTPS.md).

Datos del servidor actual:

| | |
|---|---|
| Proveedor | DonWeb (VPS con Ubuntu 24.04) |
| Dominio | `vps-6785810-x.dattaweb.com`, el nombre de host que DonWeb le da al VPS |
| Sitio | `https://vps-6785810-x.dattaweb.com/mi-comercio/` |
| SSH | puerto **5189**, como `root` con contraseña (ver «Acceso SSH») |

## Carpeta de la app: `/srv/mi-comercio`

Todo lo del POS en el servidor vive en `/srv/mi-comercio`, con dueño root.

- `/srv` es la carpeta estándar de Linux para los datos de los servicios que publica el servidor (Filesystem Hierarchy Standard). Cualquiera que administre el servidor la reconoce.
- `mi-comercio` es el nombre del proyecto. Hasta el 2026-12-17 se llamaba `/srv/pos` (spec 001, T16g).

La crea `provision.sh`. El detalle de cada archivo está en «Qué hay en el VPS» del runbook. Los datos (base, avatares y certificados) no están en esta carpeta: viven en volúmenes de Docker, `<APP_INSTANCE>_db_data` y similares.

## Los tres archivos de variables

Docker Compose toma la configuración de tres archivos, cada uno con un dueño distinto:

| Archivo | Lo escribe | Qué tiene |
|---|---|---|
| `.env` | el operador, a mano (paso 3 del runbook) | contraseñas de MariaDB, dominio (`APP_DOMAIN`), ruta base (`APP_BASE_PATH`) y email de Let's Encrypt |
| `.env.instance` | `deploy.sh init` y `deploy.sh rename` | `APP_INSTANCE`: el nombre del comercio normalizado, prefijo de contenedores y volúmenes |
| `.env.image` | `deploy.sh`, en cada despliegue | `APP_IMAGE_TAG`: la versión activa |

Están separados para que los scripts nunca reescriban el archivo con los secretos del operador. Los secretos de la app (clave de sesión, cliente de Google) van aparte, en `backend.env`, que solo lee el contenedor de la app.

Ninguno de estos archivos va al repositorio. Los dos con secretos (`.env` y `backend.env`) tienen permisos 600.

## El alias `dc`

Docker Compose lee por defecto un solo `.env`, del directorio actual. Los otros dos hay que nombrarlos en cada comando, junto con la carpeta del proyecto:

```bash
sudo docker compose --project-directory /srv/mi-comercio --env-file /srv/mi-comercio/.env --env-file /srv/mi-comercio/.env.instance --env-file /srv/mi-comercio/.env.image ps
```

El alias `dc` abrevia todo eso: `dc ps`. Además evita un error serio: si falta `.env.instance`, compose usa otro nombre de proyecto y arranca con volúmenes vacíos, como si la base no existiera.

**El alias no define variables:** solo le indica a compose de qué archivos leerlas. Las variables están escritas en los archivos.

Se define una vez, en el VPS, como root. Pegar de a una línea:

```bash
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

- **Por qué en líneas cortas:** el 2026-12-18 el alias se pegó como una sola línea larga y llegó partida en varias. Bash cortó el comando después de `--env-file` y trató de ejecutar `/srv/mi-comercio/.env` como un programa. Los síntomas son `flag needs an argument: --env-file`, `/srv/mi-comercio/.env: Permission denied` y, al hacer `source ~/.bashrc`, `unexpected EOF while looking for matching`. La solución es volver a correr el bloque completo: el primer `sed` borra también los restos partidos.
- El `sudo` no hace falta como root, pero sirve cuando se administre con un usuario sin privilegios (DT-1).
- Funciona recién después de `deploy.sh init`, que crea `.env.instance` y `.env.image`.

Comandos frecuentes:

| Comando | Para qué |
|---|---|
| `dc ps` | estado de los contenedores |
| `dc logs --tail 100 app` | últimas líneas del log de la app (también `nginx` o `mariadb`) |
| `dc config -q` | valida `compose.yml` con las variables cargadas |
| `dc run --rm migrate alembic current` | revisión de la base |
| `dc run --rm certbot renew --dry-run` | prueba la renovación del certificado |

Para desplegar, volver atrás o cambiar el nombre no se usa `dc` sino `deploy.sh` (ver el runbook).

## Acceso SSH

Por ahora se administra como `root` con contraseña: decisión del operador (spec 001, RF-7). Endurecerlo es la deuda técnica DT-1 de [`DEUDA-TECNICA.md`](DEUDA-TECNICA.md).

- **Operador:** `ssh -p 5189 root@vps-6785810-x.dattaweb.com`. Para copiar archivos, `scp -P 5189` (con mayúscula).
- **GitHub:** entra como el usuario `deploy`, solo con su clave, y solo puede correr `/srv/mi-comercio/bin/deploy.sh`. Usa el puerto de la variable `VPS_SSH_PORT` del entorno `production` (5189).

## Firewalls: hay dos

| Firewall | Dónde | Qué deja entrar |
|---|---|---|
| El del panel de DonWeb | antes del VPS, en la red del proveedor | 5189 (SSH) y 80 (confirmado: Let's Encrypt entró el 2026-12-18); **no** el 22. El 443 también (comprobado desde afuera el 2026-12-18) |
| El del VPS (`nftables`, tabla `inet app_filter`) | adentro del VPS; lo instala `provision.sh` | los puertos de SSH que detecta `provision.sh` (22 y 5189), 80 y 443 |

Un puerto tiene que estar abierto en **los dos** para llegar al servidor. SSH escucha en el 22 y en el 5189 (Ubuntu 24.04 lo arranca a través de systemd), pero desde afuera solo se llega por el 5189, porque el panel cierra el 22.

Conviene dejarlo así: los ataques automáticos que prueban contraseñas de root apuntan sobre todo al 22, y mientras se administre con contraseña (DT-1), otro puerto reduce ese ruido.

Ver las reglas del VPS:

```bash
nft list table inet app_filter | grep dport
# tcp dport { 22, 5189 } accept     ← SSH
# tcp dport { 80, 443 } accept      ← web
```

### Cómo elige `provision.sh` los puertos de SSH

Los puertos de SSH no están escritos en las reglas: `provision.sh` los detecta en cada corrida y escribe `/etc/nftables.d/app_filter.nft` (spec 001, T16h). Junta:
- los `Port` de la configuración de `sshd` (`sshd -T`);
- los puertos en los que escucha el proceso `sshd` (`ss`);
- los de `ssh.socket`, si SSH arranca por systemd;
- el puerto de la sesión SSH desde la que se corre el script, para no dejarla nunca afuera;
- los que se pasen con `--puerto-ssh <N>`.

Si no encuentra ninguno, corta sin tocar el firewall. La lista queda en la salida: `firewall activo: entrada solo a SSH (22, 5189), 80 y 443`. Aun así, después de cada corrida, comprobar desde otra terminal que `ssh -p 5189` entra antes de cerrar la sesión.

**Por qué:** el 2026-12-17, la primera corrida de `provision.sh` instaló reglas fijas con 22, 80 y 443, y dejó afuera al operador: el VPS solo aceptaba el 22 y el panel solo el 5189. Se recuperó el acceso desde la consola web del panel.

### Si el firewall deja afuera al operador

1. Entrar por la **consola web del panel de DonWeb** (sección del VPS, «Consola» o «VNC»). No pasa por la red, así que el firewall no la bloquea.
2. Habilitar el puerto en el momento (dura hasta el próximo reinicio):
   ```bash
   nft insert rule inet app_filter input tcp dport 5189 accept
   ```
3. Para que sobreviva a un reinicio, volver a correr `provision.sh` (con `--puerto-ssh 5189` si no lo detectara).

Reiniciar el VPS no sirve: `app-firewall.service` vuelve a cargar las reglas al arrancar.
