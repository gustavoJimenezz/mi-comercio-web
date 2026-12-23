#!/usr/bin/env bash
# Instala en el VPS lo propio del POS: el usuario deploy (GitHub), /srv/mi-comercio,
# deploy.sh y el permiso de sudo. Se corre como root, desde la copia de deploy/ que
# subió el operador:
#
#   bash deploy/instalar.sh
#
# Antes tiene que estar preparado el servidor (Docker, firewall y proxy nginx), con el
# repositorio vps-web-server-dw.
#
# Se puede volver a correr sin romper nada, y es la forma de actualizar deploy.sh, que NO
# llega con los despliegues. Los secretos (.env y backend.env) los completa el operador.

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="/srv/mi-comercio"
DEPLOY_USER="deploy"
PROXY_NETWORK="vps-web-server-dw"

log() {
    echo "instalar: $*"
}

die() {
    echo "instalar: ERROR: $*" >&2
    exit 1
}

# Copia src a dst con dueño root y el modo dado, solo si el contenido cambió.
# Devuelve 0 si copió y 1 si ya estaba igual (para usar en `if`).
copy_if_changed() {
    local src="$1" dst="$2" mode="$3"
    if [[ -f "$dst" ]] && cmp -s "$src" "$dst"; then
        chmod "$mode" "$dst"
        return 1
    fi
    install -o root -g root -m "$mode" "$src" "$dst"
    return 0
}

home_of() {
    getent passwd "$1" | cut -d: -f6
}

# Crea ~/.ssh (700) y un authorized_keys vacío (600) si faltan. Nunca vacía uno existente.
ensure_ssh_dir() {
    local user="$1" home
    home="$(home_of "$user")"
    install -d -m 700 -o "$user" -g "$user" "$home/.ssh"
    if [[ ! -f "$home/.ssh/authorized_keys" ]]; then
        install -m 600 -o "$user" -g "$user" /dev/null "$home/.ssh/authorized_keys"
    fi
    chmod 600 "$home/.ssh/authorized_keys"
    chown "$user:$user" "$home/.ssh/authorized_keys"
}

check_system() {
    [[ $EUID -eq 0 ]] || die "correr como root: sudo bash $0"
    local file
    for file in deploy.sh compose.yml mariadb/50-pos.cnf .env.example backend.env.example sudoers/app-deploy; do
        [[ -f "$SCRIPT_DIR/$file" ]] || die "falta $SCRIPT_DIR/$file: copiar la carpeta deploy/ completa."
    done
    docker network inspect "$PROXY_NETWORK" >/dev/null 2>&1 \
        || die "no existe la red '$PROXY_NETWORK': preparar primero el servidor con el repositorio vps-web-server-dw."
}

ensure_users() {
    # deploy: el usuario que usa GitHub. Fuera del grupo docker (RF-19); solo podrá
    # correr deploy.sh con sudo. Sin contraseña: entra solo con su clave.
    if ! id -u "$DEPLOY_USER" >/dev/null 2>&1; then
        log "creando el usuario $DEPLOY_USER..."
        useradd --create-home --shell /bin/bash "$DEPLOY_USER"
    fi
    if getent group docker >/dev/null && grep -qw docker <<<"$(id -nG "$DEPLOY_USER")"; then
        log "sacando a $DEPLOY_USER del grupo docker..."
        gpasswd -d "$DEPLOY_USER" docker >/dev/null
    fi
    if [[ "$(passwd -S "$DEPLOY_USER" | awk '{print $2}')" != "L" ]]; then
        passwd -l "$DEPLOY_USER" >/dev/null
    fi
    ensure_ssh_dir "$DEPLOY_USER"
}

# /srv/mi-comercio con dueño root. La configuración de contenedores (compose.yml y
# mariadb) se copia solo la primera vez: después la actualiza cada despliegue (RF-24),
# y copiarla acá pisaría la de la versión activa.
install_app_dir() {
    install -d -m 750 -o root -g root "$APP_DIR" "$APP_DIR/bin" "$APP_DIR/config"

    if [[ ! -f "$APP_DIR/compose.yml" ]]; then
        log "copiando la configuración inicial a $APP_DIR..."
        install -d -m 755 -o root -g root "$APP_DIR/mariadb"
        install -m 644 -o root -g root "$SCRIPT_DIR/compose.yml" "$APP_DIR/compose.yml"
        install -m 644 -o root -g root "$SCRIPT_DIR/mariadb/50-pos.cnf" "$APP_DIR/mariadb/50-pos.cnf"
    else
        log "$APP_DIR/compose.yml ya existe: la configuración la actualiza cada despliegue."
    fi

    # Plantillas de los archivos de secretos (600), solo si no existen.
    local pair src dst
    for pair in ".env.example:.env" "backend.env.example:backend.env"; do
        src="$SCRIPT_DIR/${pair%%:*}"
        dst="$APP_DIR/${pair##*:}"
        if [[ ! -f "$dst" ]]; then
            install -m 600 -o root -g root "$src" "$dst"
            log "creado $dst desde la plantilla: completarlo siguiendo el paso 3 del runbook."
        fi
        chmod 600 "$dst"
    done

    # Corre como root. No llega con los despliegues: si GitHub pudiera reemplazarlo,
    # tendría control total del servidor (RF-19).
    if copy_if_changed "$SCRIPT_DIR/deploy.sh" "$APP_DIR/bin/deploy.sh" 755; then
        log "instalado $APP_DIR/bin/deploy.sh"
    fi
}

# sudoers (RF-19): deploy solo puede correr deploy.sh como root.
configure_sudoers() {
    local src="$SCRIPT_DIR/sudoers/app-deploy" dst=/etc/sudoers.d/app-deploy
    visudo -cf "$src" >/dev/null || die "$src no es un sudoers válido: no se instaló."
    if copy_if_changed "$src" "$dst" 440; then
        log "instalado $dst: $DEPLOY_USER solo puede correr $APP_DIR/bin/deploy.sh."
    fi
    visudo -c >/dev/null || die "la configuración de sudo quedó inválida: revisar /etc/sudoers.d/."
}

main() {
    check_system
    ensure_users
    install_app_dir
    configure_sudoers
    log "listo."
}

main "$@"
