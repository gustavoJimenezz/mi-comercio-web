# Tareas 001 — Buscador de productos del POS

> Retroactivas: documentan lo ya entregado. Completas.

- [x] T1 — Backend: búsqueda tolerante (palabras en otro orden, acentos, errores de tipeo), orden por relevancia y `category_name` en la respuesta (RF-3, RF-17–RF-19) · Hecho cuando: una búsqueda con las palabras desordenadas o con un error de tipeo devuelve el producto.
- [x] T2 — Servicio y hook `useProductSearch`: debounce, descarte de respuestas viejas, errores, teclado y escáner (RF-1, RF-2, RF-5, RF-7–RF-12, RF-15) · Hecho cuando: escribir, navegar con ↑/↓ y escanear un código funcionan desde el teclado.
- [x] T3 — `ProductSearch`: desplegable de resultados, estados, clic sin perder el foco, alta al carrito y foco al abrir la venta (RF-3, RF-4, RF-6, RF-13, RF-14, RF-16) · Hecho cuando: elegir un resultado lo agrega al carrito y el buscador queda limpio y con foco.

Cobertura: RF-1 a RF-19 aparecen en al menos una tarea.
