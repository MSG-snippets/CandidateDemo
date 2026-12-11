import { useEffect, useRef, useImperativeHandle, forwardRef, useState } from 'react'

const M3_BASE = import.meta?.env?.VITE_MODULE3_URL || 'http://localhost:8003'
const HEYGEN_API = 'https://api.heygen.com'

// ── Web Speech API fallback ───────────────────────────────────────────────────
function speakWithSpeechAPI(text) {
  if (!window.speechSynthesis) return
  window.speechSynthesis.cancel()
  const utt = new SpeechSynthesisUtterance(text)
  utt.rate = 0.92
  utt.pitch = 1.0
  // prefer a neutral English voice
  const voices = window.speechSynthesis.getVoices()
  const preferred = voices.find(v =>
    /en[-_](US|GB|AU)/i.test(v.lang) && !/zira|hazel|anna/i.test(v.name)
  ) || voices.find(v => /en/i.test(v.lang))
  if (preferred) utt.voice = preferred
  window.speechSynthesis.speak(utt)
  return utt
}

// ── Animated fallback avatar (SVG silhouette + speaking pulse) ────────────────
function FallbackAvatar({ speaking }) {
  return (
    <div style={{
      width: '100%', height: '100%', display: 'flex', flexDirection: 'column',
      alignItems: 'center', justifyContent: 'center', position: 'relative',
      background: 'linear-gradient(135deg, #1e1b4b 0%, #312e81 100%)',
    }}>
      {/* Avatar silhouette */}
      <svg viewBox="0 0 80 80" width="60" height="60" style={{ zIndex: 1 }}>
        <circle cx="40" cy="28" r="16" fill="#818cf8" opacity="0.9" />
        <ellipse cx="40" cy="68" rx="24" ry="18" fill="#818cf8" opacity="0.9" />
      </svg>
      {/* Speaking indicator */}
      {speaking && (
        <div style={{ display: 'flex', gap: 3, marginTop: 8, zIndex: 1 }}>
          {[0, 1, 2, 3, 4].map(i => (
            <div key={i} style={{
              width: 3, borderRadius: 2,
              background: '#a5b4fc',
              animation: `speakBar 0.6s ease-in-out ${i * 0.1}s infinite alternate`,
              height: `${8 + i * 4}px`,
            }} />
          ))}
        </div>
      )}
      <style>{`
        @keyframes speakBar {
          from { transform: scaleY(0.4); opacity: 0.5; }
          to   { transform: scaleY(1.4); opacity: 1; }
        }
      `}</style>
    </div>
  )
}

// ── Main component ────────────────────────────────────────────────────────────
/**
 * Streaming avatar component.
 * Tries HeyGen WebRTC first; falls back to Web Speech API if HeyGen is
 * unreachable (e.g. blocked by corporate proxy).
 *
 * Props:  interviewId, onReady, onError
 * Ref:    speak(text) → Promise<boolean>
 */
const HeyGenStreamPlayer = forwardRef(function HeyGenStreamPlayer(
  { interviewId, onReady, onError },
  ref,
) {
  const videoRef     = useRef(null)
  const pcRef        = useRef(null)
  const apiKeyRef    = useRef(null)
  const heySessionRef = useRef(null)
  const [mode, setMode] = useState('loading') // 'loading' | 'webrtc' | 'speech'
  const [speaking, setSpeaking] = useState(false)

  useImperativeHandle(ref, () => ({
    async speak(text) {
      if (mode === 'webrtc' && apiKeyRef.current && heySessionRef.current) {
        try {
          const r = await fetch(`${HEYGEN_API}/v1/streaming.task`, {
            method: 'POST',
            headers: { 'X-Api-Key': apiKeyRef.current, 'Content-Type': 'application/json' },
            body: JSON.stringify({ session_id: heySessionRef.current, text, task_type: 'talk' }),
          })
          if (r.ok) return true
        } catch {}
      }
      // Speech API fallback
      setSpeaking(true)
      const utt = speakWithSpeechAPI(text)
      if (utt) {
        utt.onend = () => setSpeaking(false)
        utt.onerror = () => setSpeaking(false)
      } else {
        setTimeout(() => setSpeaking(false), text.length * 55)
      }
      return true
    },
  }), [mode])

  useEffect(() => {
    if (!interviewId) return
    let cancelled = false

    async function tryHeyGen() {
      try {
        // 1. Get token
        const tokRes = await fetch(`${M3_BASE}/heygen/token`)
        if (!tokRes.ok) throw new Error('token failed')
        const { api_key, avatar_id, avatar_style } = await tokRes.json()
        if (!api_key) throw new Error('no api_key')
        apiKeyRef.current = api_key

        if (cancelled) return

        // 2. Create HeyGen session (direct from browser — works if proxy allows it)
        const body = avatar_id ? { avatar_id, avatar_style: avatar_style || 'normal' } : {}
        const newRes = await fetch(`${HEYGEN_API}/v1/streaming.new`, {
          method: 'POST',
          headers: { 'X-Api-Key': api_key, 'Content-Type': 'application/json' },
          body: JSON.stringify(body),
          signal: AbortSignal.timeout(12000),
        })
        if (!newRes.ok) throw new Error(`streaming.new ${newRes.status}`)
        const newData = (await newRes.json()).data ?? {}
        const { session_id, sdp: sdpOffer, ice_servers } = newData
        if (!session_id || !sdpOffer) throw new Error('bad response')
        heySessionRef.current = session_id

        if (cancelled) {
          fetch(`${HEYGEN_API}/v1/streaming.stop`, {
            method: 'DELETE',
            headers: { 'X-Api-Key': api_key, 'Content-Type': 'application/json' },
            body: JSON.stringify({ session_id }),
          }).catch(() => {})
          return
        }

        // 3. WebRTC
        const pc = new RTCPeerConnection({ iceServers: ice_servers ?? [] })
        pcRef.current = pc
        pc.ontrack = (evt) => {
          if (cancelled) return
          if (videoRef.current && evt.streams[0]) {
            videoRef.current.srcObject = evt.streams[0]
            setMode('webrtc')
            onReady?.()
          }
        }
        pc.onconnectionstatechange = () => {
          if (cancelled) return
          if (pc.connectionState === 'failed' || pc.connectionState === 'disconnected') {
            fallbackToSpeech()
          }
        }
        await pc.setRemoteDescription({ type: 'offer', sdp: sdpOffer })
        const answer = await pc.createAnswer()
        await pc.setLocalDescription(answer)
        if (cancelled) return

        // 4. Start stream
        const startRes = await fetch(`${HEYGEN_API}/v1/streaming.start`, {
          method: 'POST',
          headers: { 'X-Api-Key': api_key, 'Content-Type': 'application/json' },
          body: JSON.stringify({ session_id, sdp: answer.sdp }),
          signal: AbortSignal.timeout(12000),
        })
        if (!startRes.ok) throw new Error(`streaming.start ${startRes.status}`)
      } catch (err) {
        if (!cancelled) {
          console.warn('HeyGen unavailable, using Web Speech API:', err.message)
          fallbackToSpeech()
        }
      }
    }

    function fallbackToSpeech() {
      setMode('speech')
      onReady?.()
    }

    tryHeyGen()

    return () => {
      cancelled = true
      if (pcRef.current) { pcRef.current.close(); pcRef.current = null }
      const sessId = heySessionRef.current
      const key = apiKeyRef.current
      if (sessId && key) {
        fetch(`${HEYGEN_API}/v1/streaming.stop`, {
          method: 'DELETE',
          headers: { 'X-Api-Key': key, 'Content-Type': 'application/json' },
          body: JSON.stringify({ session_id: sessId }),
        }).catch(() => {})
        heySessionRef.current = null
      }
      window.speechSynthesis?.cancel()
    }
  }, [interviewId]) // eslint-disable-line react-hooks/exhaustive-deps

  if (!interviewId) return null

  if (mode === 'webrtc') {
    return (
      <video ref={videoRef} autoPlay playsInline
        style={{ width: '100%', height: '100%', objectFit: 'cover' }} />
    )
  }

  return <FallbackAvatar speaking={speaking} />
})

export default HeyGenStreamPlayer
