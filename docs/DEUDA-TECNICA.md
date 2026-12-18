# Deuda técnica

Decisiones tomadas a conciencia para avanzar, que hay que resolver más adelante. Cada entrada dice qué falta, por qué se postergó, qué riesgo implica mientras tanto y por dónde empezar. Una entrada se resuelve con una spec (en `docs/specs/`, `backend/docs/specs/` o `frontend/docs/specs/`) y se mueve a «Resueltas» con un enlace a esa spec.

## Pendientes

### DT-1 — Endurecer el acceso SSH del servidor

- **Prioridad:** alta.
- **Origen:** spec 001, RF-7, decisión del operador del 2026-12-17. Figura en «Fuera de alcance» de la spec 001.
- **Estado actual:** el operador administra el VPS como `root`, con la contraseña que entregó DonWeb. `provision.sh` no toca la configuración de SSH salvo con la opción `--ssh-endurecido`. El usuario `deploy` (GitHub) ya entra solo con su clave restringida, sin contraseña, y solo puede correr `deploy.sh`.
- **Riesgo mientras tanto:** `root` con contraseña es lo primero que prueban los ataques automáticos contra cualquier servidor expuesto. Quien adivine la contraseña tiene control total del servidor y de los datos del comercio, y no hay respaldos (otro «Fuera de alcance» de la spec 001). Mitigación mínima: una contraseña larga y aleatoria, distinta de la que mandó DonWeb (`passwd` en el VPS).
- **Qué falta:**
  1. Entrar como `operador`, con clave SSH y `sudo` con contraseña, y no como `root`.
  2. SSH solo con clave: sin contraseñas y sin `root` (`PermitRootLogin no`, `PasswordAuthentication no`, `AllowUsers operador deploy`).
  3. Bloqueo de IPs después de varios intentos fallidos (por ejemplo, fail2ban). Es una dependencia nueva: requiere aprobación.
  4. Opcional: cambiar el puerto de SSH o restringirlo por IP en el firewall.
- **Por dónde empezar:** los puntos 1 y 2 ya están implementados y probados (T8 de la spec 001): correr `provision.sh --ssh-endurecido` después de cargar una clave en `/root/.ssh/authorized_keys`. Antes de recargar `sshd`, el script verifica que `operador` tenga clave y contraseña, para no dejar afuera al operador. Con eso hay que actualizar el runbook (`deploy/README.md`, que hoy indica entrar como `root`) y volver a probar RF-7 (T18 y T26).

## Resueltas

Ninguna por ahora.
