/**
 * Hora local actual, refrescada cada `intervalMs` (por defecto 30 s).
 */

import { useEffect, useState } from 'react'

export function useClock(intervalMs = 30_000): Date {
  const [now, setNow] = useState(() => new Date())

  useEffect(() => {
    const id = window.setInterval(() => setNow(new Date()), intervalMs)
    return () => window.clearInterval(id)
  }, [intervalMs])

  return now
}
