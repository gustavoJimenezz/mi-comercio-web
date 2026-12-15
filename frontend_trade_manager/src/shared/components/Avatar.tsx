/**
 * Avatar circular de una persona: la imagen de `url` o, si no hay (o no carga), sus iniciales.
 * Decorativo: el nombre siempre se muestra al lado, así que la imagen no tiene texto alternativo.
 */

import { useState } from 'react'
import './Avatar.css'

export type AvatarSize = 'sm' | 'md' | 'lg' | 'xl'

interface AvatarProps {
  name: string
  /** URL de la imagen (`avatar_url` de la API); `null` muestra las iniciales. */
  url: string | null
  size?: AvatarSize
}

/** Hasta dos iniciales en mayúscula ("Ana López" → "AL"). */
function initials(name: string): string {
  const words = name.trim().split(/\s+/).filter(Boolean)
  const letters = words.length > 1 ? [words[0][0], words[words.length - 1][0]] : [words[0]?.[0] ?? '?']
  return letters.join('').toUpperCase()
}

export function Avatar({ name, url, size = 'md' }: AvatarProps) {
  // Se guarda la URL que falló: si cambia, se vuelve a intentar.
  const [failedUrl, setFailedUrl] = useState<string | null>(null)
  const showImage = url !== null && url !== failedUrl

  return (
    <span className={`avatar avatar-${size}`} aria-hidden="true">
      {showImage ? (
        <img className="avatar-img" src={url} alt="" draggable={false} onError={() => setFailedUrl(url)} />
      ) : (
        initials(name)
      )}
    </span>
  )
}
