#!/usr/bin/env bash
# Despliegue del POS en el VPS (spec 001). Lo instala provision.sh en
# /srv/pos/bin/deploy.sh con dueño root, y NO se actualiza desde GitHub: corre como
# root, y si GitHub pudiera reemplazarlo tendría control total del servidor (RF-19).
#
# El usuario deploy (GitHub Actions) solo puede correr este script con sudo. Por eso
# todo lo que llega de afuera (argumentos y stdin) se valida antes de usarlo.
#
# Uso:
#   deploy.sh init "<nombre del comercio>"   prepara .env.instance y .env.image (una vez, antes del primer despliegue)
#   deploy.sh config <sha> < config.tar.gz   recibe y valida la configuración de una versión (RF-24)
#   deploy.sh --help
#
# APP_DIR cambia la carpeta de trabajo (por defecto /srv/pos), por ejemplo para probarlo local.
# LOCK_TIMEOUT: segundos que espera si hay otro despliegue en curso (por defecto 600).

set -euo pipefail

APP_DIR="${APP_DIR:-/srv/pos}"
LOCK_TIMEOUT="${LOCK_TIMEOUT:-600}"
CONFIG_DIR="$APP_DIR/config"
NGINX_IMAGE="nginx:stable-alpine"
HTTPS_TEMPLATE="10-https.conf.template"
MAX_CONFIG_BYTES=$((5 * 1024 * 1024))

# Formatos permitidos para lo que llega de afuera.
SHA_RE='^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$'
INSTANCE_RE='^[a-z0-9][a-z0-9_-]{0,62}$'
# Únicas rutas que puede traer el tar de configuración.
TAR_MEMBER_RE='^(\./)?(compose\.yml|nginx/|nginx/templates/|nginx/templates/[A-Za-z0-9][A-Za-z0-9._-]*|mariadb/|mariadb/[A-Za-z0-9][A-Za-z0-9._-]*\.cnf)$'

usage() {
    sed -n '2,15p' "$0" | sed 's/^# \{0,1\}//'
}

log() {
    echo "deploy: $*"
}

die() {
    echo "deploy: ERROR: $*" >&2
    exit 1
}

# --- Utilidades ---------------------------------------------------------------

# Lee una variable de un archivo .env sin ejecutarlo (`source` correría cualquier
# comando escrito en el archivo, y este script corre como root). Quita comillas.
read_env() {
    local file="$1" name="$2" value
    value="$(sed -n "s/^[[:space:]]*${name}=//p" "$file" | tail -n 1)"
    value="${value%\"}"; value="${value#\"}"
    value="${value%\'}"; value="${value#\'}"
    printf '%s' "$value"
}

# Nombre del comercio → identificador de contenedores y volúmenes. Mismo resultado
# que company_slug del backend para nombres en español (acentos, ñ, espacios, símbolos).
slugify() {
    printf '%s' "$1" \
        | LC_ALL=C.UTF-8 iconv -f UTF-8 -t ASCII//TRANSLIT \
        | tr '[:upper:]' '[:lower:]' \
        | sed -E 's/[^a-z0-9]+/-/g; s/^-+//; s/-+$//'
}

validate_sha() {
    [[ "${1:-}" =~ $SHA_RE ]] || die "versión inválida: '${1:-}' (se esperaba el sha del commit)."
}

# Sale si no corrió `init`. Deja APP_INSTANCE cargado.
require_instance() {
    [[ -f "$APP_DIR/.env.instance" ]] \
        || die "falta $APP_DIR/.env.instance: correr primero 'deploy.sh init \"<nombre del comercio>\"'."
    APP_INSTANCE="$(read_env "$APP_DIR/.env.instance" APP_INSTANCE)"
    [[ "$APP_INSTANCE" =~ $INSTANCE_RE ]] \
        || die "APP_INSTANCE inválido en $APP_DIR/.env.instance: '$APP_INSTANCE'."
    local file
    for file in .env .env.image backend.env; do
        [[ -f "$APP_DIR/$file" ]] || die "falta $APP_DIR/$file."
    done
}

# Un solo despliegue a la vez (RF-17): espera al que está en curso.
take_lock() {
    exec 9>"$APP_DIR/deploy.lock"
    if ! flock -n 9; then
        log "hay otro despliegue en curso: esperando hasta ${LOCK_TIMEOUT}s..."
        flock -w "$LOCK_TIMEOUT" 9 || die "el otro despliegue no terminó en ${LOCK_TIMEOUT}s."
    fi
}

# Mismo comando que el alias `dc` del runbook. Extra: -f <compose> antes del subcomando.
dc() {
    docker compose --project-directory "$APP_DIR" \
        --env-file "$APP_DIR/.env" \
        --env-file "$APP_DIR/.env.instance" \
        --env-file "$APP_DIR/.env.image" \
        "$@"
}

# ¿Existe el certificado del dominio en el volumen letsencrypt?
# No crea el volumen si no existe (lo crea compose, con sus etiquetas).
cert_exists() {
    local domain="$1" volume="${APP_INSTANCE}_letsencrypt"
    docker volume inspect "$volume" >/dev/null 2>&1 || return 1
    docker run --rm --entrypoint test -v "$volume:/etc/letsencrypt:ro" "$NGINX_IMAGE" \
        -f "/etc/letsencrypt/live/$domain/fullchain.pem"
}

# Regla de la plantilla HTTPS: activa si y solo si existe el certificado. El repo
# siempre la trae como .disabled; sin esta regla, un despliegue apagaría HTTPS.
apply_https_rule() {
    local templates_dir="$1" domain="$2"
    local enabled="$templates_dir/$HTTPS_TEMPLATE" disabled="$templates_dir/$HTTPS_TEMPLATE.disabled"
    if cert_exists "$domain"; then
        [[ ! -f "$disabled" ]] || mv -f "$disabled" "$enabled"
    else
        [[ ! -f "$enabled" ]] || mv -f "$enabled" "$disabled"
    fi
}

# --- init -----------------------------------------------------------------------

cmd_init() {
    local name="${1:-}"
    [[ -n "$name" ]] || die "uso: deploy.sh init \"<nombre del comercio>\" (el mismo texto que COMPANY_NAME en GitHub)."
    [[ -d "$APP_DIR" ]] || die "no existe $APP_DIR: correr primero provision.sh."

    local slug
    slug="$(slugify "$name")" || die "no se pudo normalizar el nombre (¿no es UTF-8?)."
    [[ -n "$slug" ]] || die "el nombre '$name' no tiene letras ni números."
    [[ "$slug" =~ $INSTANCE_RE ]] || die "el nombre normalizado '$slug' es demasiado largo o inválido."

    local file="$APP_DIR/.env.instance" current=""
    [[ ! -f "$file" ]] || current="$(read_env "$file" APP_INSTANCE)"
    if [[ -n "$current" && "$current" != "$slug" ]]; then
        die "este servidor ya es '$current'. Para cambiar el nombre del comercio usar 'deploy.sh rename' (ver el runbook)."
    fi
    if [[ "$current" != "$slug" ]]; then
        printf 'APP_INSTANCE=%s\n' "$slug" >"$file"
        chmod 644 "$file"
        log "escrito $file: APP_INSTANCE=$slug"
    else
        log "$file ya tiene APP_INSTANCE=$slug."
    fi

    if [[ ! -f "$APP_DIR/.env.image" ]]; then
        : >"$APP_DIR/.env.image"
        chmod 644 "$APP_DIR/.env.image"
        log "creado $APP_DIR/.env.image vacío (lo completa el primer despliegue)."
    fi
    log "contenedores y volúmenes: ${slug}-<servicio>-1 y ${slug}_<volumen>."
}

# --- config ---------------------------------------------------------------------

# Revisa que el compose.yml no pida más que desplegar (RF-19): sin contenedores
# privilegiados, sin compartir red/procesos del host y sin montar rutas del host
# fuera de nginx/ y mariadb/ de APP_DIR. Recibe la salida de `docker compose config`.
check_compose_security() {
    local config="$1" forbidden
    forbidden="$(grep -nE '^[[:space:]]+(privileged: true|network_mode: host|pid: host|ipc: host|uts: host|userns_mode: host|cap_add:|devices:|security_opt:)' <<<"$config" || true)"
    [[ -z "$forbidden" ]] || die "compose.yml pide permisos sobre el host que no se aceptan:"$'\n'"$forbidden"

    local source bad=""
    while IFS= read -r source; do
        case "$source" in
            "$APP_DIR/nginx/"* | "$APP_DIR/mariadb/"*) ;;
            *) bad+="  $source"$'\n' ;;
        esac
    done < <(awk '/type: bind/ {bind=1; next} bind && /source:/ {print $2; bind=0} /type:/ {bind=0}' <<<"$config")
    [[ -z "$bad" ]] || die "compose.yml monta rutas del host que no se aceptan (solo $APP_DIR/nginx y $APP_DIR/mariadb):"$'\n'"$bad"
}

# nginx -t con las plantillas de la versión nueva, en un contenedor aparte: no toca
# el nginx que está atendiendo.
check_nginx_config() {
    local templates_dir="$1" domain="$2"
    local volume_args=()
    if docker volume inspect "${APP_INSTANCE}_letsencrypt" >/dev/null 2>&1; then
        volume_args=(-v "${APP_INSTANCE}_letsencrypt:/etc/letsencrypt:ro")
    fi
    local output
    if ! output="$(docker run --rm \
        -e "APP_DOMAIN=$domain" \
        -e "NGINX_ENVSUBST_FILTER=^APP_" \
        -v "$templates_dir:/etc/nginx/templates:ro" \
        --tmpfs /etc/nginx/conf.d \
        "${volume_args[@]}" \
        "$NGINX_IMAGE" nginx -t 2>&1)"; then
        grep -E 'nginx:|emerg|error' <<<"$output" >&2 || echo "$output" >&2
        return 1
    fi
}

cmd_config() {
    local sha="${1:-}"
    validate_sha "$sha"
    require_instance
    take_lock

    # Una sola fuente para el nombre del comercio (RF-26): la imagen.
    if grep -qE '^[[:space:]]*(export[[:space:]]+)?POS_COMPANY_NAME=' "$APP_DIR/backend.env"; then
        die "backend.env define POS_COMPANY_NAME: el nombre sale solo de COMPANY_NAME en GitHub. Quitar esa línea."
    fi

    local domain
    domain="$(read_env "$APP_DIR/.env" APP_DOMAIN)"
    [[ -n "$domain" ]] || die "APP_DOMAIN está vacío en $APP_DIR/.env."

    install -d -m 750 "$CONFIG_DIR"
    # Globales (no local): el trap corre al salir del script, fuera de esta función.
    CFG_STAGED="$CONFIG_DIR/$sha.staged"
    CFG_ARCHIVE="$(mktemp)"
    local staged="$CFG_STAGED" final="$CONFIG_DIR/$sha" archive="$CFG_ARCHIVE"
    rm -rf "$staged"
    trap 'rm -rf "$CFG_ARCHIVE" "$CFG_STAGED"' EXIT

    # 1. Recibir el tar (con tope de tamaño) y revisar su contenido ANTES de extraer:
    #    solo archivos y carpetas comunes, con nombres de la lista permitida. Un enlace
    #    simbólico o una ruta con .. permitiría escribir fuera de la carpeta.
    head -c $((MAX_CONFIG_BYTES + 1)) >"$archive"
    (($(stat -c %s "$archive") <= MAX_CONFIG_BYTES)) || die "la configuración supera $((MAX_CONFIG_BYTES / 1024 / 1024)) MB."
    local listing types names
    listing="$(tar -tvzf "$archive" 2>/dev/null)" || die "lo recibido no es un tar.gz válido."
    [[ -n "$listing" ]] || die "la configuración recibida está vacía."
    types="$(cut -c1 <<<"$listing" | sort -u | tr -d '\n')"
    [[ "$types" =~ ^[-d]+$ ]] || die "el tar trae algo que no es archivo ni carpeta (enlaces, dispositivos): rechazado."
    names="$(tar -tzf "$archive")"
    local name
    while IFS= read -r name; do
        [[ "$name" =~ $TAR_MEMBER_RE ]] || die "el tar trae una ruta no permitida: '$name'."
    done <<<"$names"

    install -d -m 755 "$staged"
    tar -xzf "$archive" -C "$staged" --no-same-owner --no-same-permissions
    find "$staged" -type d -exec chmod 755 {} +
    find "$staged" -type f -exec chmod 644 {} +
    local required
    for required in compose.yml nginx/templates/00-http.conf.template mariadb/50-pos.cnf; do
        [[ -f "$staged/$required" ]] || die "a la configuración le falta $required."
    done

    # 2. Plantilla HTTPS según exista o no el certificado (regla de init-cert.sh).
    apply_https_rule "$staged/nginx/templates" "$domain"

    # 3. compose.yml válido, con las rutas relativas resueltas contra APP_DIR (donde
    #    va a quedar), y sin pedir permisos sobre el host.
    local compose_config
    compose_config="$(dc -f "$staged/compose.yml" config 2>&1)" \
        || die "compose.yml inválido:"$'\n'"$compose_config"
    check_compose_security "$compose_config"

    # 4. nginx -t con las plantillas nuevas.
    check_nginx_config "$staged/nginx/templates" "$domain" \
        || die "nginx rechazó las plantillas de la versión $sha: no se aplica nada."

    rm -rf "$final"
    mv "$staged" "$final"
    trap 'rm -f "$CFG_ARCHIVE"' EXIT
    log "configuración de $sha validada en $final."
}

# --- Principal ----------------------------------------------------------------

main() {
    local cmd="${1:-}"
    [[ $# -eq 0 ]] || shift
    case "$cmd" in
        init) cmd_init "$@" ;;
        config) cmd_config "$@" ;;
        -h | --help | help) usage ;;
        "") usage >&2; exit 1 ;;
        *) usage >&2; die "subcomando desconocido: $cmd" ;;
    esac
}

main "$@"
