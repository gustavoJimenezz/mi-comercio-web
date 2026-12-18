#!/usr/bin/env bash
# Emite el primer certificado HTTPS de Let's Encrypt y activa la plantilla HTTPS
# de nginx (spec 001, RF-1; caso límite «Primer certificado»).
#
# Uso (en el VPS, como root, después de `deploy.sh init` y de completar .env):
#   sudo deploy/init-cert.sh --staging   # prueba contra el servidor de pruebas, sin guardar nada
#   sudo deploy/init-cert.sh             # certificado real
#
# Se puede volver a correr sin romper nada:
#   - si el certificado ya existe y HTTPS está activo, sale sin hacer nada;
#   - si el certificado existe pero HTTPS no quedó activo (corrida anterior cortada),
#     solo lo activa.
#
# Regla: la plantilla HTTPS está activa si y solo si existe el certificado. Este
# script la aplica la primera vez; deploy.sh la vuelve a aplicar en cada despliegue.
#
# APP_DIR cambia la carpeta de trabajo (por defecto /srv/mi-comercio), por ejemplo para probarlo local.

set -euo pipefail

APP_DIR="${APP_DIR:-/srv/mi-comercio}"
TEMPLATES_DIR="$APP_DIR/nginx/templates"
HTTPS_ENABLED="$TEMPLATES_DIR/10-https.conf.template"
HTTPS_DISABLED="$TEMPLATES_DIR/10-https.conf.template.disabled"

usage() {
    sed -n '2,17p' "$0" | sed 's/^# \{0,1\}//'
}

die() {
    echo "init-cert: $*" >&2
    exit 1
}

log() {
    echo "init-cert: $*"
}

# Lee una variable de .env sin ejecutarlo (`source` correría cualquier comando
# escrito en el archivo, y este script corre como root). Quita comillas simples o dobles.
read_env() {
    local name="$1" value
    value="$(sed -n "s/^[[:space:]]*${name}=//p" "$APP_DIR/.env" | tail -n 1)"
    value="${value%\"}"; value="${value#\"}"
    value="${value%\'}"; value="${value#\'}"
    printf '%s' "$value"
}

# Mismo comando de compose que el alias `dc` del runbook.
dc() {
    docker compose --project-directory "$APP_DIR" \
        --env-file "$APP_DIR/.env" \
        --env-file "$APP_DIR/.env.instance" \
        --env-file "$APP_DIR/.env.image" \
        "$@"
}

cert_exists() {
    dc run --rm --no-deps -T --entrypoint test certbot \
        -f "/etc/letsencrypt/live/$APP_DOMAIN/fullchain.pem"
}

# Activa la plantilla HTTPS y recrea nginx. Si nginx no acepta la configuración,
# vuelve atrás y deja el sitio solo con HTTP.
enable_https() {
    if [[ -f "$HTTPS_DISABLED" ]]; then
        mv "$HTTPS_DISABLED" "$HTTPS_ENABLED"
    fi
    dc up -d --force-recreate nginx
    if ! dc exec -T nginx nginx -t; then
        mv "$HTTPS_ENABLED" "$HTTPS_DISABLED"
        dc up -d --force-recreate nginx
        die "nginx rechazó la configuración HTTPS; se volvió a dejar solo HTTP."
    fi
    log "HTTPS activo en https://$APP_DOMAIN"
}

# --- Argumentos ---------------------------------------------------------------
STAGING=false
for arg in "$@"; do
    case "$arg" in
        --staging) STAGING=true ;;
        -h | --help) usage; exit 0 ;;
        *) usage >&2; die "opción desconocida: $arg" ;;
    esac
done

# --- Requisitos -----------------------------------------------------------------
for file in compose.yml .env .env.image .env.instance; do
    [[ -f "$APP_DIR/$file" ]] || die "falta $APP_DIR/$file (correr primero provision.sh y deploy.sh init)."
done
[[ -f "$HTTPS_ENABLED" || -f "$HTTPS_DISABLED" ]] || die "falta la plantilla HTTPS en $TEMPLATES_DIR."

APP_DOMAIN="$(read_env APP_DOMAIN)"
CERTBOT_EMAIL="$(read_env CERTBOT_EMAIL)"
[[ -n "$APP_DOMAIN" ]] || die "APP_DOMAIN está vacío en $APP_DIR/.env."
[[ -n "$CERTBOT_EMAIL" ]] || die "CERTBOT_EMAIL está vacío en $APP_DIR/.env: Let's Encrypt lo pide para registrar la cuenta."

# --- Certificado existente ------------------------------------------------------
if cert_exists; then
    if [[ -f "$HTTPS_ENABLED" && ! -f "$HTTPS_DISABLED" ]]; then
        log "el certificado de $APP_DOMAIN ya existe y HTTPS está activo: nada que hacer."
        exit 0
    fi
    if [[ "$STAGING" == true ]]; then
        log "el certificado de $APP_DOMAIN ya existe: no hace falta la prueba."
        exit 0
    fi
    log "el certificado de $APP_DOMAIN ya existe pero HTTPS no está activo: se activa."
    enable_https
    exit 0
fi

# --- Emisión ----------------------------------------------------------------------
# Sin certificado, la plantilla HTTPS no puede estar activa: nginx no arrancaría.
if [[ -f "$HTTPS_ENABLED" ]]; then
    mv "$HTTPS_ENABLED" "$HTTPS_DISABLED"
fi

log "levantando nginx solo con HTTP para el desafío de Let's Encrypt..."
dc up -d --force-recreate nginx

certbot_args=(
    certonly --webroot -w /var/www/certbot
    -d "$APP_DOMAIN"
    --email "$CERTBOT_EMAIL"
    --agree-tos --no-eff-email --non-interactive
)
if [[ "$STAGING" == true ]]; then
    # --dry-run usa el servidor de pruebas de Let's Encrypt y no guarda nada:
    # valida DNS, puerto 80 y desafío sin gastar el cupo de certificados reales.
    certbot_args+=(--dry-run)
fi

dc run --rm --no-deps -T certbot "${certbot_args[@]}" \
    || die "certbot falló. Revisar que $APP_DOMAIN apunte a este servidor y que el puerto 80 esté abierto."

if [[ "$STAGING" == true ]]; then
    log "prueba en verde: se puede correr sin --staging para emitir el certificado real."
    exit 0
fi

enable_https
