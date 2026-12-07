import { useEffect, useRef } from 'react'

const M3_URL = (import.meta?.env?.VITE_MODULE3_URL ?? 'http://localhost:8007').replace(/\/$/, '')

// Rhubarb shape → gap fraction of max_gap_px
// X=silence/B=closed → 0, C/F=narrow → 0.15, A/D/E=medium → 0.40, G/H=wide → 0.75-0.95
const SHAPE_GAP = {
  X: 0,
  B: 0,
  C: 0.15,
  F: 0.15,
  A: 0.40,
  D: 0.40,
  E: 0.40,
  G: 0.75,
  H: 0.95,
}

function findActiveCue(cues, elapsed) {
  if (!cues || cues.length === 0) return null
  for (let i = 0; i < cues.length; i++) {
    if (elapsed >= cues[i].start && elapsed < cues[i].end) return cues[i]
  }
  return null
}

/**
 * Photo-based talking head.  Loads a presenter photo + mouth-landmark JSON
 * from the module-3 backend, then animates the mouth region every rAF tick.
 *
 * Two animation modes:
 *  - Cue mode:  `cuesRef.current` is a non-empty array of Rhubarb cue objects
 *               `{start, end, value}`.  `audioStartRef.current` is the
 *               AudioContext.currentTime when playback started.
 *  - Amplitude: fallback when cues are absent; reads `mouthOpenRef.current`
 *               (0–1) exactly as before.
 *
 * Renders nothing (transparent) when the backend has no presenter photo.
 */
export default function TalkingHeadCanvas({ mouthOpenRef, cuesRef, audioStartRef, onReady, onUnavailable }) {
  const canvasRef = useRef(null)

  useEffect(() => {
    let alive = true
    let rafId  = null

    const init = async () => {
      try {
        // ── 1. Fetch mouth landmarks ──────────────────────────────────────
        const lmRes = await fetch(`${M3_URL}/presenter/landmarks`)
        if (!lmRes.ok) { onUnavailable?.(); return }
        const lm = await lmRes.json()
        if (lm.available === false || !lm.split_y) { onUnavailable?.(); return }

        // ── 2. Load presenter photo ───────────────────────────────────────
        const img = new Image()
        img.crossOrigin = 'anonymous'
        await new Promise((res, rej) => {
          img.onload = res
          img.onerror = rej
          img.src = `${M3_URL}/presenter/photo?_=${Date.now()}`
        })
        if (!alive) return

        onReady?.()

        const canvas = canvasRef.current
        if (!canvas) return
        const ctx = canvas.getContext('2d')

        const {
          width: imgW, height: imgH,
          upper_lip_y, split_y, max_gap_px,
          mouth_left_x, mouth_right_x, mouth_center_x,
        } = lm

        const mLX = mouth_left_x  ?? imgW * 0.33
        const mRX = mouth_right_x ?? imgW * 0.67
        const mCX = mouth_center_x ?? imgW * 0.50

        // ── 3. Shared draw helper ─────────────────────────────────────────
        const drawGap = (gap) => {
          const W = canvas.width
          const H = canvas.height
          const sx = W / imgW
          const sy = H / imgH

          const splitY = split_y * sy
          ctx.clearRect(0, 0, W, H)

          if (gap < 1.5) {
            ctx.drawImage(img, 0, 0, W, H)
            return
          }

          // Top portion (forehead → upper lip area)
          ctx.drawImage(img, 0, 0, imgW, split_y, 0, 0, W, splitY)

          // Lower portion shifted down by gap
          const tailSrc = imgH - split_y
          ctx.drawImage(img, 0, split_y, imgW, tailSrc, 0, splitY + gap, W, tailSrc * sy)

          // Dark mouth interior
          const mouthHalfW = ((mRX - mLX) * sx) * 0.42
          const grd = ctx.createRadialGradient(
            mCX * sx, splitY + gap * 0.35, 0,
            mCX * sx, splitY + gap * 0.35, mouthHalfW,
          )
          grd.addColorStop(0,   '#1c0808')
          grd.addColorStop(0.7, '#280d0d')
          grd.addColorStop(1,   '#1c0808')
          ctx.save()
          ctx.beginPath()
          ctx.ellipse(mCX * sx, splitY + gap * 0.5, mouthHalfW, gap * 0.52, 0, 0, Math.PI * 2)
          ctx.fillStyle = grd
          ctx.fill()
          ctx.restore()

          // Upper teeth
          if (gap > 5) {
            ctx.save()
            ctx.beginPath()
            ctx.ellipse(mCX * sx, splitY + gap * 0.18, mouthHalfW * 0.82, gap * 0.22, 0, 0, Math.PI)
            ctx.fillStyle = 'rgba(255, 252, 230, 0.82)'
            ctx.fill()
            ctx.restore()
          }

          // Lower teeth hint
          if (gap > 10) {
            ctx.save()
            ctx.beginPath()
            ctx.ellipse(mCX * sx, splitY + gap * 0.82, mouthHalfW * 0.70, gap * 0.16, 0, Math.PI, 0)
            ctx.fillStyle = 'rgba(245, 240, 215, 0.60)'
            ctx.fill()
            ctx.restore()
          }
        }

        // ── 4. Animation loop ─────────────────────────────────────────────
        const draw = () => {
          if (!alive) return

          const W = canvas.width
          const H = canvas.height
          const sy = H / imgH

          const cues = cuesRef?.current
          let gap

          if (cues && cues.length > 0) {
            // Cue-driven mode
            const start = audioStartRef?.current ?? 0
            const elapsed = (typeof performance !== 'undefined' ? performance.now() / 1000 : 0) - start
            const cue = findActiveCue(cues, elapsed)
            const shape = cue?.value ?? 'X'
            const fraction = SHAPE_GAP[shape] ?? 0
            gap = fraction * max_gap_px * sy
          } else {
            // Amplitude fallback
            const mo = Math.max(0, Math.min(1, mouthOpenRef?.current ?? 0))
            gap = mo * max_gap_px * sy
          }

          drawGap(gap)
          rafId = requestAnimationFrame(draw)
        }

        draw()
      } catch {
        onUnavailable?.()
      }
    }

    init()

    return () => {
      alive = false
      cancelAnimationFrame(rafId)
    }
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  return <canvas ref={canvasRef} className="absolute inset-0 w-full h-full" />
}
