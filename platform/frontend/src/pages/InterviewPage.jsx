import { useState, useEffect, useRef } from 'react'
import { useNavigate } from 'react-router-dom'
import PipelineBar from '../components/PipelineBar'
import BehaviorCamera from '../components/BehaviorCamera'
import TalkingHeadCanvas from '../components/TalkingHeadCanvas'
import useNaturalPresenter from '../components/useNaturalPresenter'
import Timer from '../components/Timer'
import { startInterview, submitInterviewAnswer, finishInterviewEarly, synthesiseSpeechWithCues } from '../api'
import {
  Bot, User, ChevronRight, Loader2, CheckCircle2, AlertCircle, Send, Brain,
} from 'lucide-react'
// Three.js is loaded lazily inside the useEffect to keep it out of the initial bundle

const INTERVIEW_DURATION = 30 * 60

function getInterviewTimeRemaining(candidateId) {
  const key = `plt_interview_start_${candidateId}`
  const stored = localStorage.getItem(key)
  if (stored) return Math.max(0, INTERVIEW_DURATION - Math.floor((Date.now() - parseInt(stored)) / 1000))
  localStorage.setItem(key, String(Date.now()))
  return INTERVIEW_DURATION
}

const CATEGORY_COLORS = {
  technical: 'text-indigo-600 dark:text-indigo-400 bg-indigo-50 dark:bg-indigo-500/10 border-indigo-200 dark:border-indigo-500/20',
  behavioral: 'text-emerald-600 dark:text-emerald-400 bg-emerald-50 dark:bg-emerald-500/10 border-emerald-200 dark:border-emerald-500/20',
}

// speak is defined inside the component so it can close over the avatar/audio refs

export default function InterviewPage() {
  const navigate = useNavigate()
  const cameraRef = useRef(null)
  const interviewStartedRef = useRef(false)
  const candidateId   = localStorage.getItem('plt_candidate_id') || ''
  const candidateName = localStorage.getItem('plt_candidate_name') || 'Candidate'
  const jobTitle      = localStorage.getItem('plt_job_title') || ''
  const skills        = JSON.parse(localStorage.getItem('plt_skills') || '[]')

  const [sessionId, setSessionId] = useState(null)
  const [currentQ, setCurrentQ] = useState(null)
  const [history, setHistory] = useState([])
  const [answer, setAnswer] = useState('')
  const [loading, setLoading] = useState(true)
  const [submitting, setSubmitting] = useState(false)
  const [completed, setCompleted] = useState(false)
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [timeRemaining] = useState(() => getInterviewTimeRemaining(candidateId))

  const bottomRef   = useRef(null)
  const textareaRef = useRef(null)

  // Three.js avatar refs
  const canvasRef    = useRef(null)
  const rendererRef  = useRef(null)
  const morphMeshRef = useRef(null)
  const mouthIndexRef = useRef(-1)
  const mouthMeshRef = useRef(null)   // procedural avatar mouth
  const analyserRef  = useRef(null)
  const audioSourceRef = useRef(null)
  const audioCtxRef  = useRef(null)
  const rafAvatarRef = useRef(null)

  const [avatarLoaded, setAvatarLoaded] = useState(false)
  const [ttsPending, setTtsPending] = useState(false)
  const [interviewReady, setInterviewReady] = useState(false)
  const naturalPresenter = useNaturalPresenter()
  const speechRef = useRef(null)
  const stoppedRef = useRef(false)

  useEffect(() => {
    stoppedRef.current = false
    return () => {
      stoppedRef.current = true
      speechRef.current?.abort()
    }
  }, [])

  // Shared mouth-open value (0–1) written by animateMouth, read by TalkingHeadCanvas (amplitude path)
  const mouthOpenRef = useRef(0)
  // Rhubarb cue timeline — set before playback, cleared on ended; null → amplitude path
  const cuesRef = useRef(null)
  // Wall-clock time (seconds) when current audio source started playing
  const audioStartRef = useRef(0)

  // Guard so initThree only runs once even though the effect deps include loading/interviewReady
  const threeInitializedRef = useRef(false)
  // Pre-fetched GLB buffer — started in handleStart so download overlaps the API call
  const glbFetchRef = useRef(null)

  // Deps include loading+interviewReady so this effect re-fires when the canvas enters the DOM.
  // On the splash/loading screens canvasRef.current is null; the guard prevents double-init.
  useEffect(() => {
    if (threeInitializedRef.current) return
    const canvas = canvasRef.current
    if (!canvas) return
    threeInitializedRef.current = true

    let animFrameId = null
    let renderer = null
    let destroyed = false

    const initThree = async () => {
      // Consume the pre-fetched GLB buffer (started in handleStart) or fetch now as fallback
      const glbPromise = glbFetchRef.current ?? fetch('/models/avatar.glb').then(r => r.arrayBuffer())

      // Load Three.js and GLTFLoader in parallel (not sequentially)
      const [THREE, { GLTFLoader }] = await Promise.all([
        import('three'),
        import('three/examples/jsm/loaders/GLTFLoader'),
      ])

      // Guard: component may have unmounted while awaiting imports
      if (destroyed) return

      renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true })
      renderer.setPixelRatio(window.devicePixelRatio)
      renderer.setSize(canvas.clientWidth, canvas.clientHeight)
      rendererRef.current = renderer

      const scene = new THREE.Scene()
      const camera = new THREE.PerspectiveCamera(28, canvas.clientWidth / canvas.clientHeight, 0.1, 10)
      // RPM full-body avatar: head is at ~Y=1.65; frame a portrait close-up
      camera.position.set(0, 1.65, 0.65)
      camera.lookAt(0, 1.62, 0)

      scene.add(new THREE.AmbientLight(0xffffff, 0.9))
      const dirLight = new THREE.DirectionalLight(0xffffff, 1.4)
      dirLight.position.set(0.5, 2, 1.5)
      scene.add(dirLight)
      const fillLight = new THREE.DirectionalLight(0xffffff, 0.4)
      fillLight.position.set(-1, 1, 0)
      scene.add(fillLight)

      const renderLoop = () => {
        animFrameId = requestAnimationFrame(renderLoop)
        renderer.render(scene, camera)
      }

      const loader = new GLTFLoader()
      try {
        const buffer = await glbPromise
        // Guard: component may have unmounted while awaiting the GLB fetch
        if (destroyed) { renderer.dispose(); return }
        const gltf = await loader.parseAsync(buffer, '')
        if (destroyed) { renderer.dispose(); return }
        scene.add(gltf.scene)
        gltf.scene.traverse((node) => {
          if (node.isSkinnedMesh && node.morphTargetDictionary?.viseme_O !== undefined) {
            morphMeshRef.current = node
            mouthIndexRef.current = node.morphTargetDictionary.viseme_O ?? -1
          }
        })
        setAvatarLoaded(true)
        renderLoop()
      } catch {
        // GLB fetch/parse failed — build a procedural face so the avatar slot is live
        if (destroyed) { renderer.dispose(); return }
        const skinMat  = new THREE.MeshStandardMaterial({ color: 0xf0c090 })
        const darkMat  = new THREE.MeshStandardMaterial({ color: 0x222222 })
        const mouthMat = new THREE.MeshStandardMaterial({ color: 0xdd4455 })

        const head = new THREE.Mesh(new THREE.SphereGeometry(0.14, 32, 24), skinMat)
        head.position.set(0, 0.05, 0)
        scene.add(head)

        const eyeGeo = new THREE.SphereGeometry(0.018, 16, 16)
        const lEye = new THREE.Mesh(eyeGeo, darkMat)
        lEye.position.set(-0.05, 0.065, 0.122)
        const rEye = new THREE.Mesh(eyeGeo, darkMat)
        rEye.position.set(0.05, 0.065, 0.122)
        scene.add(lEye, rEye)

        const mouthMesh = new THREE.Mesh(new THREE.SphereGeometry(0.022, 16, 8), mouthMat)
        mouthMesh.scale.set(2.8, 0.4, 1)
        mouthMesh.position.set(0, 0.01, 0.128)
        scene.add(mouthMesh)
        mouthMeshRef.current = mouthMesh

        setAvatarLoaded(true)
        renderLoop()
      }
    }

    initThree()

    return () => {
      destroyed = true
      cancelAnimationFrame(animFrameId)
      cancelAnimationFrame(rafAvatarRef.current)
      try { audioSourceRef.current?.stop() } catch { /* already ended */ }
      audioCtxRef.current?.close()
      renderer?.dispose()
    }
  }, [loading, interviewReady])

  const speak = async (text, { video = true, q_index = null } = {}) => {
    if (stoppedRef.current) return false
    speechRef.current?.abort()
    try { audioSourceRef.current?.stop() } catch { /* already ended */ }
    naturalPresenter.cancel()
    const controller = new AbortController()
    speechRef.current = controller
    try {
      const played = video && await naturalPresenter.play(text, controller.signal)
      if (!played && !controller.signal.aborted) await speakAudio(text, controller.signal, q_index)
      return !controller.signal.aborted
    } catch (err) {
      if (!controller.signal.aborted) console.error('Presenter playback failed:', err)
      return false
    } finally {
      if (speechRef.current === controller) setTtsPending(false)
    }
  }

  const speakAudio = async (text, signal, q_index = null) => {
    setTtsPending(true)
    let audioBlob
    let cues = null
    try {
      ;({ audioBlob, cues } = await synthesiseSpeechWithCues(text, 'am_michael', signal, sessionId, q_index))
    } catch (err) {
      console.error('TTS failed:', err)
      if (!signal.aborted) setTtsPending(false)
      return
    }
    if (signal.aborted) return
    setTtsPending(false)

    // AudioContext was created synchronously in handleStart (KTD4 / F4)
    const ctx = audioCtxRef.current
    if (!ctx) return
    if (ctx.state === 'suspended') await ctx.resume()

    const arrayBuffer = await audioBlob.arrayBuffer()
    const decoded = await ctx.decodeAudioData(arrayBuffer)
    if (signal.aborted) return

    try { audioSourceRef.current?.stop() } catch { /* already ended */ }

    const source = ctx.createBufferSource()
    source.buffer = decoded
    audioSourceRef.current = source

    const analyser = ctx.createAnalyser()
    // fftSize 256 gives 256 time-domain samples — enough resolution for speech
    analyser.fftSize = 256
    // Disable the analyser's built-in smoothing: we apply our own fast-attack/slow-decay
    // in animateMouth, so the extra 0.8 lag here just delays visual response to audio.
    analyser.smoothingTimeConstant = 0
    analyserRef.current = analyser

    source.connect(analyser)
    analyser.connect(ctx.destination)

    // Time-domain buffer: 256 samples, each 0-255 (128 = silence)
    const dataArray = new Uint8Array(analyser.fftSize)

    // Use a closure-local id so a later speak() call doesn't cancel this loop (F1)
    let mouthRafId = null
    let smoothedInfluence = 0

    const animateMouth = () => {
      // RMS amplitude from time-domain data: direct measure of speech loudness.
      // Much better for lip-sync than frequency-bin mean (which stays near zero).
      analyser.getByteTimeDomainData(dataArray)
      let sum = 0
      for (let i = 0; i < dataArray.length; i++) {
        const s = (dataArray[i] - 128) / 128  // normalize to -1..1
        sum += s * s
      }
      const rms = Math.sqrt(sum / dataArray.length)
      // Typical speech RMS ≈ 0.05–0.3; multiply by 5 to fill the 0–1 range
      const target = Math.min(1, rms * 5)
      // Fast attack (0.5), slow decay (0.08) → natural open/close feel
      smoothedInfluence += target > smoothedInfluence
        ? (target - smoothedInfluence) * 0.5
        : (target - smoothedInfluence) * 0.08

      // Share the value with the photo-based TalkingHeadCanvas
      mouthOpenRef.current = smoothedInfluence

      const mesh = morphMeshRef.current
      const idx = mouthIndexRef.current
      const procMouth = mouthMeshRef.current
      if (mesh && idx >= 0) {
        mesh.morphTargetInfluences[idx] = smoothedInfluence
      } else if (procMouth) {
        // scale.y: 0.4 (closed) → 2.0 (fully open)
        procMouth.scale.y = 0.4 + smoothedInfluence * 1.6
      }
      mouthRafId = requestAnimationFrame(animateMouth)
      rafAvatarRef.current = mouthRafId
    }

    let finishPlayback
    const playbackEnded = new Promise(resolve => { finishPlayback = resolve })
    const stop = () => { try { source.stop() } catch { /* already ended */ } }
    signal.addEventListener('abort', stop, { once: true })
    source.onended = () => {
      signal.removeEventListener('abort', stop)
      cancelAnimationFrame(mouthRafId)
      smoothedInfluence = 0
      // Only reset shared state when this speech played to completion.
      // If aborted, a newer speakAudio call already owns cuesRef / morph state.
      if (!signal.aborted) {
        mouthOpenRef.current = 0
        cuesRef.current = null
        const mesh = morphMeshRef.current
        const idx = mouthIndexRef.current
        const procMouth = mouthMeshRef.current
        if (mesh && idx >= 0) mesh.morphTargetInfluences[idx] = 0
        if (procMouth) procMouth.scale.y = 0.4
      }
      finishPlayback()
    }

    // Set cue timeline before playback so TalkingHeadCanvas picks it up on the first rAF
    cuesRef.current = cues
    audioStartRef.current = performance.now() / 1000
    source.start()
    animateMouth()
    await playbackEnded
  }

  useEffect(() => {
    if (!interviewReady) return
    if (interviewStartedRef.current) return
    interviewStartedRef.current = true

    const init = async () => {
      try {
        const data = await startInterview({ candidate_id: candidateId, name: candidateName, job_title: jobTitle, skills })
        setSessionId(data.session_id)
        setCurrentQ(data.question)
        setHistory([{ role: 'ai', text: data.question.text, skill: data.question.skill, category: data.question.category, qNum: data.question.number, total: data.question.total, sourceTitle: data.question.source_title, sourceUrl: data.question.source_url, sourceAuthor: data.question.source_author, sourceLicense: data.question.source_license }])
        // Show the interview view NOW so the canvas enters the DOM and initThree() starts
        // loading the avatar while TTS is still being fetched — maximises overlap.
        setLoading(false)
        const name = candidateName !== 'Candidate' ? `, ${candidateName}` : ''
        const welcome = `Welcome${name} to your AI technical interview. I'll ask you ${data.question.total} questions. Type your answers and press send. Let's begin.`
        if (!await speak(welcome, { video: false })) return
        await speak(data.question.text, { q_index: 0 })
      } catch {
        setError('Could not connect to interview service. You can skip to the coding test.')
        setLoading(false)
      }
    }
    init()
  }, [interviewReady])

  useEffect(() => { bottomRef.current?.scrollIntoView({ behavior: 'smooth' }) }, [history])

  const handleFinishEarly = async () => {
    stoppedRef.current = true
    speechRef.current?.abort()
    naturalPresenter.cancel()
    try { audioSourceRef.current?.stop() } catch { /* already ended */ }
    const behaviorScore = cameraRef.current?.getScore() ?? null
    if (behaviorScore !== null) localStorage.setItem('plt_behavior_interview', String(behaviorScore))
    if (sessionId) {
      try {
        const data = await finishInterviewEarly(sessionId)
        setResult(data)
        localStorage.setItem(`plt_m3_session_${candidateId}`, sessionId)
      } catch {
        // still mark done locally even if backend call fails
        localStorage.setItem(`plt_m3_session_${candidateId}`, sessionId)
      }
    }
    setCompleted(true)
  }

  const handleSubmit = async () => {
    if (!answer.trim() || submitting) return
    speechRef.current?.abort()
    naturalPresenter.cancel()
    try { audioSourceRef.current?.stop() } catch { /* already ended */ }
    const trimmed = answer.trim()
    setAnswer('')
    setSubmitting(true)
    setError('')
    setHistory((h) => [...h, { role: 'user', text: trimmed }])
    try {
      const data = await submitInterviewAnswer(sessionId, { answer: trimmed })
      if (data.completed) {
        setCompleted(true)
        setResult(data.result)
        localStorage.setItem(`plt_m3_session_${candidateId}`, sessionId)
        const closing = "Great work! You've completed all the interview questions. Your responses have been recorded. Please continue to the coding test."
        setHistory((h) => [...h, { role: 'ai', text: closing, skill: '', category: 'system' }])
        speak(closing, { video: false })
        const behaviorScore = cameraRef.current?.getScore() ?? null
        if (behaviorScore !== null) localStorage.setItem('plt_behavior_interview', String(behaviorScore))
      } else {
        setCurrentQ(data.question)
        setHistory((h) => [...h, { role: 'ai', text: data.question.text, skill: data.question.skill, category: data.question.category, qNum: data.question.number, total: data.question.total, sourceTitle: data.question.source_title, sourceUrl: data.question.source_url, sourceAuthor: data.question.source_author, sourceLicense: data.question.source_license }])
        speak(data.question.text, { q_index: data.question.number - 1 })
      }
    } catch {
      setError('Failed to submit. Try again.')
      setHistory((h) => h.slice(0, -1))
      setAnswer(trimmed)
    } finally {
      setSubmitting(false)
      setTimeout(() => textareaRef.current?.focus(), 100)
    }
  }

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && (e.metaKey || e.ctrlKey)) { e.preventDefault(); handleSubmit() }
  }

  // F4: create AudioContext synchronously inside this click handler so the browser
  // treats subsequent resume() calls as being inside a user-gesture chain.
  const handleStart = () => {
    // Kick off the 4.5 MB GLB fetch immediately so it downloads while the API call runs
    glbFetchRef.current = fetch('/models/avatar.glb').then(r => r.arrayBuffer())
    // Pre-load Three.js modules so they're in the browser module cache when
    // the canvas enters the DOM — overlaps download with the API round-trip.
    import('three').catch(() => {})
    import('three/examples/jsm/loaders/GLTFLoader').catch(() => {})
    if (!audioCtxRef.current || audioCtxRef.current.state === 'closed') {
      audioCtxRef.current = new AudioContext()
    }
    setInterviewReady(true)
  }

  if (!interviewReady) return (
    <div className="min-h-screen flex flex-col">
      <PipelineBar currentStep={3} />
      <div className="flex-1 flex flex-col items-center justify-center gap-6">
        <div className="w-16 h-16 rounded-2xl bg-indigo-100 dark:bg-indigo-500/20 border border-indigo-200 dark:border-indigo-500/30 flex items-center justify-center">
          <Brain className="w-8 h-8 text-indigo-600 dark:text-indigo-400" />
        </div>
        <div className="text-center space-y-1">
          <p className="text-slate-800 dark:text-slate-200 font-semibold">Ready to begin?</p>
          <p className="text-slate-500 dark:text-slate-400 text-sm">Your AI interviewer will ask you questions and read them aloud.</p>
        </div>
        <button onClick={handleStart} className="flex items-center gap-2 bg-indigo-500 hover:bg-indigo-400 text-white font-semibold px-8 py-3 rounded-xl transition shadow-lg shadow-indigo-500/20 cursor-pointer">
          Start Interview <ChevronRight className="w-4 h-4" />
        </button>
      </div>
    </div>
  )

  if (loading) return (
    <div className="min-h-screen flex flex-col">
      <PipelineBar currentStep={3} />
      <div className="flex-1 flex flex-col items-center justify-center gap-4">
        <div className="w-16 h-16 rounded-2xl bg-indigo-100 dark:bg-indigo-500/20 border border-indigo-200 dark:border-indigo-500/30 flex items-center justify-center">
          <Brain className="w-8 h-8 text-indigo-600 dark:text-indigo-400 animate-pulse" />
        </div>
        <p className="text-slate-700 dark:text-slate-300 font-medium">Preparing your interview…</p>
        <Loader2 className="w-5 h-5 text-slate-400 animate-spin" />
      </div>
    </div>
  )

  if (error && !sessionId) return (
    <div className="min-h-screen flex flex-col">
      <PipelineBar currentStep={3} />
      <div className="flex-1 flex flex-col items-center justify-center gap-4 px-6">
        <AlertCircle className="w-10 h-10 text-red-400" />
        <p className="text-red-500 dark:text-red-400 text-center max-w-sm">{error}</p>
        <button onClick={() => navigate('/instructions', { state: { testType: 'coding', nextPath: '/coding', nextState: null, meta: {} } })} className="flex items-center gap-2 bg-indigo-500 hover:bg-indigo-400 text-white font-semibold px-6 py-3 rounded-xl transition cursor-pointer">
          Skip to Coding Test <ChevronRight className="w-4 h-4" />
        </button>
      </div>
    </div>
  )

  const progress = currentQ ? ((currentQ.number - 1) / currentQ.total) * 100 : 100

  return (
    <div className="min-h-screen flex flex-col">
      <PipelineBar currentStep={3} />

      {/* Header */}
      <div className="border-b border-slate-200 dark:border-white/10 bg-white/80 dark:bg-black/20 backdrop-blur px-6 py-3 flex-shrink-0">
        <div className="max-w-3xl mx-auto flex flex-wrap gap-3 items-center justify-between">
          <div className="flex items-center gap-3">
            <div className="w-8 h-8 rounded-xl bg-indigo-100 dark:bg-indigo-500/20 border border-indigo-200 dark:border-indigo-500/30 flex items-center justify-center">
              <Bot className="w-4 h-4 text-indigo-600 dark:text-indigo-400" />
            </div>
            <div>
              <p className="text-slate-800 dark:text-slate-200 font-semibold text-sm">AI Interviewer</p>
              <p className="text-slate-500 text-xs">{jobTitle || 'Technical Interview'}</p>
            </div>
          </div>
          {!completed && currentQ ? (
            <div className="flex items-center gap-4">
              {!completed && <Timer totalSeconds={timeRemaining} onExpire={handleFinishEarly} />}
              <div className="text-right">
                <p className="text-slate-500 text-xs">Question {currentQ.number} of {currentQ.total}</p>
                <div className="w-32 h-1.5 bg-slate-100 dark:bg-white/10 rounded-full mt-1 overflow-hidden">
                  <div className="h-full bg-indigo-500 rounded-full transition-all duration-500" style={{ width: `${progress}%` }} />
                </div>
              </div>
            </div>
          ) : completed ? (
            <div className="flex items-center gap-2 text-emerald-600 dark:text-emerald-400 text-sm font-medium">
              <CheckCircle2 className="w-4 h-4" /> Complete
            </div>
          ) : null}
        </div>
      </div>

      {/* Body: chat + camera side by side */}
      <div className="flex-1 flex overflow-hidden min-h-0">
        {/* Chat */}
        <div className="flex-1 min-w-0 overflow-y-auto px-3 sm:px-6 py-6">
          <div className="max-w-2xl mx-auto space-y-4">
            {history.map((msg, i) => (
              <div key={i} className={`flex gap-3 ${msg.role === 'user' ? 'flex-row-reverse' : ''}`}>
                <div className={`w-8 h-8 rounded-xl flex items-center justify-center flex-shrink-0 mt-0.5 ${msg.role === 'ai' ? 'bg-indigo-100 dark:bg-indigo-500/20 border border-indigo-200 dark:border-indigo-500/30' : 'bg-slate-200 dark:bg-slate-700/50 border border-slate-300 dark:border-white/10'}`}>
                  {msg.role === 'ai' ? <Bot className="w-4 h-4 text-indigo-600 dark:text-indigo-400" /> : <User className="w-4 h-4 text-slate-500 dark:text-slate-400" />}
                </div>
                <div className={`max-w-[80%] space-y-1.5 flex flex-col ${msg.role === 'user' ? 'items-end' : 'items-start'}`}>
                  {msg.role === 'ai' && msg.qNum && (
                    <div className="flex items-center gap-2">
                      <span className="text-slate-500 text-xs">Q{msg.qNum}/{msg.total}</span>
                      {msg.skill && (
                        <span className={`px-2 py-0.5 rounded-md border text-[10px] font-medium ${CATEGORY_COLORS[msg.category] || 'text-slate-500 bg-slate-100 dark:bg-white/5 border-slate-200 dark:border-white/10'}`}>{msg.skill}</span>
                      )}
                    </div>
                  )}
                  <div className={`rounded-2xl px-4 py-3 text-sm leading-relaxed ${msg.role === 'ai' ? 'bg-white dark:bg-white/5 border border-slate-200 dark:border-white/10 text-slate-800 dark:text-slate-200 shadow-sm dark:shadow-none rounded-tl-sm' : 'bg-indigo-100 dark:bg-indigo-500/20 border border-indigo-200 dark:border-indigo-500/30 text-indigo-900 dark:text-slate-100 rounded-tr-sm'}`}>
                    {msg.text}
                  </div>
                  {msg.role === 'ai' && msg.sourceUrl && (
                    <a href={msg.sourceUrl} target="_blank" rel="noreferrer" className="text-[10px] text-slate-500 hover:text-indigo-600 underline">
                      Source: {msg.sourceTitle} by {msg.sourceAuthor} · {msg.sourceLicense}
                    </a>
                  )}
                </div>
              </div>
            ))}
            {submitting && (
              <div className="flex gap-3">
                <div className="w-8 h-8 rounded-xl bg-indigo-100 dark:bg-indigo-500/20 border border-indigo-200 dark:border-indigo-500/30 flex items-center justify-center flex-shrink-0">
                  <Bot className="w-4 h-4 text-indigo-600 dark:text-indigo-400" />
                </div>
                <div className="bg-white dark:bg-white/5 border border-slate-200 dark:border-white/10 shadow-sm dark:shadow-none rounded-2xl rounded-tl-sm px-4 py-3 flex items-center gap-2">
                  <Loader2 className="w-4 h-4 text-slate-400 animate-spin" />
                  <span className="text-slate-500 text-sm">Thinking…</span>
                </div>
              </div>
            )}
            <div ref={bottomRef} />
          </div>
        </div>

        {/* Camera panel */}
        <div className="w-40 sm:w-52 border-l border-slate-200 dark:border-white/10 bg-slate-50 dark:bg-black/20 flex-shrink-0 flex flex-col items-center pt-4 px-2 sm:px-3 gap-3">
          {/* Avatar slot */}
          <div className="relative w-full aspect-square rounded-xl overflow-hidden bg-slate-100 dark:bg-slate-800/50 border border-slate-200 dark:border-white/10">
            {/* Three.js GLB avatar — always present, used as fallback */}
            <canvas ref={canvasRef} className="w-full h-full" />
            {/* Photo-based talking head overlays Three.js when presenter.jpg is configured.
                When no photo is configured it renders nothing (transparent). */}
            <TalkingHeadCanvas
              mouthOpenRef={mouthOpenRef}
              cuesRef={cuesRef}
              audioStartRef={audioStartRef}
              onReady={() => setAvatarLoaded(true)}
              onUnavailable={() => { /* Three.js handles avatarLoaded via setAvatarLoaded */ }}
            />
            <video ref={naturalPresenter.videoRef} playsInline preload="auto"
              aria-label="AI interviewer video"
              className={`absolute inset-0 w-full h-full object-cover bg-white ${naturalPresenter.status === 'playing' ? '' : 'hidden'}`} />
            {!avatarLoaded && (
              <div className="absolute inset-0 flex items-center justify-center">
                <Loader2 className="w-6 h-6 text-indigo-400 animate-spin" />
              </div>
            )}
            {avatarLoaded && ttsPending && (
              <div className="absolute bottom-2 right-2 w-3 h-3 rounded-full bg-indigo-400 animate-pulse" />
            )}
          </div>
          <p className="text-slate-500 dark:text-slate-400 text-[10px] text-center">AI presenter · Synthetic voice</p>
          {naturalPresenter.status === 'preparing' && (
            <div role="status" className="text-xs text-center space-y-2 text-slate-600 dark:text-slate-300">
              <p>Preparing the presenter… New videos can take several minutes.</p>
              <button onClick={naturalPresenter.hearNow} className="text-indigo-600 dark:text-indigo-300 underline cursor-pointer">Hear question now</button>
            </div>
          )}
          {naturalPresenter.notice && <p role="status" className="text-[10px] text-slate-500 text-center">{naturalPresenter.notice}</p>}
          <BehaviorCamera ref={cameraRef} compact />
          <p className="text-slate-400 dark:text-slate-600 text-[10px] text-center px-2 leading-relaxed">Your camera feed is analyzed locally for behavioral patterns</p>
        </div>
      </div>

      {/* Input / completion footer */}
      <div className="border-t border-slate-200 dark:border-white/10 bg-white/80 dark:bg-black/20 backdrop-blur px-6 py-4 flex-shrink-0">
        <div className="max-w-2xl mx-auto">
          {!completed ? (
            <div className="space-y-2">
              {error && <p className="text-red-500 dark:text-red-400 text-xs flex items-center gap-1.5"><AlertCircle className="w-3.5 h-3.5" /> {error}</p>}
              <div className="flex gap-2 items-end">
                <textarea
                  ref={textareaRef}
                  value={answer}
                  onChange={(e) => setAnswer(e.target.value)}
                  onKeyDown={handleKeyDown}
                  placeholder="Type your answer… (Ctrl+Enter to submit)"
                  rows={3}
                  disabled={submitting}
                  className="flex-1 bg-white dark:bg-white/5 border border-slate-200 dark:border-white/10 rounded-xl px-4 py-3 text-slate-900 dark:text-slate-200 placeholder-slate-400 dark:placeholder-slate-600 focus:outline-none focus:ring-2 focus:border-indigo-500 dark:focus:border-indigo-500/50 focus:ring-indigo-500/20 transition resize-none text-sm disabled:opacity-50"
                />
                <button onClick={handleSubmit} disabled={!answer.trim() || submitting}
                  className="w-11 h-11 flex items-center justify-center bg-indigo-500 hover:bg-indigo-400 disabled:opacity-40 disabled:cursor-not-allowed text-white rounded-xl transition shadow-lg shadow-indigo-500/20 cursor-pointer">
                  <Send className="w-4 h-4" />
                </button>
              </div>
              <div className="flex flex-wrap gap-2 items-center justify-between">
                <button onClick={handleFinishEarly} disabled={submitting}
                  className="text-xs text-slate-400 hover:text-slate-600 dark:hover:text-slate-300 transition cursor-pointer underline underline-offset-2">
                  Skip / finish interview early
                </button>
                <p className="text-slate-400 dark:text-slate-600 text-xs">Ctrl+Enter to submit</p>
              </div>
            </div>
          ) : (
            <div className="space-y-3">
              {result && (
                <div className="bg-white dark:bg-white/5 border border-slate-200 dark:border-white/10 shadow-sm dark:shadow-none rounded-xl px-5 py-3 flex items-center justify-between">
                  <p className="text-slate-700 dark:text-slate-300 text-sm font-medium">Interview Score</p>
                  <p className={`text-2xl font-bold ${result.percentage >= 70 ? 'text-emerald-600 dark:text-emerald-400' : result.percentage >= 45 ? 'text-amber-600 dark:text-amber-400' : 'text-red-600 dark:text-red-400'}`}>{result.percentage}%</p>
                </div>
              )}
              <button onClick={() => {
                  const codingDone = localStorage.getItem(`plt_submitted_${candidateId}`) === 'true'
                  navigate(codingDone ? '/report' : '/coding')
                }}
                className="w-full flex items-center justify-center gap-2 bg-indigo-500 hover:bg-indigo-400 text-white font-semibold py-3.5 rounded-xl transition-all shadow-lg shadow-indigo-500/25 cursor-pointer">
                {localStorage.getItem(`plt_submitted_${candidateId}`) === 'true' ? 'View Final Report' : 'Continue to Coding Test'} <ChevronRight className="w-5 h-5" />
              </button>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
