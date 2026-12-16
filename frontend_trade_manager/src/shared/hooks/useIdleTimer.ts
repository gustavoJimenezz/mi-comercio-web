/**
 * Llama a `onIdle` tras `timeoutMinutes` sin actividad del usuario (teclado, lector de barras,
 * mouse, toque o scroll). Cualquier actividad reinicia la cuenta. Con `enabled = false` no cuenta.
 *
 * `onActivity` (opcional) se llama ante actividad, como mucho una vez cada `activityThrottleMs`:
 * sirve para avisar al servidor que el usuario sigue presente aunque no haga requests.
 */

import { useEffect, useRef } from 'react'

const ACTIVITY_EVENTS = ['keydown', 'pointerdown', 'pointermove', 'wheel', 'touchstart'] as const

interface IdleTimerOptions {
  timeoutMinutes: number
  onIdle: () => void
  onActivity?: () => void
  activityThrottleMs?: number
  enabled?: boolean
}

export function useIdleTimer({
  timeoutMinutes,
  onIdle,
  onActivity,
  activityThrottleMs = 60_000,
  enabled = true,
}: IdleTimerOptions): void {
  // Refs para no reiniciar el temporizador cuando cambia la identidad de los callbacks.
  const onIdleRef = useRef(onIdle)
  const onActivityRef = useRef(onActivity)
  useEffect(() => {
    onIdleRef.current = onIdle
    onActivityRef.current = onActivity
  }, [onIdle, onActivity])

  useEffect(() => {
    if (!enabled || timeoutMinutes <= 0) return
    const timeoutMs = timeoutMinutes * 60_000
    let timer = window.setTimeout(() => onIdleRef.current(), timeoutMs)
    let lastActivityNotice = Date.now()

    const handleActivity = () => {
      window.clearTimeout(timer)
      timer = window.setTimeout(() => onIdleRef.current(), timeoutMs)
      const now = Date.now()
      if (now - lastActivityNotice >= activityThrottleMs) {
        lastActivityNotice = now
        onActivityRef.current?.()
      }
    }

    ACTIVITY_EVENTS.forEach((event) => window.addEventListener(event, handleActivity, { passive: true }))
    return () => {
      window.clearTimeout(timer)
      ACTIVITY_EVENTS.forEach((event) => window.removeEventListener(event, handleActivity))
    }
  }, [timeoutMinutes, enabled, activityThrottleMs])
}
