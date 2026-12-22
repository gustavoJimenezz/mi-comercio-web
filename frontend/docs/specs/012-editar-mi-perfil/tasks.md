# Tareas 012 — Editar mi perfil

> Retroactivas: documentan lo ya entregado. Completas.

- [x] T1 — Backend: endpoints de perfil que verifican el PIN actual, cuentan los intentos, validan nombre único y aceptan `idle_timeout_minutes = 0` solo desde el perfil (RF-6, RF-15, RF-17, RF-19, RF-20, RF-25) · Hecho cuando: un PIN actual incorrecto se rechaza y suma un intento.
- [x] T2 — Entrada al perfil: `profileService`, ítem del engranaje, paso del PIN actual, y modal oculto con pantalla bloqueada y atajos desactivados (RF-1–RF-8) · Hecho cuando: «Editar mi perfil» pide el PIN y, si es correcto, muestra el formulario.
- [x] T3 — Formulario de `ProfileModal`: foto, nombre, bloqueo de pantalla y PIN, con validaciones y guardado de lo que cambió (RF-9–RF-14, RF-16, RF-18, RF-21–RF-24, RF-26) · Hecho cuando: guardar cambios en el perfil actualiza el header y cierra el modal.

Cobertura: RF-1 a RF-26 aparecen en al menos una tarea.
