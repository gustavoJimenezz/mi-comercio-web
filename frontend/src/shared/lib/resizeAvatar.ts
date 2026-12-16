/**
 * Prepara una imagen elegida por el usuario para subirla como avatar: la recorta al cuadrado
 * central y la reduce a 256×256. Así viaja una imagen de pocos KB en vez de una foto de varios MB,
 * y se descartan los metadatos (EXIF, ubicación) del archivo original.
 */

/** Lado en píxeles del avatar final. */
export const AVATAR_SIZE = 256

const ACCEPTED_TYPES = new Set(['image/jpeg', 'image/png', 'image/webp'])

/** Valor del atributo `accept` del `<input type="file">`. */
export const AVATAR_ACCEPT = 'image/jpeg,image/png,image/webp'

function canvasToBlob(canvas: HTMLCanvasElement, type: string, quality: number): Promise<Blob | null> {
  return new Promise((resolve) => canvas.toBlob(resolve, type, quality))
}

/**
 * Recorta y reduce la imagen.
 *
 * @throws Error con un mensaje para mostrar si el archivo no es una imagen soportada o no se puede leer.
 * @returns Imagen WEBP (o JPEG si el navegador no codifica WEBP) de `AVATAR_SIZE`×`AVATAR_SIZE`.
 */
export async function resizeAvatar(file: File): Promise<Blob> {
  if (!ACCEPTED_TYPES.has(file.type)) throw new Error('Elegí una imagen JPG, PNG o WEBP.')

  let bitmap: ImageBitmap
  try {
    bitmap = await createImageBitmap(file)
  } catch {
    throw new Error('No se pudo leer la imagen.')
  }

  const side = Math.min(bitmap.width, bitmap.height)
  const canvas = document.createElement('canvas')
  canvas.width = AVATAR_SIZE
  canvas.height = AVATAR_SIZE
  const ctx = canvas.getContext('2d')
  if (!ctx) {
    bitmap.close()
    throw new Error('No se pudo procesar la imagen.')
  }
  // Fondo blanco: las transparencias de un PNG no quedan negras al pasar a JPEG.
  ctx.fillStyle = '#ffffff'
  ctx.fillRect(0, 0, AVATAR_SIZE, AVATAR_SIZE)
  ctx.imageSmoothingQuality = 'high'
  ctx.drawImage(
    bitmap,
    (bitmap.width - side) / 2,
    (bitmap.height - side) / 2,
    side,
    side,
    0,
    0,
    AVATAR_SIZE,
    AVATAR_SIZE,
  )
  bitmap.close()

  // `toBlob` devuelve PNG si no soporta el tipo pedido: se verifica y, si no, se usa JPEG.
  const webp = await canvasToBlob(canvas, 'image/webp', 0.85)
  if (webp && webp.type === 'image/webp') return webp
  const jpeg = await canvasToBlob(canvas, 'image/jpeg', 0.88)
  if (!jpeg) throw new Error('No se pudo procesar la imagen.')
  return jpeg
}
