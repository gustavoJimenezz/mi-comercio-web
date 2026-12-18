#!/usr/bin/env bash
# Preparación inicial del VPS (spec 001). Se corre como root en un Debian o Ubuntu
# recién instalado, desde la copia de deploy/ que subió el operador:
#
#   sudo bash deploy/provision.sh [--ssh-endurecido] [--puerto-ssh <N>]...
#
# Por ahora el operador administra como root con la contraseña de DonWeb (spec 001,
# RF-7, decisión del operador del 2026-12-17): sin opciones, el script NO toca la
# configuración de SSH ni crea el usuario operador. --ssh-endurecido crea operador
# (sudo con contraseña), le copia las claves de root y deja SSH solo con clave, sin
# root ni contraseñas. Es la deuda técnica DT-1 (docs/DEUDA-TECNICA.md).
# El usuario deploy (GitHub) se crea siempre, con la contraseña bloqueada: entra
# solo con su clave, en los dos modos.
#
# El firewall deja entrar a los puertos en los que escucha SSH, que detecta solo
# (en DonWeb, 22 y 5189), y al de la sesión SSH desde la que se corre el script.
# --puerto-ssh <N> suma un puerto (se puede repetir). Si no encuentra ninguno,
# corta sin tocar el firewall.
#
# Se puede volver a correr sin romper nada: cada paso verifica si ya está hecho.
# Volver a correrlo es la forma de actualizar lo que NO llega con cada despliegue
# (deploy.sh, init-cert.sh, daemon.json, temporizador, firewall y SSH).
#
# Parte 1 (base): Docker, rotación de logs, zona horaria, swap, usuarios y /srv/mi-comercio.
# Parte 2 (seguridad y servicios): firewall, SSH, sudoers, temporizador y limpieza.
#
# Los secretos no los crea este script: .env y backend.env los completa el operador
# siguiendo el runbook (RF-8).

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_DIR="/srv/mi-comercio"
HOST_TZ="America/Argentina/Buenos_Aires"
SWAP_FILE="/swapfile"
SWAP_SIZE_MB=1024
SWAPPINESS=10
OPERATOR_USER="operador"
DEPLOY_USER="deploy"
# true con --ssh-endurecido (ver la cabecera).
HARDEN_SSH=false
# Puertos de SSH pasados con --puerto-ssh, además de los que se detectan.
EXTRA_SSH_PORTS=()

log() {
    echo "provision: $*"
}

warn() {
    echo "provision: AVISO: $*" >&2
}

die() {
    echo "provision: ERROR: $*" >&2
    exit 1
}

# --- Utilidades ---------------------------------------------------------------

APT_UPDATED=false

apt_update_once() {
    if [[ "$APT_UPDATED" == false ]]; then
        apt-get update -q
        APT_UPDATED=true
    fi
}

pkg_installed() {
    dpkg-query -W -f='${Status}' "$1" 2>/dev/null | grep -q "install ok installed"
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

# --- Parte 1: base ------------------------------------------------------------

check_system() {
    [[ $EUID -eq 0 ]] || die "correr como root: sudo bash $0"
    [[ -r /etc/os-release ]] || die "no se encontró /etc/os-release."
    local os_id
    os_id="$(. /etc/os-release && echo "$ID")"
    case "$os_id" in
        debian | ubuntu) ;;
        *) die "solo Debian o Ubuntu (detectado: $os_id)." ;;
    esac

    local file
    for file in docker/daemon.json deploy.sh init-cert.sh compose.yml mariadb/50-pos.cnf \
        nginx/templates/00-http.conf.template nginx/templates/10-https.conf.template.disabled \
        .env.example backend.env.example nftables/app_filter.nft sudoers/app-deploy ssh/10-app.conf \
        systemd/app-firewall.service systemd/app-certbot-renew.service systemd/app-certbot-renew.timer; do
        [[ -f "$SCRIPT_DIR/$file" ]] || die "falta $SCRIPT_DIR/$file: copiar la carpeta deploy/ completa."
    done
}

# Docker Engine y compose desde el repositorio oficial de Docker (versión al día de
# compose v2 en cualquier distro), más nftables y curl. Docker arranca al bootear (RF-20).
# Sin docker-buildx-plugin: en el VPS no se construyen imágenes (RF-18).
install_packages() {
    local os_id codename arch repo_line repo_file="/etc/apt/sources.list.d/docker.list"
    os_id="$(. /etc/os-release && echo "$ID")"
    codename="$(. /etc/os-release && echo "${UBUNTU_CODENAME:-$VERSION_CODENAME}")"
    arch="$(dpkg --print-architecture)"
    repo_line="deb [arch=$arch signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/$os_id $codename stable"

    export DEBIAN_FRONTEND=noninteractive

    # sudo: lo necesitan el sudoers de deploy y visudo, y una imagen mínima puede no traerlo.
    local base_pkgs=(ca-certificates curl nftables sudo)
    local missing=() pkg
    for pkg in "${base_pkgs[@]}"; do
        pkg_installed "$pkg" || missing+=("$pkg")
    done
    if ((${#missing[@]} > 0)); then
        log "instalando ${missing[*]}..."
        apt_update_once
        apt-get install -y -q --no-install-recommends "${missing[@]}"
    fi

    if [[ ! -s /etc/apt/keyrings/docker.asc ]]; then
        log "agregando la clave del repositorio de Docker..."
        install -m 0755 -d /etc/apt/keyrings
        curl -fsSL "https://download.docker.com/linux/$os_id/gpg" -o /etc/apt/keyrings/docker.asc
        chmod a+r /etc/apt/keyrings/docker.asc
    fi
    if [[ ! -f "$repo_file" ]] || [[ "$(cat "$repo_file")" != "$repo_line" ]]; then
        log "configurando el repositorio de Docker ($os_id $codename)..."
        echo "$repo_line" >"$repo_file"
        APT_UPDATED=false
    fi

    local docker_pkgs=(docker-ce docker-ce-cli containerd.io docker-compose-plugin)
    missing=()
    for pkg in "${docker_pkgs[@]}"; do
        pkg_installed "$pkg" || missing+=("$pkg")
    done
    if ((${#missing[@]} > 0)); then
        log "instalando ${missing[*]}..."
        apt_update_once
        apt-get install -y -q "${missing[@]}"
    else
        log "Docker y compose ya están instalados."
    fi

    if ! systemctl is-enabled --quiet docker; then
        systemctl enable docker
    fi
    if ! systemctl is-active --quiet docker; then
        systemctl start docker
    fi
}

# Rotación de logs de los contenedores (RF-22): json-file, 10 MB x 3 archivos.
# Docker la aplica a los contenedores que se crean después del cambio.
configure_docker_daemon() {
    install -d -m 755 /etc/docker
    if copy_if_changed "$SCRIPT_DIR/docker/daemon.json" /etc/docker/daemon.json 644; then
        log "daemon.json actualizado: reiniciando Docker (los contenedores con restart vuelven solos)..."
        systemctl restart docker
    else
        log "daemon.json ya está al día."
    fi
}

# Hora de Argentina en el host (RF-9): la usan el temporizador de renovación y los logs.
set_timezone() {
    if [[ "$(timedatectl show -p Timezone --value)" != "$HOST_TZ" ]]; then
        log "zona horaria: $HOST_TZ"
        timedatectl set-timezone "$HOST_TZ"
    else
        log "la zona horaria ya es $HOST_TZ."
    fi
}

# 1 GB de swap para absorber picos (importación grande, docker load durante la venta)
# sin que el sistema mate a MariaDB. swappiness bajo: se usa solo cuando hace falta.
ensure_swap() {
    if swapon --show=NAME --noheadings | grep -qx "$SWAP_FILE"; then
        log "el swap $SWAP_FILE ya está activo."
    else
        local current_mb
        current_mb="$(free -m | awk '/^Swap:/ {print $2}')"
        if ((current_mb >= SWAP_SIZE_MB)); then
            log "el sistema ya tiene ${current_mb} MB de swap: no se crea $SWAP_FILE."
        else
            if [[ ! -f "$SWAP_FILE" ]]; then
                log "creando swap de ${SWAP_SIZE_MB} MB en $SWAP_FILE..."
                fallocate -l "${SWAP_SIZE_MB}M" "$SWAP_FILE" \
                    || dd if=/dev/zero of="$SWAP_FILE" bs=1M count="$SWAP_SIZE_MB" status=none
                chmod 600 "$SWAP_FILE"
                mkswap "$SWAP_FILE" >/dev/null
            fi
            swapon "$SWAP_FILE"
        fi
    fi

    if swapon --show=NAME --noheadings | grep -qx "$SWAP_FILE" \
        && ! grep -qE "^${SWAP_FILE}[[:space:]]" /etc/fstab; then
        echo "$SWAP_FILE none swap sw 0 0" >>/etc/fstab
    fi

    local sysctl_file="/etc/sysctl.d/60-app-swap.conf"
    if [[ "$(cat "$sysctl_file" 2>/dev/null)" != "vm.swappiness=$SWAPPINESS" ]]; then
        echo "vm.swappiness=$SWAPPINESS" >"$sysctl_file"
    fi
    if [[ "$(sysctl -n vm.swappiness)" != "$SWAPPINESS" ]]; then
        sysctl -q -w "vm.swappiness=$SWAPPINESS"
    fi
}

# operador: solo con --ssh-endurecido (DT-1). Sin la opción se administra como root.
ensure_operator() {
    # operador: administra el servidor con sudo (pide su contraseña). No va al grupo
    # docker, que equivale a root sin contraseña.
    if ! id -u "$OPERATOR_USER" >/dev/null 2>&1; then
        log "creando el usuario $OPERATOR_USER..."
        useradd --create-home --shell /bin/bash "$OPERATOR_USER"
    fi
    if ! id -nG "$OPERATOR_USER" | grep -qw sudo; then
        usermod -aG sudo "$OPERATOR_USER"
    fi
    ensure_ssh_dir "$OPERATOR_USER"

    # Si el operador todavía no tiene clave, se copian las de root (las que se cargaron
    # al crear el VPS): sin clave no podría entrar cuando la parte 2 desactive root.
    local op_keys
    op_keys="$(home_of "$OPERATOR_USER")/.ssh/authorized_keys"
    if [[ ! -s "$op_keys" && -s /root/.ssh/authorized_keys ]]; then
        log "copiando las claves SSH de root a $OPERATOR_USER..."
        install -m 600 -o "$OPERATOR_USER" -g "$OPERATOR_USER" /root/.ssh/authorized_keys "$op_keys"
    fi
    if [[ ! -s "$op_keys" ]]; then
        warn "$OPERATOR_USER no tiene ninguna clave SSH en $op_keys. Cargarla antes de cerrar la sesión."
    fi

    # sudo pide la contraseña del operador: una clave SSH robada sola no da root.
    local op_status
    op_status="$(passwd -S "$OPERATOR_USER" | awk '{print $2}')"
    if [[ "$op_status" != "P" ]]; then
        if [[ -t 0 ]]; then
            log "definir la contraseña de $OPERATOR_USER (la pide sudo):"
            passwd "$OPERATOR_USER"
        else
            warn "$OPERATOR_USER no tiene contraseña: correr 'passwd $OPERATOR_USER' para poder usar sudo."
        fi
    fi
}

ensure_users() {
    # deploy: el usuario que usa GitHub. Fuera del grupo docker (RF-19); solo podrá
    # correr deploy.sh con sudo (parte 2). Sin contraseña: entra solo con su clave.
    if ! id -u "$DEPLOY_USER" >/dev/null 2>&1; then
        log "creando el usuario $DEPLOY_USER..."
        useradd --create-home --shell /bin/bash "$DEPLOY_USER"
    fi
    if getent group docker >/dev/null && id -nG "$DEPLOY_USER" | grep -qw docker; then
        log "sacando a $DEPLOY_USER del grupo docker..."
        gpasswd -d "$DEPLOY_USER" docker >/dev/null
    fi
    if [[ "$(passwd -S "$DEPLOY_USER" | awk '{print $2}')" != "L" ]]; then
        passwd -l "$DEPLOY_USER" >/dev/null
    fi
    ensure_ssh_dir "$DEPLOY_USER"
}

# /srv/mi-comercio con dueño root. La configuración de contenedores (compose.yml, nginx,
# mariadb) se copia solo la primera vez: después la actualiza cada despliegue (RF-24),
# y copiarla acá pisaría la de la versión activa.
install_app_dir() {
    install -d -m 750 -o root -g root "$APP_DIR" "$APP_DIR/bin" "$APP_DIR/config"

    if [[ ! -f "$APP_DIR/compose.yml" ]]; then
        log "copiando la configuración inicial a $APP_DIR..."
        install -d -m 755 -o root -g root "$APP_DIR/nginx" "$APP_DIR/nginx/templates" "$APP_DIR/mariadb"
        install -m 644 -o root -g root "$SCRIPT_DIR/compose.yml" "$APP_DIR/compose.yml"
        install -m 644 -o root -g root "$SCRIPT_DIR/mariadb/50-pos.cnf" "$APP_DIR/mariadb/50-pos.cnf"
        install -m 644 -o root -g root "$SCRIPT_DIR"/nginx/templates/* "$APP_DIR/nginx/templates/"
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

    # Scripts que corren como root. No llegan con los despliegues: si GitHub pudiera
    # reemplazarlos, tendría control total del servidor (RF-19).
    local script
    for script in deploy.sh init-cert.sh; do
        if copy_if_changed "$SCRIPT_DIR/$script" "$APP_DIR/bin/$script" 755; then
            log "instalado $APP_DIR/bin/$script"
        fi
    done
}

# --- Parte 2: seguridad y servicios -----------------------------------------

SYSTEMD_CHANGED=false

install_unit() {
    if copy_if_changed "$SCRIPT_DIR/systemd/$1" "/etc/systemd/system/$1" 644; then
        log "instalada la unidad $1"
        SYSTEMD_CHANGED=true
    fi
}

reload_systemd_if_changed() {
    if [[ "$SYSTEMD_CHANGED" == true ]]; then
        systemctl daemon-reload
        SYSTEMD_CHANGED=false
    fi
}

# Firewall (RF-6): tabla propia inet app_filter, sin vaciar todo el ruleset de nftables (borraría las
# reglas de Docker). Entra solo SSH, HTTP y HTTPS. app-firewall.service la carga al bootear.
is_port() {
    [[ "$1" =~ ^[0-9]{1,5}$ ]] && (("10#$1" >= 1 && "10#$1" <= 65535))
}

# Puertos en los que se puede entrar por SSH, uno por línea, ordenados y sin repetir.
# Junta varias fuentes porque ninguna alcanza sola: en Ubuntu 24.04 SSH puede
# arrancar por ssh.socket (escucha systemd, no sshd), y el proveedor puede haber
# agregado puertos por fuera de sshd_config. Ante la duda, sobra un puerto abierto
# antes que quedar afuera del servidor.
detect_ssh_ports() {
    {
        # 1. La configuración efectiva de sshd.
        if command -v sshd >/dev/null; then
            sshd -T 2>/dev/null | awk '$1 == "port" { print $2 }' || true
        fi
        # 2. Los puertos donde escucha el proceso sshd.
        if command -v ss >/dev/null; then
            ss -Hltnp 2>/dev/null | awk '/"sshd"/ { n = split($4, a, ":"); print a[n] }' || true
        fi
        # 3. Los de ssh.socket, si SSH arranca por activación de sockets.
        if systemctl is-active --quiet ssh.socket 2>/dev/null; then
            systemctl show -p Listen --value ssh.socket 2>/dev/null \
                | grep -oE ':[0-9]+ \(Stream\)' | grep -oE '[0-9]+' || true
        fi
        # 4. El de la sesión desde la que se corre el script: nunca dejarla afuera.
        if [[ -n "${SSH_CONNECTION:-}" ]]; then
            awk '{ print $4 }' <<<"$SSH_CONNECTION"
        fi
        # 5. Los que pasó el operador.
        if ((${#EXTRA_SSH_PORTS[@]} > 0)); then
            printf '%s\n' "${EXTRA_SSH_PORTS[@]}"
        fi
    } | while read -r port; do
        if is_port "$port"; then echo "$((10#$port))"; fi
    done | sort -nu
}

configure_firewall() {
    local template="$SCRIPT_DIR/nftables/app_filter.nft" ports list rules
    ports="$(detect_ssh_ports)"
    [[ -n "$ports" ]] \
        || die "no se encontró en qué puerto escucha SSH: no se tocó el firewall. Indicarlo con --puerto-ssh <N>."
    list="$(paste -sd, <<<"$ports" | sed 's/,/, /g')"
    if [[ -z "${SSH_CONNECTION:-}" ]]; then
        warn "no se corre desde una sesión SSH: no se puede confirmar el puerto que usa el operador. Puertos de SSH detectados: $list."
    fi

    rules="$(mktemp)"
    sed "s/@SSH_PORTS@/$list/" "$template" >"$rules"
    if grep -q '@SSH_PORTS@' "$rules" || ! nft -c -f "$rules"; then
        rm -f "$rules"
        die "las reglas generadas desde $template no son válidas: no se aplicó nada."
    fi

    install -d -m 755 /etc/nftables.d
    copy_if_changed "$rules" /etc/nftables.d/app_filter.nft 644 || true
    rm -f "$rules"
    install_unit app-firewall.service
    reload_systemd_if_changed

    if ! systemctl is-enabled --quiet app-firewall.service; then
        systemctl enable app-firewall.service
    fi
    # Cargar siempre: reemplaza solo la tabla app_filter, en una transacción.
    nft -f /etc/nftables.d/app_filter.nft
    log "firewall activo: entrada solo a SSH ($list), 80 y 443 (nft list table inet app_filter)."
}

# SSH (RF-7): solo con clave, sin root ni contraseñas, solo operador y deploy.
# Antes de tocar nada verifica que el operador pueda seguir entrando y usando sudo.
configure_ssh() {
    if [[ "$HARDEN_SSH" != true ]]; then
        log "SSH sin cambios: se sigue administrando como root con contraseña (RF-7). Endurecerlo es la deuda técnica DT-1: provision.sh --ssh-endurecido."
        return 0
    fi
    local op_keys
    op_keys="$(home_of "$OPERATOR_USER")/.ssh/authorized_keys"
    [[ -s "$op_keys" ]] \
        || die "$OPERATOR_USER no tiene claves SSH en $op_keys: no se toca sshd para no quedar afuera del VPS."
    [[ "$(passwd -S "$OPERATOR_USER" | awk '{print $2}')" == "P" ]] \
        || die "$OPERATOR_USER no tiene contraseña (la pide sudo): correr 'passwd $OPERATOR_USER' y volver a correr provision.sh."

    local dropin=/etc/ssh/sshd_config.d/10-app.conf backup=""
    install -d -m 755 /etc/ssh/sshd_config.d
    if [[ -f "$dropin" ]]; then
        backup="$(mktemp)"
        cp -p "$dropin" "$backup"
    fi
    if ! copy_if_changed "$SCRIPT_DIR/ssh/10-app.conf" "$dropin" 644; then
        log "la configuración de SSH ya está al día."
        [[ -z "$backup" ]] || rm -f "$backup"
        return 0
    fi

    # Validar antes de recargar: una configuración rota dejaría sshd sin arrancar.
    if ! sshd -t; then
        if [[ -n "$backup" ]]; then mv "$backup" "$dropin"; else rm -f "$dropin"; fi
        die "sshd rechazó la configuración nueva: se dejó la anterior."
    fi
    [[ -z "$backup" ]] || rm -f "$backup"

    # Confirmar que los valores quedaron efectivos (otro archivo podría ganarles).
    local effective
    effective="$(sshd -T 2>/dev/null)"
    local expected
    for expected in "permitrootlogin no" "passwordauthentication no" "kbdinteractiveauthentication no"; do
        grep -qx "$expected" <<<"$effective" \
            || die "sshd no tomó '$expected': revisar /etc/ssh/sshd_config y sshd_config.d/."
    done
    grep -qix "allowusers $OPERATOR_USER" <<<"$effective" && grep -qix "allowusers $DEPLOY_USER" <<<"$effective" \
        || die "sshd no tomó 'AllowUsers $OPERATOR_USER $DEPLOY_USER'."

    if systemctl is-active --quiet ssh; then
        systemctl reload ssh
    fi
    warn "SSH ya no acepta root ni contraseñas. NO cerrar esta sesión hasta probar en otra terminal: ssh $OPERATOR_USER@<dominio> y sudo -v."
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

# Renovación del certificado (RF-3). El servicio se saltea solo hasta que exista
# .env.instance (después de `deploy.sh init`).
configure_cert_renewal() {
    install_unit app-certbot-renew.service
    install_unit app-certbot-renew.timer
    reload_systemd_if_changed
    if ! systemctl is-enabled --quiet app-certbot-renew.timer; then
        systemctl enable app-certbot-renew.timer
    fi
    if ! systemctl is-active --quiet app-certbot-renew.timer; then
        systemctl start app-certbot-renew.timer
    fi
}

# Paquetes descargados por apt: no hacen falta y ocupan disco (RF-22).
clean_apt() {
    apt-get clean
}

# --- Principal ----------------------------------------------------------------

usage() {
    sed -n '2,/^$/s/^# \{0,1\}//p' "$0"
}

parse_args() {
    while (($# > 0)); do
        case "$1" in
            --ssh-endurecido) HARDEN_SSH=true ;;
            --puerto-ssh)
                (($# >= 2)) || die "--puerto-ssh necesita un número de puerto."
                is_port "$2" || die "puerto SSH inválido: $2 (tiene que ser un número de 1 a 65535)."
                EXTRA_SSH_PORTS+=("$2")
                shift
                ;;
            -h | --help) usage; exit 0 ;;
            *) die "opción desconocida: $1 (ver --help)" ;;
        esac
        shift
    done
}

main() {
    parse_args "$@"
    check_system

    # Parte 1: base
    install_packages
    configure_docker_daemon
    set_timezone
    ensure_swap
    if [[ "$HARDEN_SSH" == true ]]; then
        ensure_operator
    fi
    ensure_users
    install_app_dir

    # Parte 2: seguridad y servicios
    configure_firewall
    configure_sudoers
    configure_cert_renewal
    configure_ssh  # al final: es el único paso que puede dejar afuera al operador
    clean_apt

    log "listo."
}

# Solo corre si se ejecuta, no si se carga con `source` (permite probar funciones sueltas).
if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
    main "$@"
fi
