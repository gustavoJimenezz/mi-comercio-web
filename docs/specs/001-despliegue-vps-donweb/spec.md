# Spec 001 — Despliegue en VPS DonWeb con CI/CD de GitHub

## Contexto y objetivo
El POS hoy solo corre en desarrollo. Para que un comercio piloto venda con él de verdad, hay que publicarlo en un VPS de DonWeb (1 vCPU, 1 GB de RAM, 10 GB NVMe, 1 TB de transferencia), con HTTPS. Por decisión del operador, se publica en el nombre de host que DonWeb le da al VPS (`vps-6785810-x.dattaweb.com`), bajo la ruta `/mi-comercio`. En esta spec, «el dominio» es ese nombre de host, y la app vive bajo su ruta base. El login con Google, que autoriza los equipos, no funciona sin HTTPS. El objetivo es dejar el sistema accesible y seguro para el piloto: cada cambio se verifica automáticamente en GitHub (CI) y lo que llega a `main` se despliega solo en el VPS (CD). Por decisión del operador, todos los componentes (servidor web, certificados, base de datos y app) corren en contenedores orquestados con Docker Compose. Esta etapa no incluye respaldos. El comercio opera con datos reales y se acepta el riesgo de perderlos; los respaldos se definen en una spec futura.

## Usuarios / actores
- **Comercio piloto** (cajeros y administrador): usan el POS desde el navegador de cada caja, con datos reales.
- **Desarrollador/operador** (dueño del proyecto, único desarrollador del repositorio): mergea a `main`, supervisa los despliegues y recupera el sistema a mano cuando falla.
- **Cuentas Google autorizadas** (`GOOGLE_ALLOWED_EMAILS`): autorizan los equipos del comercio.

## Historias de usuario
- H1: Como cajero del comercio quiero entrar al POS por una dirección web segura para vender desde la caja.
- H2: Como operador quiero que cada cambio se verifique solo en GitHub y que lo que llega a `main` se despliegue solo, para no hacer despliegues manuales ni publicar código roto.
- H3: Como dueño del comercio quiero que las ventas y la caja muestren la hora de Argentina para que los reportes diarios cierren bien.
- H4: Como dueño del comercio quiero que el sistema vuelva solo después de un reinicio del servidor para poder vender sin esperar al operador.

## Requisitos funcionales (criterios de aceptación en EARS)
Etiquetas: `[BE]` backend, `[FE]` frontend, `[INFRA]` servidor, despliegue y CI/CD.

### Acceso
- RF-1 [INFRA]: EL SISTEMA estará accesible públicamente en el dominio, solo por HTTPS y con un certificado válido.
- RF-2 [INFRA]: CUANDO alguien entre por HTTP, EL SISTEMA lo redirigirá a la misma dirección en HTTPS.
- RF-3 [INFRA]: EL SISTEMA renovará el certificado HTTPS antes de que venza, sin que el operador intervenga.
- RF-4 [FE]: CUANDO un usuario abra la ruta base en el dominio, EL SISTEMA mostrará la SPA servida desde el mismo origen y la misma ruta base que la API (`<ruta base>/api`).
- RF-5 [BE]: MIENTRAS el sistema corra en producción, EL SISTEMA emitirá las cookies de sesión con la bandera `Secure`, y el login con Google usará la URL pública HTTPS como base del callback.

### Seguridad del servidor
- RF-6 [INFRA]: EL SISTEMA no expondrá a Internet la base de datos ni ningún puerto que no sea web (HTTP/HTTPS) o de administración remota.
- RF-7 [INFRA]: SI alguien intenta administrar el servidor sin credenciales válidas, ENTONCES EL SISTEMA rechazará el acceso. Por ahora el operador administra como root con la contraseña que entregó DonWeb (decisión del operador, 2026-12-17). El acceso de GitHub (despliegues) es solo con clave y no puede usar contraseña.
- RF-8 [INFRA]: Antes de habilitar el uso del comercio, EL SISTEMA no tendrá ningún usuario con el PIN por defecto (`1234`) ni secretos de desarrollo (`SECRET_KEY`, contraseñas de base) reutilizados en producción.

### Hora
- RF-9 [INFRA]: EL SISTEMA registrará ventas, movimientos de caja, sesiones y reportes en la hora de Argentina (America/Argentina/Buenos_Aires), cualquiera sea la zona horaria por defecto del VPS.

### Integración continua (CI)
- RF-10 [INFRA]: CUANDO se haga push a cualquier rama o se abra o actualice un pull request, EL SISTEMA ejecutará en GitHub la verificación completa y mostrará el resultado en el commit o el PR. Incluye `poetry run pytest` con los tests de integración contra una MariaDB real, `npm run typecheck`, `npm run build` y `npm test`.
- RF-11 [INFRA]: SI la verificación falla, ENTONCES EL SISTEMA marcará el PR en rojo y no permitirá mergearlo a `main`.
- RF-12 [INFRA]: EL SISTEMA no permitirá llevar cambios a `main` sin pasar por un PR con CI en verde. No se exige la aprobación de otra persona (hay un único desarrollador).

### Despliegue continuo (CD)
- RF-13 [INFRA]: CUANDO se mergee un cambio a `main` y la CI esté en verde, EL SISTEMA lo desplegará automáticamente en el VPS, sin intervención del operador.
- RF-14 [INFRA]: CUANDO se despliegue una versión, EL SISTEMA dejará el esquema de la base en la revisión que esa versión requiere antes de volver a atender pedidos.
- RF-15 [INFRA]: SI un despliegue falla (migración, arranque o verificación posterior), ENTONCES EL SISTEMA marcará el despliegue en rojo en GitHub, y el operador podrá volver a mano a la versión anterior del código siguiendo un procedimiento documentado.
- RF-16 [INFRA]: CUANDO termine un despliegue, EL SISTEMA verificará que la app responde en el dominio y dejará registrado en GitHub qué commit quedó desplegado.
- RF-17 [INFRA]: MIENTRAS haya un despliegue en curso, EL SISTEMA no empezará otro en paralelo. Los merges siguientes esperan su turno.
- RF-18 [INFRA]: EL SISTEMA no compilará el frontend en el VPS: el bundle llega ya generado y verificado por la CI.
- RF-19 [INFRA]: EL SISTEMA guardará las credenciales de acceso al VPS y los secretos de despliegue como secretos de GitHub, nunca en el repositorio. El acceso que usa GitHub queda limitado a desplegar.

### Operación
- RF-20 [INFRA]: CUANDO el VPS arranque (por ejemplo, tras un reinicio de DonWeb), EL SISTEMA levantará solo la base de datos y la app, sin intervención del operador.
- RF-21 [INFRA]: SI la app o la base se caen con el VPS encendido, ENTONCES EL SISTEMA las volverá a levantar automáticamente. SI no lo logra, ENTONCES el operador podrá levantarlas siguiendo un procedimiento documentado.
- RF-22 [INFRA]: EL SISTEMA limitará el tamaño de logs, archivos temporales, versiones viejas desplegadas e imágenes de contenedores viejas para que no llenen el disco.
- RF-23 [INFRA]: CUANDO se recreen o actualicen los contenedores, EL SISTEMA conservará los datos de la base, los avatares y los certificados.
- RF-24 [INFRA]: CUANDO se despliegue una versión, EL SISTEMA aplicará en el VPS la configuración de contenedores, servidor web y base de datos que esa versión trae en el repositorio, de modo que el servidor no quede distinto del repositorio. SI esa configuración es inválida, ENTONCES EL SISTEMA no la aplicará, mantendrá la configuración anterior y marcará el despliegue en rojo.

### Identidad del comercio
- RF-25 [BE]: EL SISTEMA tomará el nombre del comercio de la configuración del despliegue y lo usará en el backend para identificarse (título de la documentación de la API y carpeta de logs), sin nombres de cliente ni de rubro fijos en el código. Es el mismo nombre que muestra el frontend. SI no se configura, ENTONCES EL SISTEMA usará el nombre genérico `POS`.
- RF-26 [INFRA]: EL SISTEMA tomará el nombre del comercio de un único valor de configuración, y de ese valor saldrán el nombre que muestra el frontend, el del backend, la carpeta de logs y los nombres de los contenedores y volúmenes del comercio. SI ese valor cambia, ENTONCES EL SISTEMA no aplicará el cambio a medias: el despliegue se detendrá sin tocar nada, marcado en rojo, y el operador aplicará el cambio con un procedimiento documentado que conserva los datos y deja todos los nombres con el valor nuevo.

### Ruta base
- RF-27 [INFRA]: EL SISTEMA servirá el POS bajo una ruta base que se fija en la configuración del despliegue (en este despliegue, `/mi-comercio`), sin cambiar el código para elegir otra. CUANDO alguien entre a la raíz del dominio, o a la ruta base sin barra final, EL SISTEMA lo redirigirá a la ruta base con barra final.
- RF-28 [BE]: MIENTRAS el sistema corra bajo una ruta base, EL SISTEMA armará el callback de Google, las redirecciones posteriores al login con Google y el alcance de sus cookies con esa ruta base. SI no hay ruta base, como en desarrollo, ENTONCES EL SISTEMA funcionará en la raíz como hasta ahora.
- RF-29 [FE]: MIENTRAS la SPA se sirva bajo una ruta base, EL SISTEMA cargará sus recursos, llamará a la API y abrirá el login con Google dentro de esa ruta base. SI se sirve en la raíz, como en desarrollo, ENTONCES EL SISTEMA funcionará como hasta ahora.

## Requisitos no funcionales
- **Recursos:** en operación normal del piloto, el sistema entra en 1 GB de RAM y 10 GB de disco sin que el sistema operativo mate procesos por falta de memoria. Debe quedar al menos un 30 % de disco libre.
- **Contenedores:** todos los componentes corren en contenedores orquestados con Docker Compose, como ya corre la base en desarrollo. La base de producción usa la misma versión que la de desarrollo. La distribución Linux del VPS no condiciona las versiones de Python, de la base ni del servidor web.
- **Disponibilidad:** solo en horario del comercio. Cada despliegue puede causar un corte breve, y como el despliegue es automático al mergear, ese corte puede caer en horario de atención: el riesgo se acepta. Si un despliegue falla, se recupera a mano. Las caídas de la app o de la base se recuperan solas (RF-21). No hay monitoreo ni alertas (ver Fuera de alcance).
- **Duración del despliegue:** desde el merge hasta la app respondiendo con la versión nueva, el corte visible para el comercio debe ser de pocos minutos.
- **Pérdida de datos:** esta etapa no tiene respaldos. Si una migración rompe los datos o se pierde el VPS, los datos se pierden: el riesgo se acepta de forma explícita.
- **Seguridad:** HTTPS obligatorio, secretos solo en el servidor y en GitHub y nunca en el repositorio, base de datos no accesible desde Internet.
- **Documentación:** el despliegue, la vuelta atrás de versión y el rearranque quedan documentados en español y se pueden repetir.
- **Idioma:** documentación y mensajes en español.

## Impacto en contrato y esquema
- `API-CONTRACT.md`: no hay endpoints nuevos ni modificados. Las rutas del contrato (`/api/...`) pasan a ser relativas a la ruta base (RF-27): conviene aclararlo en el contrato.
- `SCHEMA-DB.md`: ninguno. No hay tablas ni columnas nuevas.
- Repositorio: se suman los flujos de GitHub Actions (CI y CD), secretos del repo y protección de la rama `main`. El detalle va en el plan.
- Configuración: cambian los valores de producción de `backend/.env` (`PUBLIC_BASE_URL`, `COOKIE_SECURE`, secretos, `GOOGLE_*`, y `DATABASE_URL` apuntando al servicio de base del entorno de contenedores). Se suma una variable con el nombre del comercio (RF-25, RF-26). `PUBLIC_BASE_URL` incluye la ruta base (RF-28).

## Casos límite
- **Sin memoria:** con 1 GB, un pico (importación de una lista de precios grande, despliegue mientras se vende) podría agotar la RAM, y el sistema operativo podría matar MariaDB en medio de una venta.
- **Disco lleno:** logs o versiones viejas acumuladas llenan los 10 GB y la base deja de escribir.
- **Certificado vencido:** si la renovación falla, el navegador bloquea el acceso y el login con Google deja de funcionar.
- **Zona horaria:** el VPS en UTC hace que una venta de las 22:00 quede registrada al día siguiente y descuadra la ganancia diaria y el historial de caja.
- **Migración fallida a mitad de camino:** la base queda en una revisión intermedia y el backend se niega a arrancar. Con el despliegue automático, esto puede pasar sin el operador presente. Sin respaldos, no hay forma de volver a los datos previos.
- **Merge en horario de atención:** el despliegue corta una venta o un cobro en curso. El cajero tiene que poder reintentar sin duplicar la venta.
- **Merges seguidos:** dos merges en pocos minutos disparan dos despliegues. El segundo no debe pisar al primero.
- **VPS inaccesible desde GitHub:** el VPS está apagado, sin red, o la credencial de despliegue fue revocada. El despliegue falla y la versión anterior sigue en pie.
- **CI en verde pero fallo en el VPS:** los tests pasan en GitHub pero la app no arranca en producción (variable de entorno faltante, migración que choca con datos reales).
- **Push directo a `main`:** salteando el PR, se despliega código sin verificar.
- **Secreto filtrado:** la credencial de despliegue queda expuesta en un log de GitHub Actions o en un fork.
- **Reinicio del VPS por DonWeb:** la app puede arrancar antes de que la base esté lista. Tiene que reintentar hasta conectarse, en vez de quedar caída aunque el VPS haya vuelto.
- **Puerto publicado por contenedores:** un puerto publicado por Docker se saltea las reglas del firewall del sistema. Si la base o la app publican un puerto, quedan expuestas a Internet.
- **SSH en un puerto no estándar:** el proveedor puede hacer escuchar SSH en otro puerto y cerrar el 22 en su propio firewall (en DonWeb, SSH entra por el 5189). Si el firewall del VPS solo dejara entrar el 22, el operador y GitHub quedarían afuera del servidor, y recuperarlo exige la consola web del proveedor (pasó el 2026-12-17).
- **Primer certificado:** el servidor web no puede arrancar con HTTPS si el certificado todavía no existe. La primera emisión necesita un arranque solo con HTTP.
- **Servidor web sin app:** si el servidor web exige que la app exista al arrancar, no levanta antes del primer despliegue ni mientras la app se reinicia.
- **Imágenes y logs de contenedores:** las imágenes de cada versión y los logs de los contenedores, sin límite, llenan los 10 GB.
- **Datos fuera de volúmenes:** al recrear un contenedor se pierde todo lo que no está en un volumen persistente (avatares, certificados, datos de la base).
- **Configuración desincronizada:** un cambio en la configuración de contenedores, del servidor web o de la base que está en el repositorio pero no llega al VPS deja al servidor distinto de lo que dice el repo.
- **Configuración inválida:** una plantilla del servidor web o un archivo de compose con errores, aplicado sin validar, tira abajo el sitio entero y no solo la versión nueva.
- **Pérdida del VPS o de la base:** sin respaldos, se pierden todas las ventas, la caja y el catálogo del comercio.
- **Callback de Google mal configurado:** el dominio de producción no está en los URIs autorizados y ningún equipo puede autorizarse.
- **Cambio de dominio o DNS sin propagar:** el certificado no se emite y el acceso falla.
- **Nombre del comercio con acentos, espacios o símbolos:** usado tal cual como nombre de carpeta, rompe la ruta de los logs o la vuelve ilegible (por ejemplo, «Almacén Don José» o «Kiosco 24/7»).
- **Cambio de nombre del cliente:** los volúmenes de contenedores no se pueden renombrar. Si los nombres siguieran al valor nuevo sin más, el sistema arrancaría con volúmenes vacíos (parecería que se perdieron las ventas y el catálogo); si no lo siguieran, quedarían nombres viejos y nuevos mezclados.
- **Ruta base sin barra final:** con `…/mi-comercio`, sin la barra, las direcciones relativas de la página se resuelven contra la raíz del dominio, y la SPA no carga o llama a una API que no es la suya.
- **Callback de Google sin la ruta base:** si el URI autorizado en Google no incluye la ruta base, ningún equipo puede autorizarse.
- **Nombre de host del proveedor:** el nombre `vps-…dattaweb.com` está atado a ese VPS: si se cambia de servidor, cambia la dirección de las cajas y el callback de Google. Además, todos los clientes del proveedor que piden certificados para esos nombres comparten el cupo semanal de certificados nuevos de Let's Encrypt, así que la primera emisión puede tener que reintentarse unos días después. Las renovaciones no consumen ese cupo.

## Fuera de alcance
- Respaldos de cualquier tipo (diarios o previos a cada despliegue) y su restauración. Quedan para una spec futura.
- Aplicar automáticamente los cambios del aprovisionamiento del servidor (paquetes, firewall, SSH, rotación de logs, temporizadores y el propio script de despliegue). Se aplican a mano, volviendo a aprovisionar: permitir que GitHub los cambie le daría control total del servidor.
- Monitoreo o alertas. El arranque al reiniciar el VPS (RF-20) y la recuperación automática ante caídas (RF-21) sí están en alcance.
- Actualizaciones sin corte (zero-downtime).
- Restringir los despliegues a una ventana horaria (se despliega en cada merge, a cualquier hora).
- Vuelta atrás automática: la vuelta atrás la hace el operador, y solo de la versión del código.
- Aprobación de otra persona para mergear a `main`.
- Notificaciones fuera de GitHub (mail, WhatsApp) sobre el resultado de los despliegues.
- Ocultar o proteger la documentación interactiva de la API: `/api/docs` y `/api/redoc` quedan públicas en producción.
- Alta disponibilidad, réplicas o balanceo de carga.
- Varios comercios o varias instancias en el mismo VPS.
- Compartir el servidor web del VPS con otras aplicaciones en otras rutas: la ruta base ordena las direcciones, pero el POS sigue siendo la única app del VPS.
- Un dominio propio: se puede adoptar después cambiando la configuración (dominio, certificado y callback de Google), sin cambios de código.
- Entornos de staging o de pruebas separados.
- Migrar datos del entorno de desarrollo a producción.
- Cambios de funcionalidad del POS, salvo el nombre del comercio configurable (RF-25, RF-26) y la ruta base (RF-27 a RF-29).
- Aplicar automáticamente un cambio de nombre del cliente durante el despliegue: lo aplica el operador (RF-26).
- Endurecer el acceso SSH del operador (solo con clave, sin root, bloqueo de IPs tras intentos fallidos): queda para una spec futura de seguridad.

## Criterios de finalización
- Cada RF `[INFRA]` tiene su verificación manual sobre el VPS o en GitHub aprobada: acceso por HTTPS, redirección desde HTTP, puertos cerrados y hora de Argentina en una venta de prueba. Excepción: las pruebas de los casos de falla de la CI y del despliegue (RF-15, RF-17, RF-22, RF-24 y RF-26) se eliminaron el 2026-12-18 por decisión del operador; esos RF se dan por cumplidos con su implementación y su procedimiento documentado.
- RF-4 `[FE]`: recorrido manual completo en el dominio (autorizar un equipo con Google, entrar con PIN, vender, cerrar caja).
- RF-5 `[BE]`: comportamiento verificado. Si requiere un cambio de código, con su test.
- CI activa: `main` exige un PR con los checks `backend` y `frontend` en verde, y un PR sano queda en verde y se puede mergear. La prueba con un PR que rompe un test a propósito se eliminó el 2026-12-18 por decisión del operador (era T24).
- CD probado: un merge a `main` se despliega solo con su migración, la app responde en el dominio y GitHub registra el commit desplegado.
- Vuelta atrás documentada: el procedimiento está en el runbook. La prueba con un despliegue que falla a propósito se eliminó el 2026-12-18 por decisión del operador (era T25).
- Reinicio probado: después de reiniciar el VPS, la app vuelve a responder en el dominio sin intervención.
- Caída probada: al matar el contenedor de la app, vuelve a responder solo.
- Persistencia probada: al recrear todos los contenedores, se conservan los datos, los avatares y el certificado.
- Renovación probada: `certbot renew --dry-run` termina en verde.
- Configuración del servidor web: llega al VPS con cada despliegue y se valida antes de aplicarse. Las pruebas con un cambio y con una configuración inválida mergeados a propósito se eliminaron el 2026-12-18 por decisión del operador (era T25).
- Nombre: el frontend, el backend, los logs, los contenedores y los volúmenes usan el mismo nombre, y el procedimiento de cambio de nombre está documentado. La prueba de un cambio de nombre sobre el servidor se eliminó el 2026-12-18 por decisión del operador (era T25).
- Ruta base probada: la raíz del dominio y la ruta base sin barra redirigen a `/mi-comercio/`; la SPA, la API, los avatares y el login con Google funcionan bajo esa ruta; y en desarrollo todo sigue funcionando en la raíz.
- Procedimientos documentados: despliegue, vuelta atrás de versión y rearranque.
- `poetry run pytest`, `npm run typecheck`, `npm run build` y `npm test` en verde.
- Fila de la spec actualizada en `docs/README.md`.

## Dudas abiertas
Ninguna. Resueltas el 2026-12-17:
- Dominio: el nombre de host del VPS, `vps-6785810-x.dattaweb.com`, con la ruta base `/mi-comercio` (RF-27 a RF-29).
- Email de Let's Encrypt (`CERTBOT_EMAIL`): lo carga el operador en `/srv/mi-comercio/.env` al hacer T19; no se escribe en el repositorio.
