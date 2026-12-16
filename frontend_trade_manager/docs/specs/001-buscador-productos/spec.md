# Spec 001 — Buscador de productos del POS

> Retroactiva: la feature ya está entregada. Fuente: `doc/architecture/BUSCADOR-PRODUCTOS.md` (se conserva como registro histórico).

## Contexto y objetivo
En la pantalla de venta (F1), el cajero tiene que encontrar rápido la variante que va a vender. A veces escanea el código de barras y a veces escribe el nombre, la presentación o la categoría, con errores de tipeo o sin acentos. Esta feature da un buscador único que tolera esos errores y nunca bloquea el input, para que el lector de barras no pierda caracteres mientras se espera al servidor. Incluye backend (búsqueda y ranking) y frontend (constitución §4). Contrato: `doc/architecture/API-CONTRACT.md`, `GET /api/products/search` y `GET /api/products/barcode/{code}`.

## Usuarios / actores
- **Cajero** (cualquier rol con sesión), en la pantalla de venta.

## Historias de usuario
- H1: Como cajero quiero escanear un código y que el producto entre directo, sin tocar el mouse.
- H2: Como cajero quiero buscar por nombre aunque lo escriba mal o en otro orden, para encontrar el producto igual.
- H3: Como cajero quiero buscar por categoría o presentación cuando no recuerdo el nombre exacto.

## Requisitos funcionales (criterios de aceptación en EARS)

### Búsqueda en vivo
- RF-1: CUANDO el cajero escriba 2 o más caracteres y deje de escribir 250 ms, EL SISTEMA buscará variantes por código, nombre, presentación o categoría y mostrará un desplegable con los resultados.
- RF-2: MIENTRAS el texto tenga menos de 2 caracteres, EL SISTEMA no buscará y ocultará el desplegable.
- RF-3: EL SISTEMA mostrará en cada resultado el nombre, la categoría (si tiene), el código (si tiene), el stock con su unidad (resaltado si está bajo) y el precio en formato es-AR.
- RF-4: MIENTRAS se espera al servidor, EL SISTEMA mostrará «Buscando…» sin bloquear el input.
- RF-5: CUANDO llegue una respuesta que no corresponde al último texto escrito, EL SISTEMA la descartará.
- RF-6: SI la búsqueda no encuentra nada, ENTONCES EL SISTEMA mostrará «Sin resultados para "<texto>"».
- RF-7: SI la búsqueda falla, ENTONCES EL SISTEMA mostrará el `detail` del backend o «No se pudo buscar el producto.» en el desplegable.

### Teclado y selección
- RF-8: MIENTRAS haya resultados, EL SISTEMA moverá el resaltado con ↑/↓ y mantendrá visible el resultado resaltado.
- RF-9: CUANDO el cajero pulse Enter y los resultados correspondan al texto actual, EL SISTEMA elegirá el resultado resaltado.
- RF-10: CUANDO el cajero pulse Enter con un texto de solo dígitos (escáner), EL SISTEMA buscará primero el código exacto, sin esperar el debounce, y elegirá esa variante si existe.
- RF-11: SI el código exacto no existe (404), ENTONCES EL SISTEMA hará una búsqueda por texto con ese valor.
- RF-12: CUANDO el cajero pulse Enter con un texto que todavía no tiene resultados, EL SISTEMA buscará en el momento y, si hay un único resultado, lo elegirá directamente.
- RF-13: CUANDO el cajero haga clic en un resultado, EL SISTEMA lo elegirá sin que el input pierda el foco.
- RF-14: CUANDO se elija una variante, EL SISTEMA la agregará al carrito, limpiará el buscador y devolverá el foco al input.
- RF-15: CUANDO el cajero pulse Esc, EL SISTEMA limpiará el texto y los resultados.
- RF-16: EL SISTEMA tendrá el foco en el buscador al abrir la pantalla de venta y lo expondrá como un combobox accesible (`role="combobox"` con `listbox`).

### Ranking (backend)
- RF-17: EL SISTEMA encontrará variantes activas aunque las palabras estén en otro orden, con otras mayúsculas o sin acentos (paso exacto: cada palabra contenida en nombre, presentación, categoría o código).
- RF-18: SI el paso exacto no encuentra nada y la consulta tiene 3 o más caracteres, ENTONCES EL SISTEMA buscará por similitud de trigramas, para tolerar errores de tipeo.
- RF-19: EL SISTEMA ordenará los resultados por relevancia. Pesos: nombre 1.0, código 1.0, presentación 0.9, categoría 0.8. Bonificaciones: código exacto +2.0, código que empieza con la consulta +0.5, nombre que empieza con la consulta +0.3. Descarta los candidatos con alguna palabra por debajo de 0.5. Devuelve como mucho 50 resultados.

## Requisitos no funcionales
- Meta de performance: búsqueda por nombre en menos de 50 ms con 5.000 registros.
- El scoring son funciones puras sin dependencias externas, compatibles con CPU sin AVX2.
- UI no bloqueante (constitución §7): el input nunca queda deshabilitado esperando al servidor.

## Casos límite
- Escáner que tipea muy rápido y Enter: el Enter no espera el debounce (RF-10).
- Respuesta lenta de una búsqueda vieja que llega después de una nueva: se descarta (RF-5).
- Código numérico que no es un código de barras (por ejemplo, «7up»): con 404 se busca por texto (RF-11).
- Enter con resultados de un texto anterior: no se elige un resultado viejo, se busca de nuevo (RF-9, RF-12).
- Variante sin código o sin categoría: esos datos no se muestran (RF-3).

## Fuera de alcance
- El carrito en sí (cantidades, variantes por peso, vista según `business_mode`): sección «Venta / POS» del backlog, que todavía no tiene spec.
- «Consultar precio» (F10): usa su propia búsqueda (`usePriceCheckSearch`) y no agrega al carrito.
- Uso del índice FULLTEXT de `products.name`: sigue en el esquema, pero este buscador no lo usa.

## Criterios de finalización
- [x] `poetry run pytest` pasa (`tests/unit/infrastructure/test_text_matching.py`).
- [x] `npm run build` pasa.
- [x] Elegir una variante la agrega al carrito (pendiente del original, ya resuelto con `useCartStore.addVariant`).
- [ ] Escanear un código existente agrega el producto sin tocar el mouse, y el foco vuelve al buscador.
- [ ] Buscar con un error de tipeo («cocacola», «galletita») encuentra el producto.

## Dudas abiertas
- [NECESITA ACLARACIÓN] El paso aproximado recorre en memoria todas las variantes activas. Con catálogos mucho mayores a 5.000 variantes, ¿se evalúa una caché o un índice de trigramas? Hoy no hay un catálogo que lo requiera.
