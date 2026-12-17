import { forwardRef, useEffect, useImperativeHandle, useRef } from 'react'
import '../avatar-kit/avatar-animations.css'
import '../avatar-kit/avatar-engine.js' // registers window.AvatarEngine

// Local avatar player. Replaces the HeyGen stream player with the AI Interviewer
// Avatars kit. Exposes the same contract the interview page already uses:
//   ref.speak(text) -> Promise<boolean>, props.onReady(), props.onError(err).

// Interviewer assignment follows the kit's integration guide:
// Kavya for AI roles, Ananya for core engineering roles.
const AI_ROLE = /\b(ai|ml|llm|rag|agentic|generative|neural)\b/i

export function pickInterviewer(jobTitle) {
  return AI_ROLE.test(jobTitle || '') ? 'kavya' : 'ananya'
}

const ASSET_BASE = '/avatars' // portraits live in public/avatars (not committed to git)
const POLL_MS = 150
const SPEECH_START_TIMEOUT_MS = 3000
const SPEECH_MAX_MS = 120000

const INTERVIEWERS = {
  ananya: {
    name: 'Ananya',
    emblem: '🐍 Python Emblem · Core Roles',
    subtitle: 'Python, Java, Full-Stack & Core Lead',
  },
  kavya: {
    name: 'Kavya',
    emblem: '🧠 Neural Emblem · AI Roles',
    subtitle: 'Agentic AI, RAG, ML & Neural Architect',
  },
}

function AvatarCard({ id, active }) {
  const info = INTERVIEWERS[id]
  return (
    <div
      id={`avatar-card-${id}`}
      className={`avatar-card${active ? ' active-speaker' : ''}`}
      data-avatar={id}
      style={{ display: active ? '' : 'none' }}
    >
      {/* The engine fills this select with the best female voice and speaks with it. */}
      <select id={`voice-select-${id}`} hidden aria-hidden="true" />
      <div className="emblem-chip">{info.emblem}</div>
      <div className="avatar-stage">
        <div className="wave-ring wave-1" />
        <div className="wave-ring wave-2" />
        <div className="wave-ring wave-3" />
        <div className="listen-halo" />
        <div className="avatar-frame">
          <img src={`${ASSET_BASE}/${id}-open.png`} alt={`${info.name}, eyes open`} className="avatar-img avatar-open" />
          <img src={`${ASSET_BASE}/${id}-closed.png`} alt={`${info.name}, eyes closed`} className="avatar-img avatar-closed" />
          <canvas className="lip-sync-canvas" width="400" height="400" />
        </div>
      </div>
      <div className="avatar-info">
        <div className="avatar-title-row">
          <strong>{info.name}</strong>
          <span className="state-badge" id={`badge-${id}`}>Standby</span>
        </div>
        <span style={{ color: '#9ca7c7', fontSize: '0.8rem' }}>{info.subtitle}</span>
        <div className="eq-bars" aria-hidden="true">
          <span /><span /><span /><span /><span />
        </div>
      </div>
    </div>
  )
}

const AvatarPlayer = forwardRef(function AvatarPlayer({ interviewId, onReady, onError }, ref) {
  const engineRef = useRef(null)
  const timerRef = useRef(null)
  const interviewer = pickInterviewer(localStorage.getItem('plt_job_title'))
  const callbacksRef = useRef({ onReady, onError })
  callbacksRef.current = { onReady, onError }

  // Start the avatar only once the interview session exists. The page waits for
  // onReady before it speaks the welcome message, so firing it on mount would lose it.
  useEffect(() => {
    if (!interviewId || engineRef.current) return
    try {
      if (typeof window.AvatarEngine !== 'function') {
        throw new Error('Avatar engine did not load')
      }
      engineRef.current = new window.AvatarEngine({ assetBasePath: ASSET_BASE })
      callbacksRef.current.onReady?.()
    } catch (err) {
      callbacksRef.current.onError?.(err)
    }
  }, [interviewId])

  useEffect(() => () => {
    clearInterval(timerRef.current)
    window.speechSynthesis?.cancel()
    engineRef.current = null
  }, [])

  // The engine does not report when speech ends, so watch the card's `speaking` class.
  const speak = (text) => new Promise((resolve) => {
    const engine = engineRef.current
    const card = document.getElementById(`avatar-card-${interviewer}`)
    if (!engine || !card || !text) {
      resolve(false)
      return
    }

    clearInterval(timerRef.current)
    const startedAt = Date.now()
    let started = false
    engine.speak(interviewer, text)

    timerRef.current = setInterval(() => {
      const speaking = card.classList.contains('speaking')
      if (speaking) started = true
      const elapsed = Date.now() - startedAt
      const finished = started && !speaking
      const neverStarted = !started && elapsed > SPEECH_START_TIMEOUT_MS
      if (finished || neverStarted || elapsed > SPEECH_MAX_MS) {
        clearInterval(timerRef.current)
        timerRef.current = null
        engine.setListening(interviewer, true) // waiting for the candidate's answer
        resolve(finished)
      }
    }, POLL_MS)
  })

  useImperativeHandle(ref, () => ({
    speak,
    setListening: (on) => engineRef.current?.setListening(interviewer, on),
  }), [interviewer]) // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <div className="avatar-player" style={{ display: 'flex', justifyContent: 'center' }}>
      <AvatarCard id="ananya" active={interviewer === 'ananya'} />
      <AvatarCard id="kavya" active={interviewer === 'kavya'} />
    </div>
  )
})

export default AvatarPlayer
