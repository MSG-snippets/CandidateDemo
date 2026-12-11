import { useEffect, useRef } from 'react'
import { heyGenStart, stopHeyGenSession } from '../api'

/**
 * Establishes a WebRTC peer connection to HeyGen and renders the avatar video stream.
 * Renders nothing when sessionId is null/undefined (graceful degradation, R7).
 */
export default function HeyGenStreamPlayer({ sessionId, sdpOffer, iceServers, onReady, onError }) {
  const videoRef = useRef(null)
  const pcRef = useRef(null)

  useEffect(() => {
    if (!sessionId || !sdpOffer) return

    let pc = null
    let cancelled = false

    async function connect() {
      try {
        pc = new RTCPeerConnection({ iceServers: iceServers ?? [] })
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
          if (pc.connectionState === 'failed' || pc.connectionState === 'disconnected') {
            onError?.()
          }
        }

        await pc.setRemoteDescription({ type: 'offer', sdp: sdpOffer })
        const answer = await pc.createAnswer()
        await pc.setLocalDescription(answer)

        if (cancelled) return
        await heyGenStart(sessionId, answer.sdp)
      } catch (err) {
        if (!cancelled) onError?.()
      }
    }

    connect()

    return () => {
      cancelled = true
      if (pcRef.current) {
        pcRef.current.close()
        pcRef.current = null
      }
      if (sessionId) {
        stopHeyGenSession(sessionId).catch(() => {})
      }
    }
  }, [sessionId, sdpOffer]) // eslint-disable-line react-hooks/exhaustive-deps

  if (!sessionId) return null

  return (
    <video
      ref={videoRef}
      autoPlay
      playsInline
      style={{ width: '100%', height: '100%', objectFit: 'cover' }}
    />
  )
}
