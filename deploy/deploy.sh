#!/usr/bin/env bash
# Despliegue del POS en el VPS (spec 001). Lo instala provision.sh en
# /srv/mi-comercio/bin/deploy.sh con dueño root, y NO se actualiza desde GitHub: corre como
# root, y si GitHub pudiera reemplazarlo tendría control total del servidor (RF-19).
#
# El usuario deploy (GitHub Actions) solo puede correr este script con sudo. Por eso
# todo lo que llega de afuera (argumentos y stdin) se valida antes de usarlo.
#
# Uso:
#   deploy.sh init "<nombre del comercio>"   prepara .env.instance y .env.image (una vez, antes del primer despliegue)
#   deploy.sh config <sha> < config.tar.gz   recibe y valida la configuración de una versión (RF-24)
#   deploy.sh deploy <sha> < imagen.tar.gz   carga la imagen mi-comercio:<sha>, migra y la pone en marcha
#   deploy.sh rollback <sha> [--downgrade <revisión>]
#                                            vuelve a una versión anterior que siga en el servidor (RF-15)
#   deploy.sh rename <sha>                   aplica un cambio de nombre del comercio (RF-26)
#   deploy.sh status                         versión activa, imágenes, contenedores y volúmenes viejos
#   deploy.sh --help
#
# Orden en cada despliegue: primero `config <sha>`, después `deploy <sha>`. Quedan
# en el servidor las 3 últimas versiones recibidas (imagen y configuración), incluida
# la activa: son las que acepta `rollback`.
#
# ATENCIÓN, rollback --downgrade: corre `alembic downgrade <revisión>` con la imagen
# activa ANTES de volver atrás. Un downgrade puede BORRAR DATOS (columnas o tablas
# nuevas, con lo que se cargó en ellas) y no hay respaldos. Sin --downgrade, la vuelta
# atrás solo funciona si la versión anterior conoce la revisión actual de la base.
#
# APP_DIR cambia la carpeta de trabajo (por defecto /srv/mi-comercio), por ejemplo para probarlo local.
# LOCK_TIMEOUT: segundos que espera si hay otro despliegue en curso (por defecto 600).
# HEALTH_TIMEOUT: segundos que espera a que la app responda (por defecto 30).

set -euo pipefail

APP_DIR="${APP_DIR:-/srv/mi-comercio}"
LOCK_TIMEOUT="${LOCK_TIMEOUT:-600}"
CONFIG_DIR="$APP_DIR/config"
NGINX_IMAGE="nginx:stable-alpine"
HTTPS_TEMPLATE="10-https.conf.template"
MAX_CONFIG_BYTES=$((5 * 1024 * 1024))
HEALTH_TIMEOUT="${HEALTH_TIMEOUT:-30}"
IMAGE_REPO="mi-comercio"
MAX_IMAGE_BYTES=$((2 * 1024 * 1024 * 1024))
KEEP_VERSIONS=3
# Volúmenes del proyecto (compose.yml) e imagen auxiliar para copiarlos en `rename`:
# ya está en el servidor, así que no hace falta bajar nada.
VOLUMES=(db_data avatars letsencrypt certbot_webroot)
HELPER_IMAGE="mariadb:10.11"
REV_RE='^[A-Za-z0-9][A-Za-z0-9_.+-]{0,63}$'

# Formatos permitidos para lo que llega de afuera.
SHA_RE='^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$'
INSTANCE_RE='^[a-z0-9][a-z0-9_-]{0,62}$'
# Ruta base del POS (APP_BASE_PATH de .env, RF-27): /, minúsculas, números y guiones,
# sin barra final. Va dentro de las plantillas de nginx, incluso en una expresión
# regular, así que no se acepta ningún otro carácter.
BASE_PATH_RE='^/[a-z0-9][a-z0-9-]{0,62}$'
# Únicas rutas que puede traer el tar de configuración.
TAR_MEMBER_RE='^(\./)?(compose\.yml|nginx/|nginx/templates/|nginx/templates/[A-Za-z0-9][A-Za-z0-9._-]*|mariadb/|mariadb/[A-Za-z0-9][A-Za-z0-9._-]*\.cnf)$'

# Imprime el comentario del principio del script (hasta la primera línea sin #).
usage() {
    awk 'NR == 1 { next } /^#/ { sub(/^# ?/, ""); print; next } { exit }' "$0"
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
    local templates_dir="$1" domain="$2" base_path="$3"
    local volume_args=()
    if docker volume inspect "${APP_INSTANCE}_letsencrypt" >/dev/null 2>&1; then
        volume_args=(-v "${APP_INSTANCE}_letsencrypt:/etc/letsencrypt:ro")
    fi
    local output
    if ! output="$(docker run --rm \
        -e "APP_DOMAIN=$domain" \
        -e "APP_BASE_PATH=$base_path" \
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
    # Una sola fuente para la URL pública (RF-27): compose.yml la arma con .env.
    if grep -qE '^[[:space:]]*(export[[:space:]]+)?PUBLIC_BASE_URL=' "$APP_DIR/backend.env"; then
        die "backend.env define PUBLIC_BASE_URL: compose.yml la arma con APP_DOMAIN y APP_BASE_PATH de .env. Quitar esa línea."
    fi

    read_domain
    local domain="$DOMAIN" base_path="$BASE_PATH"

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
    check_nginx_config "$staged/nginx/templates" "$domain" "$base_path" \
        || die "nginx rechazó las plantillas de la versión $sha: no se aplica nada."

    rm -rf "$final"
    mv "$staged" "$final"
    trap 'rm -f "$CFG_ARCHIVE"' EXIT
    log "configuración de $sha validada en $final."
}

# --- deploy ---------------------------------------------------------------------

# Recibe por stdin el `docker save | gzip` y lo carga. Antes de cargarlo revisa que
# traiga solo el tag mi-comercio:<sha>: `docker load` pisa cualquier tag que venga en el
# archivo, y una imagen llamada nginx:stable-alpine o mariadb:10.11 reemplazaría a
# las oficiales que usa el servidor.
receive_image() {
    local ref="$1"
    # En disco (APP_DIR), no en /tmp: en algunos sistemas /tmp está en memoria.
    DEPLOY_ARCHIVE="$(mktemp -p "$APP_DIR" .imagen.XXXXXX)"
    trap 'rm -f "$DEPLOY_ARCHIVE"' EXIT

    log "recibiendo la imagen $ref..."
    head -c $((MAX_IMAGE_BYTES + 1)) >"$DEPLOY_ARCHIVE"
    local size
    size="$(stat -c %s "$DEPLOY_ARCHIVE")"
    ((size > 0)) || die "no llegó ninguna imagen por stdin."
    ((size <= MAX_IMAGE_BYTES)) || die "la imagen supera $((MAX_IMAGE_BYTES / 1024 / 1024)) MB."

    local manifest tags
    manifest="$(tar -xzOf "$DEPLOY_ARCHIVE" manifest.json 2>/dev/null)" \
        || die "lo recibido no es una imagen de 'docker save' comprimida con gzip."
    tags="$(grep -o '"RepoTags":\[[^]]*\]' <<<"$manifest" || true)"
    [[ "$tags" == "\"RepoTags\":[\"$ref\"]" ]] \
        || die "la imagen tiene que traer solo el tag $ref, y trae: ${tags:-ninguno}."
    # Formato OCI (Docker 25+): el nombre también va en index.json.
    local index names
    if index="$(tar -xzOf "$DEPLOY_ARCHIVE" index.json 2>/dev/null)"; then
        names="$(grep -o '"io.containerd.image.name":"[^"]*"' <<<"$index" | sort -u || true)"
        [[ -z "$names" || "$names" == "\"io.containerd.image.name\":\"docker.io/library/$ref\"" ]] \
            || die "index.json de la imagen trae otros nombres: $names"
    fi

    docker load -q -i "$DEPLOY_ARCHIVE" >/dev/null || die "docker load falló."
    rm -f "$DEPLOY_ARCHIVE"
    docker image inspect "$ref" >/dev/null 2>&1 || die "después de cargarla no existe la imagen $ref."
}

# Nombre normalizado que trae la imagen, con la misma función del backend (RF-26).
image_instance() {
    docker run --rm --network none --entrypoint python3 "$1" -c \
        'from infrastructure.web.company import company_slug, get_company_name; print(company_slug(get_company_name()))'
}

# Copia la configuración de una versión sobre APP_DIR. Solo copia lo que cambió y
# deja en CHANGED_COMPOSE, CHANGED_NGINX y CHANGED_MARIADB (0 o 1) qué fue.
apply_config() {
    local src="$1" part
    CHANGED_COMPOSE=0 CHANGED_NGINX=0 CHANGED_MARIADB=0
    if ! cmp -s "$src/compose.yml" "$APP_DIR/compose.yml"; then
        CHANGED_COMPOSE=1
        install -m 644 "$src/compose.yml" "$APP_DIR/compose.yml.new"
        mv -f "$APP_DIR/compose.yml.new" "$APP_DIR/compose.yml"
    fi
    # Carpetas enteras, para que también se borren los archivos que ya no están.
    # Los contenedores que las montan se recrean (paso 5 y 9 de `deploy`).
    for part in nginx/templates mariadb; do
        diff -rq "$src/$part" "$APP_DIR/$part" >/dev/null 2>&1 && continue
        case "$part" in
            nginx/templates) CHANGED_NGINX=1 ;;
            mariadb) CHANGED_MARIADB=1 ;;
        esac
        rm -rf "$APP_DIR/$part.new"
        cp -r "$src/$part" "$APP_DIR/$part.new"
        rm -rf "$APP_DIR/$part"
        mv "$APP_DIR/$part.new" "$APP_DIR/$part"
    done
    log "configuración aplicada desde $src (compose.yml: $CHANGED_COMPOSE, nginx: $CHANGED_NGINX, mariadb: $CHANGED_MARIADB)."
}

# Si cambió 50-pos.cnf, recrea MariaDB (el archivo se monta suelto: hay que volver a
# montarlo) y espera a que esté sana.
restart_mariadb_if_changed() {
    ((CHANGED_MARIADB)) || return 0
    log "cambió la configuración de MariaDB: reiniciándola..."
    dc up -d --wait --wait-timeout 180 --force-recreate mariadb
}

write_image_tag() {
    printf 'APP_IMAGE_TAG=%s\n' "$1" >"$APP_DIR/.env.image.new"
    chmod 644 "$APP_DIR/.env.image.new"
    mv -f "$APP_DIR/.env.image.new" "$APP_DIR/.env.image"
}

# Espera hasta HEALTH_TIMEOUT segundos a que la app responda dentro de su contenedor.
# GET /api/auth/device responde 200 sin sesión (API-CONTRACT.md).
wait_healthy() {
    local deadline=$((SECONDS + HEALTH_TIMEOUT))
    while ((SECONDS < deadline)); do
        if dc exec -T app python3 -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/auth/device', timeout=3)" >/dev/null 2>&1; then
            return 0
        fi
        sleep 2
    done
    return 1
}

# Migración fallida: vuelve a la configuración y la imagen anteriores (RF-15). La
# versión anterior solo arranca si la migración no llegó a aplicarse; si quedó a
# medias, su `migrate` falla y la app no arranca (runbook: «Migración fallida»).
recover_previous() {
    local prev="$1" domain="$2"
    if [[ -z "$prev" ]]; then
        log "es el primer despliegue: no hay versión anterior a la cual volver."
        return
    fi
    if [[ -d "$CONFIG_DIR/$prev" ]]; then
        apply_https_rule "$CONFIG_DIR/$prev/nginx/templates" "$domain"
        apply_config "$CONFIG_DIR/$prev"
        restart_mariadb_if_changed || true
    else
        log "no está config/$prev: queda la configuración nueva."
    fi
    log "levantando la versión anterior ($prev)..."
    if dc up -d app && wait_healthy; then
        log "la app volvió a la versión $prev."
    else
        log "la versión $prev tampoco arranca: seguir el runbook («Migración fallida»)."
    fi
}

# Si cambió compose.yml, recrea los servicios que cambiaron; si cambiaron las
# plantillas, recrea nginx. nginx siempre queda levantado: en el primer despliegue
# (o después de `rename`) puede no estar corriendo (RF-24).
finish_config() {
    if ((CHANGED_COMPOSE)); then
        log "cambió compose.yml: recreando los servicios que cambiaron..."
        dc up -d --remove-orphans
    fi
    if ((CHANGED_NGINX)); then
        log "cambiaron las plantillas de nginx: recreando nginx..."
        dc up -d --force-recreate nginx
    else
        dc up -d nginx
    fi
}

# Pasos comunes a deploy, rollback y rename, con la imagen ya cargada y el nombre
# verificado: para la app, aplica config/<sha>, migra, levanta y espera la salud.
# Si la migración falla y recover=1, vuelve a PREV. Ante cualquier falla sale (die).
activate_version() {
    local sha="$1" prev="$2" domain="$3" recover="$4"
    log "activando $sha (versión activa: ${prev:-ninguna})."

    # Corte: se para la app (aceptado por la spec).
    dc stop app

    # Configuración de esa versión. La plantilla HTTPS se vuelve a evaluar por si
    # el certificado apareció después de `config`.
    apply_https_rule "$CONFIG_DIR/$sha/nginx/templates" "$domain"
    apply_config "$CONFIG_DIR/$sha"
    restart_mariadb_if_changed

    # Migración (RF-14). Con una versión vieja, `upgrade head` no hace nada si la
    # base está en su head, y falla si la base tiene revisiones que no conoce.
    log "migrando la base con $IMAGE_REPO:$sha..."
    if ! APP_IMAGE_TAG="$sha" dc run --rm -T migrate; then
        ((recover)) && recover_previous "$prev" "$domain"
        die "la migración con $sha falló: la versión $sha no quedó activa. Si es una vuelta atrás, la base puede tener revisiones que $sha no conoce: ver 'rollback --downgrade' en el runbook."
    fi

    # App y chequeo de salud (RF-16).
    write_image_tag "$sha"
    dc up -d app
    if ! wait_healthy; then
        dc logs --tail 40 app >&2 || true
        die "la app con $sha no respondió en ${HEALTH_TIMEOUT}s. Volver atrás con 'deploy.sh rollback <sha anterior>' (runbook)."
    fi
    log "la app responde con $sha."
    finish_config
}

# Exige que la versión esté en el servidor (imagen y configuración) y que la imagen
# tenga el nombre del comercio de este servidor (RF-26).
require_version() {
    local sha="$1"
    docker image inspect "$IMAGE_REPO:$sha" >/dev/null 2>&1 \
        || die "no está la imagen $IMAGE_REPO:$sha en el servidor ('deploy.sh status' lista las disponibles)."
    [[ -d "$CONFIG_DIR/$sha" ]] || die "no está config/$sha en el servidor."
}

check_image_name() {
    local sha="$1" image_name
    image_name="$(image_instance "$IMAGE_REPO:$sha")" || die "no se pudo leer el nombre del comercio de la imagen $IMAGE_REPO:$sha."
    if [[ "$image_name" != "$APP_INSTANCE" ]]; then
        die "el nombre del comercio cambió de '$APP_INSTANCE' a '$image_name': no se desplegó nada y el sitio sigue igual. Para aplicar el cambio: sudo $APP_DIR/bin/deploy.sh rename $sha (ver el runbook)."
    fi
}

# Lee y valida APP_DOMAIN y APP_BASE_PATH de .env (también antes de deploy,
# rollback y rename: un .env editado a mano no llega a nginx sin validar).
read_domain() {
    DOMAIN="$(read_env "$APP_DIR/.env" APP_DOMAIN)"
    [[ -n "$DOMAIN" ]] || die "APP_DOMAIN está vacío en $APP_DIR/.env."
    BASE_PATH="$(read_env "$APP_DIR/.env" APP_BASE_PATH)"
    [[ "$BASE_PATH" =~ $BASE_PATH_RE ]] \
        || die "APP_BASE_PATH='$BASE_PATH' en $APP_DIR/.env no es válida: tiene que empezar con /, sin barra final, solo minúsculas, números y guiones (ej. /mi-comercio)."
}

# Conserva KEEP_VERSIONS versiones (imagen mi-comercio y carpeta config/), incluida la
# activa aunque sea vieja (RF-22). El orden es el de llegada de config/<sha>, o sea
# el de los despliegues: la fecha de construcción de la imagen no sirve (un build
# reproducible o que solo cambia etiquetas la repite). Una carpeta recién recibida
# cuyo `deploy` todavía no corrió es la más nueva, así que se conserva.
cleanup_versions() {
    local active="$1" name dir tag
    local -A kept=(["$active"]=1)
    local count=1
    while IFS= read -r name; do
        ((count < KEEP_VERSIONS)) || break
        [[ -z "${kept[$name]:-}" ]] || continue
        kept[$name]=1
        count=$((count + 1))
    done < <(find "$CONFIG_DIR" -mindepth 1 -maxdepth 1 -type d ! -name '*.staged' -printf '%T@ %f\n' \
        | sort -rn | cut -d' ' -f2)

    while read -r tag; do
        [[ "$tag" != "<none>" && -z "${kept[$tag]:-}" ]] || continue
        if docker rmi "$IMAGE_REPO:$tag" >/dev/null 2>&1; then
            log "borrada la imagen $IMAGE_REPO:$tag."
        else
            log "no se pudo borrar $IMAGE_REPO:$tag (¿la usa algún contenedor?)."
        fi
    done < <(docker image ls "$IMAGE_REPO" --format '{{.Tag}}')

    for dir in "$CONFIG_DIR"/*/; do
        [[ -d "$dir" ]] || continue
        dir="${dir%/}"; name="${dir##*/}"
        [[ -z "${kept[$name]:-}" && "$name" != *.staged ]] || continue
        rm -rf "$dir"
        log "borrada config/$name."
    done
    docker image prune -f >/dev/null || true
}

cmd_deploy() {
    local sha="${1:-}"
    validate_sha "$sha"
    require_instance
    take_lock
    [[ -d "$CONFIG_DIR/$sha" ]] || die "no está config/$sha: correr primero 'deploy.sh config $sha'."
    read_domain

    # Imagen y nombre del comercio. Hasta acá no se tocó nada de lo que corre.
    receive_image "$IMAGE_REPO:$sha"
    check_image_name "$sha"

    local prev
    prev="$(read_env "$APP_DIR/.env.image" APP_IMAGE_TAG)"
    activate_version "$sha" "$prev" "$DOMAIN" 1
    cleanup_versions "$sha"
    log "versión $sha desplegada."
}

# --- rollback -------------------------------------------------------------------

# Con terminal, pide confirmación escrita antes de algo que puede borrar datos.
# Sin terminal (por ejemplo, desde un script) sigue: la advertencia está en --help.
confirm() {
    [[ -t 0 ]] || return 0
    local answer
    read -r -p "$1 Escribir 'si' para continuar: " answer
    [[ "$answer" == "si" ]] || die "cancelado: no se cambió nada."
}

cmd_rollback() {
    local sha="${1:-}" rev=""
    [[ $# -eq 0 ]] || shift
    while (($#)); do
        case "$1" in
            --downgrade)
                rev="${2:-}"
                [[ "$rev" =~ $REV_RE ]] || die "--downgrade necesita una revisión de alembic válida (ej. 0007_device_auth_days)."
                shift 2
                ;;
            *) die "opción desconocida para rollback: $1" ;;
        esac
    done
    validate_sha "$sha"
    require_instance
    take_lock
    require_version "$sha"
    check_image_name "$sha"
    read_domain

    local prev
    prev="$(read_env "$APP_DIR/.env.image" APP_IMAGE_TAG)"
    if [[ -n "$rev" ]]; then
        [[ -n "$prev" ]] || die "no hay versión activa: no hay con qué hacer el downgrade."
        confirm "Se va a correr 'alembic downgrade $rev' con la versión activa ($prev). PUEDE BORRAR DATOS y no hay respaldos."
        log "bajando la base a $rev con la versión activa ($prev)..."
        dc stop app
        dc run --rm -T migrate alembic downgrade "$rev" \
            || die "el downgrade a $rev falló: la app quedó parada. Ver el runbook («Migración fallida»)."
    fi
    activate_version "$sha" "$prev" "$DOMAIN" 1
    log "vuelta atrás a $sha terminada."
}

# --- rename ---------------------------------------------------------------------

# Cantidad de entradas y bytes de archivos de un volumen, para comparar la copia.
volume_stats() {
    docker run --rm -i --network none -v "$1:/v:ro" --entrypoint sh "$HELPER_IMAGE" -s <<'EOF'
find /v -printf '%y %s\n' | awk '{ n++ } $1 == "f" { s += $2 } END { print n, s + 0 }'
EOF
}

# Si `rename` falla después de parar el sitio: borra lo creado con el nombre nuevo,
# vuelve a .env.instance, la versión y la configuración anteriores, y levanta el
# nombre viejo. Los volúmenes viejos nunca se tocan.
rename_rollback() {
    local status=$?
    ((RENAME_ACTIVE)) || return 0
    RENAME_ACTIVE=0
    set +e
    log "el cambio de nombre falló: volviendo a '$RENAME_OLD'..."
    # APP_INSTANCE del entorno le gana al de .env.instance: apunta al proyecto nuevo.
    APP_INSTANCE="$RENAME_NEW" dc down --remove-orphans >/dev/null 2>&1
    local volume
    for volume in "${VOLUMES[@]}"; do
        docker volume rm "${RENAME_NEW}_$volume" >/dev/null 2>&1
    done
    printf 'APP_INSTANCE=%s\n' "$RENAME_OLD" >"$APP_DIR/.env.instance"
    APP_INSTANCE="$RENAME_OLD"
    if [[ -n "$RENAME_PREV" ]]; then
        write_image_tag "$RENAME_PREV"
        if [[ -d "$CONFIG_DIR/$RENAME_PREV" ]]; then
            apply_https_rule "$CONFIG_DIR/$RENAME_PREV/nginx/templates" "$DOMAIN"
            apply_config "$CONFIG_DIR/$RENAME_PREV"
        fi
    fi
    if dc up -d && wait_healthy; then
        log "el sitio volvió con el nombre '$RENAME_OLD' y la versión ${RENAME_PREV:-anterior}."
    else
        log "el sitio no volvió solo: levantarlo a mano con el runbook."
    fi
    exit "$status"
}

cmd_rename() {
    local sha="${1:-}"
    validate_sha "$sha"
    require_instance
    take_lock
    require_version "$sha"
    read_domain

    local old="$APP_INSTANCE" new volume
    new="$(image_instance "$IMAGE_REPO:$sha")" || die "no se pudo leer el nombre del comercio de la imagen."
    [[ "$new" =~ $INSTANCE_RE ]] || die "el nombre de la imagen no es válido: '$new'."
    [[ "$new" != "$old" ]] || die "la imagen tiene el mismo nombre que el servidor ('$old'): usar 'deploy.sh deploy'."
    for volume in "${VOLUMES[@]}"; do
        ! docker volume inspect "${new}_$volume" >/dev/null 2>&1 \
            || die "ya existe el volumen ${new}_$volume: revisarlo a mano antes de renombrar (no se pisa)."
    done
    docker image inspect "$HELPER_IMAGE" >/dev/null 2>&1 || die "falta la imagen auxiliar $HELPER_IMAGE."

    local prev
    prev="$(read_env "$APP_DIR/.env.image" APP_IMAGE_TAG)"
    confirm "Se va a parar el sitio, copiar los datos de '$old' a '$new' y desplegar $sha."

    RENAME_OLD="$old" RENAME_NEW="$new" RENAME_PREV="$prev" RENAME_ACTIVE=1
    trap rename_rollback EXIT

    # 1. Parar todo con el nombre viejo. Sin -v: los volúmenes quedan.
    log "parando '$old' (los datos quedan en sus volúmenes)..."
    dc down --remove-orphans

    # 2. Copiar cada volumen al nombre nuevo, con las etiquetas que pondría compose.
    local compose_version from to
    compose_version="$(docker compose version --short)"
    for volume in "${VOLUMES[@]}"; do
        from="${old}_$volume" to="${new}_$volume"
        if ! docker volume inspect "$from" >/dev/null 2>&1; then
            log "no existe $from: $to se crea vacío al levantar."
            continue
        fi
        docker volume create \
            --label "com.docker.compose.project=$new" \
            --label "com.docker.compose.volume=$volume" \
            --label "com.docker.compose.version=$compose_version" \
            "$to" >/dev/null
        log "copiando $from → $to..."
        docker run --rm --network none -v "$from:/from:ro" -v "$to:/to" \
            --entrypoint cp "$HELPER_IMAGE" -a /from/. /to/
        local stats_from stats_to
        stats_from="$(volume_stats "$from")"
        stats_to="$(volume_stats "$to")"
        [[ "$stats_from" == "$stats_to" ]] \
            || die "la copia de $volume no coincide (origen: $stats_from, copia: $stats_to; entradas y bytes)."
        log "  $volume copiado: $stats_to (entradas y bytes)."
    done

    # 3. Nombre nuevo y despliegue con la imagen ya cargada.
    printf 'APP_INSTANCE=%s\n' "$new" >"$APP_DIR/.env.instance"
    APP_INSTANCE="$new"
    activate_version "$sha" "$prev" "$DOMAIN" 0

    RENAME_ACTIVE=0
    trap - EXIT
    cleanup_versions "$sha"
    log "el comercio ahora es '$new', con la versión $sha."
    log "los volúmenes de '$old' NO se borraron. Después de verificar los datos, borrarlos con:"
    for volume in "${VOLUMES[@]}"; do
        ! docker volume inspect "${old}_$volume" >/dev/null 2>&1 || echo "  docker volume rm ${old}_$volume"
    done
    log "volver a correr el job de GitHub para que el despliegue quede en verde en «Deployments»."
}

# --- status ---------------------------------------------------------------------

cmd_status() {
    require_instance
    local active
    active="$(read_env "$APP_DIR/.env.image" APP_IMAGE_TAG)"
    echo "Comercio (APP_INSTANCE): $APP_INSTANCE"
    echo "Versión activa: ${active:-ninguna}"
    echo
    echo "Imágenes $IMAGE_REPO en el servidor (* = activa):"
    docker image ls "$IMAGE_REPO" --format '{{.Tag}}\t{{.CreatedAt}}\t{{.Size}}' \
        | awk -F'\t' -v active="$active" '{ printf "  %s %-42s %s  %s\n", ($1 == active ? "*" : " "), $1, substr($2, 1, 19), $3 }'
    echo
    echo "Configuraciones en $CONFIG_DIR:"
    find "$CONFIG_DIR" -mindepth 1 -maxdepth 1 -type d -printf '  %f\n' 2>/dev/null | sort || true
    echo
    echo "Contenedores:"
    dc ps --format 'table {{.Service}}\t{{.Image}}\t{{.Status}}' | sed 's/^/  /'

    local volume_set old_volumes
    volume_set="$(printf '%s ' "${VOLUMES[@]}")"
    old_volumes="$(docker volume ls --filter label=com.docker.compose.volume \
        --format '{{.Name}}\t{{.Label "com.docker.compose.project"}}\t{{.Label "com.docker.compose.volume"}}' \
        | awk -F'\t' -v instance="$APP_INSTANCE" -v set=" $volume_set" 'index(set, " " $3 " ") && $2 != instance { print "  " $1 }')"
    if [[ -n "$old_volumes" ]]; then
        echo
        echo "Volúmenes de nombres anteriores (borrar con 'docker volume rm' después de verificar los datos):"
        echo "$old_volumes"
    fi
}

# --- Principal ----------------------------------------------------------------

main() {
    local cmd="${1:-}"
    [[ $# -eq 0 ]] || shift
    case "$cmd" in
        init) cmd_init "$@" ;;
        config) cmd_config "$@" ;;
        deploy) cmd_deploy "$@" ;;
        rollback) cmd_rollback "$@" ;;
        rename) cmd_rename "$@" ;;
        status) cmd_status ;;
        -h | --help | help) usage ;;
        "") usage >&2; exit 1 ;;
        *) usage >&2; die "subcomando desconocido: $cmd" ;;
    esac
}

main "$@"
