import { useEffect, useRef, useImperativeHandle, forwardRef } from 'react'

const HEYGEN_API = 'https://api.heygen.com'
const M3_BASE = import.meta?.env?.VITE_MODULE3_URL || 'http://localhost:8003'

async function heyFetch(path, method, apiKey, body) {
  const res = await fetch(`${HEYGEN_API}${path}`, {
    method,
    headers: { 'X-Api-Key': apiKey, 'Content-Type': 'application/json' },
    body: body ? JSON.stringify(body) : undefined,
  })
  return res
}

/**
 * Self-contained HeyGen streaming avatar component.
 * Fetches the API key from the backend, then calls HeyGen directly from the browser
 * (bypassing the corporate proxy that blocks Python httpx but allows browser traffic).
 *
 * Props:
 *   interviewId  — the backend interview session id (for token verification)
 *   onReady      — called when video stream is live
 *   onError      — called on unrecoverable error
 *
 * Ref exposes:
 *   speak(text)  — sends a speak task to the avatar; returns a Promise<bool>
 */
const HeyGenStreamPlayer = forwardRef(function HeyGenStreamPlayer(
  { interviewId, onReady, onError },
  ref,
) {
  const videoRef = useRef(null)
  const pcRef = useRef(null)
  const apiKeyRef = useRef(null)
  const heySessionRef = useRef(null) // HeyGen's own session_id (UUID)

  // Expose speak() to parent via ref
  useImperativeHandle(ref, () => ({
    async speak(text) {
      if (!apiKeyRef.current || !heySessionRef.current) return false
      try {
        const r = await heyFetch(
          '/v1/streaming.task',
          'POST',
          apiKeyRef.current,
          { session_id: heySessionRef.current, text, task_type: 'talk' },
        )
        return r.ok
      } catch {
        return false
      }
    },
  }))

  useEffect(() => {
    if (!interviewId) return

    let cancelled = false
    let pc = null

    async function connect() {
      try {
        // 1. Get API key + avatar config from backend
        const tokenRes = await fetch(`${M3_BASE}/heygen/token`)
        if (!tokenRes.ok) throw new Error('token fetch failed')
        const { api_key, avatar_id, avatar_style } = await tokenRes.json()
        if (!api_key) throw new Error('no api_key in token response')
        apiKeyRef.current = api_key

        if (cancelled) return

        // 2. Create streaming session at HeyGen (browser → HeyGen direct)
        const body = avatar_id ? { avatar_id, avatar_style: avatar_style || 'normal' } : {}
        const newRes = await heyFetch('/v1/streaming.new', 'POST', api_key, body)
        if (!newRes.ok) throw new Error(`streaming.new ${newRes.status}`)
        const newData = (await newRes.json()).data ?? {}
        const { session_id, sdp: sdpOffer, ice_servers } = newData
        if (!session_id || !sdpOffer) throw new Error('invalid streaming.new response')
        heySessionRef.current = session_id

        if (cancelled) {
          // Clean up orphaned session
          heyFetch('/v1/streaming.stop', 'DELETE', api_key, { session_id }).catch(() => {})
          return
        }

        // 3. Set up WebRTC peer connection
        pc = new RTCPeerConnection({ iceServers: ice_servers ?? [] })
        pcRef.current = pc

        pc.ontrack = (evt) => {
          if (cancelled) return
          if (videoRef.current && evt.streams[0]) {
            videoRef.current.srcObject = evt.streams[0]
            onReady?.()
          }
        }

        pc.onconnectionstatechange = () => {
          if (cancelled) return
          const s = pc.connectionState
          if (s === 'failed' || s === 'disconnected') onError?.()
        }

        await pc.setRemoteDescription({ type: 'offer', sdp: sdpOffer })
        const answer = await pc.createAnswer()
        await pc.setLocalDescription(answer)

        if (cancelled) return

        // 4. Send SDP answer to HeyGen to start the stream
        const startRes = await heyFetch('/v1/streaming.start', 'POST', api_key, {
          session_id,
          sdp: answer.sdp,
        })
        if (!startRes.ok) throw new Error(`streaming.start ${startRes.status}`)
      } catch (err) {
        if (!cancelled) {
          console.error('HeyGenStreamPlayer error:', err)
          onError?.()
        }
      }
    }

    connect()

    return () => {
      cancelled = true
      if (pcRef.current) {
        pcRef.current.close()
        pcRef.current = null
      }
      const sessId = heySessionRef.current
      const key = apiKeyRef.current
      if (sessId && key) {
        heyFetch('/v1/streaming.stop', 'DELETE', key, { session_id: sessId }).catch(() => {})
        heySessionRef.current = null
      }
    }
  }, [interviewId]) // eslint-disable-line react-hooks/exhaustive-deps

  if (!interviewId) return null

  return (
    <video
      ref={videoRef}
      autoPlay
      playsInline
      style={{ width: '100%', height: '100%', objectFit: 'cover' }}
    />
  )
})

export default HeyGenStreamPlayer
