# Spec NNN — <Nombre del cambio>

## Contexto y objetivo
<Qué problema resuelve y por qué merece la pena. Un párrafo.>

## Actores
<Quién o qué usa el cambio: rol de usuario, el frontend, un proceso, un importador...>

## Historias de usuario
- H1: Como <rol> quiero <acción> para <beneficio>.

## Requisitos funcionales (criterios de aceptación en EARS)
- RF-1: CUANDO <evento>, EL SISTEMA <respuesta> (salida/resultado esperado).
- RF-2: SI <condición no deseada>, ENTONCES EL SISTEMA <respuesta> (código HTTP y `detail`).
- RF-3: MIENTRAS <estado>, EL SISTEMA <respuesta>.
- RF-4: EL SISTEMA <comportamiento permanente>.

## Requisitos no funcionales
<Solo los que apliquen: rendimiento, seguridad, permisos por rol, concurrencia, transaccionalidad...>

## Impacto en contrato y esquema
<Endpoints nuevos o modificados (sección de `docs/architecture/API-CONTRACT.md`) y tablas o columnas afectadas (`docs/architecture/SCHEMA-DB.md`). «Ninguno» si no aplica.>

## Casos límite
<Vacíos, duplicados, datos corruptos, redondeo, límites, concurrencia...>

## Fuera de alcance
<Lo que explícitamente NO se hace en esta iteración.>

## Criterios de finalización
<Ej.: cada RF con al menos un test en verde, `poetry run pytest` en verde, 100 % de cobertura en `domain/`, contrato y esquema actualizados.>

## Dudas abiertas
- [NECESITA ACLARACIÓN] <duda>
