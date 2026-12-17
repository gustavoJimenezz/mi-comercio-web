# Spec NNN — <Nombre de la funcionalidad>

## Contexto y objetivo
<Qué problema resuelve y por qué merece la pena. Un párrafo.>

## Usuarios / actores
<Quién lo usa.>

## Historias de usuario
- H1: Como <rol> quiero <acción> para <beneficio>.

## Requisitos funcionales (criterios de aceptación en EARS)
Cada RF lleva la etiqueta del entorno que lo cumple: `[BE]` backend, `[FE]` frontend, `[INFRA]` servidor, despliegue y CI/CD.
- RF-1 [BE]: CUANDO <evento>, EL SISTEMA <respuesta> (código HTTP, datos devueltos).
- RF-2 [BE]: SI <condición no deseada>, ENTONCES EL SISTEMA <respuesta> (código HTTP y `detail`).
- RF-3 [FE]: MIENTRAS <estado>, EL SISTEMA <respuesta en pantalla>.
- RF-4 [FE]: EL SISTEMA <comportamiento permanente>.
- RF-5 [INFRA]: CUANDO <evento en el servidor o en el repositorio>, EL SISTEMA <respuesta verificable sobre el servidor o en GitHub>.

## Requisitos no funcionales
<Solo los que apliquen: rendimiento, seguridad, permisos por rol, atajos de teclado, idioma...>

## Impacto en contrato y esquema
<Endpoints nuevos o modificados (sección de `backend/docs/architecture/API-CONTRACT.md`) y tablas o columnas afectadas (`backend/docs/architecture/SCHEMA-DB.md`). «Ninguno» si no aplica.>

## Casos límite
<Vacíos, duplicados, datos corruptos, redondeo, límites, concurrencia, errores de red...>

## Fuera de alcance
<Lo que explícitamente NO se hace en esta iteración.>

## Criterios de finalización
<Ej.: cada RF [BE] con test en verde, cada RF [FE] con su recorrido manual aprobado, cada RF [INFRA] con su verificación manual sobre el servidor, contrato y esquema actualizados, pytest + typecheck + build en verde.>

## Dudas abiertas
- [NECESITA ACLARACIÓN] <duda>
