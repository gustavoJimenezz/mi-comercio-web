# Certificado HTTPS

> **El proxy nginx, los certificados y la preparación del servidor pasaron al repositorio `vps-web-server-dw`** (en el VPS, `/srv/vps-web-server-dw`). Lo que esta guía dice sobre archivos, volúmenes y comandos describe cómo estaba antes; los conceptos siguen valiendo, y los comandos vigentes están en el README de ese repositorio.

Explica qué es el certificado del sitio, cómo se obtuvo y cómo se renueva solo. Los comandos para emitirlo están en el paso 5 del runbook, [`deploy/README.md`](../deploy/README.md); el resto del servidor, en [`SERVIDOR.md`](SERVIDOR.md).

Datos actuales:

| | |
|---|---|
| Dominio | `vps-6785810-x.dattaweb.com` |
| Emisor | Let's Encrypt (gratuito) |
| Emitido | 2026-12-18, con `init-cert.sh` |
| Vigencia | 90 días; se renueva solo |

## 1. La teoría en cinco ideas

**1. HTTPS es HTTP dentro de un canal cifrado.** Ese canal se llama TLS. Logra tres cosas: nadie en el camino puede leer lo que viaja (contraseñas, PIN, ventas), nadie lo puede modificar sin que se note, y el navegador sabe que está hablando con el servidor correcto y no con un impostor.

**2. La identidad se demuestra con un par de claves.** El servidor tiene una **clave privada** que nunca sale de él, y una **clave pública** que le muestra a cualquiera. Lo que se firma con la privada se verifica con la pública. En cada conexión el servidor demuestra que tiene la privada, sin mostrarla.

**3. El certificado une la clave pública con el dominio.** Es un archivo (formato X.509) que dice «esta clave pública pertenece a `vps-6785810-x.dattaweb.com`, válido hasta tal fecha», firmado por una **autoridad certificante** (CA).

**4. El navegador confía en el certificado porque confía en la CA.** Los sistemas operativos y navegadores traen una lista de CA raíz. La firma forma una **cadena de confianza**: la raíz de Let's Encrypt (ISRG Root X1) firma un certificado intermedio, y el intermedio firma el del sitio. Por eso nginx envía `fullchain.pem`, que trae el certificado del sitio más el intermedio.

**5. La CA tiene que comprobar que el dominio es tuyo antes de firmar.** Let's Encrypt lo hace automáticamente, sin personas de por medio, con un protocolo estándar llamado **ACME**. Como todo es automático, puede dar certificados cortos (90 días) y renovarlos solos: si la clave se filtrara, sirve por poco tiempo.

## 2. Cómo Let's Encrypt comprueba el dominio: el desafío HTTP-01

ACME tiene varios tipos de desafío. Este servidor usa **HTTP-01**, el más simple: «si podés publicar un archivo que yo te indique en ese dominio, el dominio es tuyo».

```text
  VPS                                                   Let's Encrypt
  ───                                                   ─────────────
  certbot ──(1) «quiero un certificado para el dominio»──▶
          ◀─(2) «publicá el token ABC en
                 /.well-known/acme-challenge/ABC»─────────
  certbot escribe el archivo en el volumen certbot_webroot
  certbot ──(3) «listo, comprobalo»──────────────────────▶
  nginx   ◀─(4) GET http://<dominio>/.well-known/acme-challenge/ABC
               (por el puerto 80, desde varios puntos de Internet)
  nginx   ──(5) responde el contenido del archivo────────▶
          ◀─(6) firma y entrega el certificado────────────
  certbot lo guarda en el volumen letsencrypt
```

Consecuencias prácticas:
- **El puerto 80 tiene que estar abierto desde Internet**, en el firewall del panel de DonWeb y en el del VPS. Por eso nginx atiende el 80 aunque todo el sitio sea HTTPS: deja pasar `/.well-known/acme-challenge/` y redirige el resto a HTTPS.
- **El dominio tiene que apuntar a este servidor.** Con el nombre `dattaweb.com` que da DonWeb, eso ya está hecho.
- La clave privada **se genera en el VPS y nunca viaja**: a Let's Encrypt solo le llega la pública.

## 3. Las piezas en este servidor

| Pieza | Dónde | Qué hace |
|---|---|---|
| nginx | contenedor `<APP_INSTANCE>-nginx-1` | atiende 80 y 443; sirve el desafío y usa el certificado |
| certbot | contenedor de un solo uso (`dc run --rm certbot ...`) | habla ACME con Let's Encrypt; pide y renueva el certificado |
| volumen `<APP_INSTANCE>_certbot_webroot` | compartido por los dos | certbot escribe ahí el archivo del desafío; nginx lo sirve |
| volumen `<APP_INSTANCE>_letsencrypt` | certbot lo escribe; nginx lo lee (solo lectura) | certificados, clave privada, cuenta ACME y configuración de renovación |
| `nginx/templates/00-http.conf.template` | `/srv/mi-comercio` | puerto 80: desafío y redirección a HTTPS |
| `nginx/templates/10-https.conf.template` | `/srv/mi-comercio` | puerto 443: TLS y proxy a la app |
| `bin/init-cert.sh` | `/srv/mi-comercio` | primera emisión |
| `app-certbot-renew.timer` y `.service` | `/etc/systemd/system` | renovación automática |

certbot no queda corriendo: arranca, hace su trabajo y el contenedor se borra.

Adentro del volumen `letsencrypt`:

| Ruta | Qué es |
|---|---|
| `live/<dominio>/fullchain.pem` | certificado del sitio + intermedio. Lo usa nginx |
| `live/<dominio>/privkey.pem` | **clave privada**. Lo usa nginx. Es un secreto |
| `archive/<dominio>/` | todas las versiones; los archivos de `live/` son enlaces a la última |
| `renewal/<dominio>.conf` | cómo se emitió (webroot, dominio): lo que usa `renew` |
| `accounts/` | la cuenta ACME registrada con `CERTBOT_EMAIL` |

## 4. La primera emisión: qué hizo `init-cert.sh`

nginx no arranca si su configuración apunta a un certificado que no existe. Por eso la plantilla HTTPS viene apagada (`10-https.conf.template.disabled`) y se enciende recién cuando hay certificado. A esto los scripts lo llaman **la regla: la plantilla HTTPS está activa si y solo si existe el certificado**.

Con `--staging`:
1. Comprobó que no hubiera certificado y dejó apagada la plantilla HTTPS.
2. Levantó nginx solo con el puerto 80.
3. Corrió `certbot certonly --webroot ... --dry-run`: el desafío completo contra el **servidor de pruebas** de Let's Encrypt, sin guardar nada y sin gastar cupo. Es lo que se vio como `Account registered.` y `The dry run was successful.`

Sin `--staging`, lo mismo pero contra el servidor real. Después:

4. certbot guardó el certificado en el volumen `letsencrypt`.
5. El script renombró la plantilla a `10-https.conf.template` y recreó nginx.
6. Comprobó la configuración con `nginx -t`. Si hubiera fallado, apagaba otra vez HTTPS y dejaba el sitio solo con HTTP.

Se puede volver a correr sin riesgo: si el certificado ya existe, no pide otro.

En cada despliegue, `deploy.sh` vuelve a aplicar la regla, porque la configuración que llega desde GitHub trae siempre la plantilla apagada.

## 5. La renovación automática

1. `app-certbot-renew.timer` dispara el servicio **dos veces por día** (00:00 y 12:00, con hasta una hora de demora al azar), como recomienda Let's Encrypt. Si el VPS estaba apagado, corre al arrancar.
2. `app-certbot-renew.service` corre `certbot renew`. certbot solo renueva cuando le queda **menos de un tercio de la vigencia**, unos 30 días en un certificado de 90. Si falta más, no hace nada. Las otras corridas del día no cuestan nada.
3. Después recarga nginx (`nginx -s reload`), que toma el certificado nuevo sin cortar conexiones.

Para renovar, certbot repite el desafío HTTP-01. Por eso **el puerto 80 tiene que seguir abierto siempre**, no solo para la primera emisión.

**Nadie avisa si la renovación falla:** Let's Encrypt dejó de mandar mails de vencimiento en 2025, y el sistema no tiene alertas. Hay que revisar la fecha una vez por mes (sección 8).

**Vigencias más cortas en camino:** Let's Encrypt anunció que pasa a emitir certificados de 64 días desde el 2027-02-10 y de 45 días desde el 2028-02-16. No hay que cambiar nada: certbot calcula el tercio sobre la vigencia de cada certificado, y renovaría unos 21 y 15 días antes, respectivamente.

## 6. La configuración TLS de nginx

En `10-https.conf.template`, basada en la configuración «intermediate» del generador de Mozilla:

| Directiva | Para qué |
|---|---|
| `ssl_certificate` / `ssl_certificate_key` | `fullchain.pem` y `privkey.pem` del volumen |
| `ssl_protocols TLSv1.2 TLSv1.3` | descarta las versiones viejas e inseguras (SSL, TLS 1.0 y 1.1) |
| `ssl_ciphers` (solo ECDHE) | cifrados con *forward secrecy*: aunque la clave privada se filtre en el futuro, no sirve para descifrar conexiones grabadas antes |
| `ssl_session_cache` | reutiliza sesiones TLS y evita repetir el saludo completo |
| `Strict-Transport-Security: max-age=63072000` | **HSTS**: el navegador recuerda por 2 años que el sitio es solo HTTPS y no vuelve a intentar HTTP |

No hay OCSP stapling: Let's Encrypt dejó de ofrecer OCSP en 2025.

HSTS tiene un costo: si un día el sitio dejara de tener HTTPS, los navegadores que ya entraron no podrían abrirlo por HTTP durante esos 2 años. Con la renovación automática no debería pasar, pero es otra razón para vigilar el vencimiento.

## 7. Límites y cuidados

- **Cupo compartido.** Let's Encrypt emite hasta 50 certificados nuevos por semana por dominio registrado. `dattaweb.com` no está en la Public Suffix List, así que ese cupo lo comparten todos los clientes de DonWeb. Si una emisión falla con «too many certificates», hay que esperar unos días. Las renovaciones no gastan ese cupo. Con un dominio propio desaparece este problema.
- **Certificados repetidos.** Hasta 5 por semana para exactamente el mismo dominio. Por eso conviene probar siempre con `--staging` antes de emitir.
- **Los certificados viven en un volumen.** `docker volume prune` o `docker system prune --volumes` los borran (junto con la base). Si se pierden, se emiten de nuevo con el paso 5, siempre que el cupo lo permita.
- **Cambio de dominio.** El certificado es para un solo dominio. Con otro dominio hay que emitir uno nuevo (paso 5); ver «VPS y dominio» en el runbook.
- **Cambio de nombre del comercio.** `deploy.sh rename` copia también el volumen `letsencrypt`, así que el certificado se conserva.

## 8. Verificar

En el VPS:

```bash
dc run --rm certbot certificates
systemctl list-timers app-certbot-renew.timer
journalctl -u app-certbot-renew.service --since "-7 days"
dc run --rm certbot renew --dry-run
```

- `certificates`: dominio, fecha de vencimiento y días que faltan.
- `list-timers`: cuándo es la próxima corrida.
- `journalctl`: el resultado de las corridas de la última semana.
- `renew --dry-run`: tiene que terminar con «Congratulations, all simulated renewals succeeded».

**Señal de alarma:** si faltan **menos de 10 días** para el vencimiento, la renovación automática está fallando. Mirar el `journalctl` y probar `renew --dry-run`; casi siempre es el puerto 80 cerrado.

Desde tu máquina (líneas cortas a propósito: una línea larga copiada puede llegar partida):

```bash
H=vps-6785810-x.dattaweb.com
C=$(echo | openssl s_client -connect $H:443 -servername $H 2>/dev/null)
echo "$C" | openssl x509 -noout -subject -issuer -enddate
curl -sI https://$H/mi-comercio/ | grep -i strict-transport
```

- `subject`: el dominio. `issuer`: Let's Encrypt. `enddate`: el vencimiento.
- El último muestra la cabecera HSTS.

Una revisión completa desde afuera, con nota de la A a la F: [SSL Labs](https://www.ssllabs.com/ssltest/), ingresando el dominio.

## Bibliografía

Para empezar:
- [Cómo funciona Let's Encrypt](https://letsencrypt.org/es/how-it-works/), en español: ACME, desafíos y claves, en una página.
- [How HTTPS Works](https://howhttps.works/): HTTPS, TLS y certificados explicados en forma de historieta.
- [Transport Layer Security (MDN)](https://developer.mozilla.org/en-US/docs/Web/Security/Defenses/Transport_Layer_Security): qué es TLS y cómo lo usa la web.

Let's Encrypt:
- [Tipos de desafío](https://letsencrypt.org/docs/challenge-types/): HTTP-01, DNS-01 y TLS-ALPN-01, con ventajas y limitaciones.
- [Cadena de confianza](https://letsencrypt.org/certificates/): raíces e intermedios de Let's Encrypt.
- [Límites de emisión](https://letsencrypt.org/docs/rate-limits/): el cupo por dominio registrado y los demás.
- [Entorno de pruebas (staging)](https://letsencrypt.org/docs/staging-environment/): para qué sirve `--staging` / `--dry-run`.
- [Fin de los mails de vencimiento](https://letsencrypt.org/docs/expiration-emails/).
- [Vigencias de 45 días](https://letsencrypt.org/2025/12/02/from-90-to-45/): el calendario del cambio.
- [Public Suffix List](https://publicsuffix.org/): por qué `dattaweb.com` comparte cupo.

certbot y nginx:
- [Guía de uso de certbot](https://eff-certbot.readthedocs.io/en/stable/using.html): `certonly`, `--webroot`, `renew` y cuándo renueva.
- [Módulo SSL de nginx](https://nginx.org/en/docs/http/ngx_http_ssl_module.html) y [Configurar servidores HTTPS](https://nginx.org/en/docs/http/configuring_https_servers.html).
- [Generador de configuración TLS de Mozilla](https://ssl-config.mozilla.org/) y su [fundamento](https://wiki.mozilla.org/Security/Server_Side_TLS): de dónde salen los protocolos y cifrados.
- [Strict-Transport-Security (MDN, en español)](https://developer.mozilla.org/es/docs/Web/HTTP/Headers/Strict-Transport-Security): HSTS.

Para profundizar:
- [The Illustrated TLS 1.3 Connection](https://tls13.xargs.org/): una conexión TLS 1.3 real, byte por byte.
- [RFC 8555, ACME](https://www.rfc-editor.org/rfc/rfc8555): el protocolo de Let's Encrypt.
- [RFC 8446, TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446).
- [RFC 5280, certificados X.509](https://www.rfc-editor.org/rfc/rfc5280).
- [RFC 6797, HSTS](https://www.rfc-editor.org/rfc/rfc6797).
