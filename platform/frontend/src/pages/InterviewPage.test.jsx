import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { render, screen, fireEvent, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'

// ── Heavy deps mocked before the component is imported ────────────────────────

vi.mock('../api', () => ({
  startInterview: vi.fn().mockResolvedValue({
    session_id: 'sess-1',
    question: {
      text: 'What is a closure?',
      skill: 'JavaScript',
      category: 'technical',
      number: 1,
      total: 3,
      source_title: null,
      source_url: null,
      source_author: null,
      source_license: null,
    },
  }),
  submitInterviewAnswer: vi.fn(),
  finishInterviewEarly: vi.fn().mockResolvedValue({ percentage: 80 }),
  // jsdom@16 Blob lacks arrayBuffer(); return a plain object with the method
  synthesiseSpeechWithCues: vi.fn().mockResolvedValue({
    audioBlob: { arrayBuffer: () => Promise.resolve(new ArrayBuffer(0)) },
    cues: [],
  }),
}))

vi.mock('../components/BehaviorCamera', async () => {
  const { forwardRef } = await import('react')
  return { default: forwardRef(() => null) }
})

vi.mock('../components/TalkingHeadCanvas', () => ({
  default: ({ onUnavailable }) => { onUnavailable?.(); return null },
}))

vi.mock('../components/useNaturalPresenter', () => ({
  default: () => ({
    videoRef: { current: null },
    status: 'idle',
    notice: '',
    play: vi.fn().mockResolvedValue(false),
    cancel: vi.fn(),
    hearNow: vi.fn(),
  }),
}))

vi.mock('three', () => ({
  WebGLRenderer: vi.fn().mockImplementation(() => ({
    setPixelRatio: vi.fn(),
    setSize: vi.fn(),
    render: vi.fn(),
    dispose: vi.fn(),
  })),
  PerspectiveCamera: vi.fn().mockImplementation(() => ({
    position: { set: vi.fn() },
    lookAt: vi.fn(),
  })),
  Scene: vi.fn().mockImplementation(() => ({ add: vi.fn() })),
  AmbientLight: vi.fn(),
  DirectionalLight: vi.fn().mockImplementation(() => ({ position: { set: vi.fn() } })),
  MeshStandardMaterial: vi.fn(),
  Mesh: vi.fn(),
  SphereGeometry: vi.fn(),
}))

vi.mock('three/examples/jsm/loaders/GLTFLoader', () => ({
  GLTFLoader: vi.fn().mockImplementation(() => ({
    parseAsync: vi.fn().mockResolvedValue({
      scene: { traverse: vi.fn(), add: vi.fn() },
    }),
  })),
}))

// ── Shared browser-API mocks ──────────────────────────────────────────────────

const mockArrayBuffer = new ArrayBuffer(8)

function makeFetchMock() {
  return vi.fn().mockImplementation((url) => {
    if (typeof url === 'string' && url.includes('avatar.glb')) {
      return Promise.resolve({
        ok: true,
        arrayBuffer: () => Promise.resolve(mockArrayBuffer),
      })
    }
    return Promise.resolve({ ok: true, json: () => Promise.resolve({}) })
  })
}

function makeAudioContextMock() {
  const source = {
    buffer: null,
    connect: vi.fn(),
    start: vi.fn(),
    stop: vi.fn(),
    onended: null,
    addEventListener: vi.fn((event, cb, opts) => {
      if (event === 'abort') {/* signal listener */}
    }),
    removeEventListener: vi.fn(),
  }
  const analyser = {
    fftSize: 256,
    smoothingTimeConstant: 0,
    connect: vi.fn(),
    getByteTimeDomainData: vi.fn(),
  }
  return vi.fn().mockImplementation(() => ({
    state: 'running',
    resume: vi.fn().mockResolvedValue(undefined),
    close: vi.fn().mockResolvedValue(undefined),
    decodeAudioData: vi.fn().mockResolvedValue({ duration: 1 }),
    createAnalyser: vi.fn().mockReturnValue(analyser),
    createBufferSource: vi.fn().mockReturnValue(source),
    destination: {},
  }))
}

// ── Test suite ────────────────────────────────────────────────────────────────

function renderPage() {
  return render(
    <MemoryRouter>
      <InterviewPage />
    </MemoryRouter>,
  )
}

// Import the component after all vi.mock calls so hoisting takes effect
const { default: InterviewPage } = await import('./InterviewPage')

describe('InterviewPage – avatar GLB load time', () => {
  let fetchMock

  beforeEach(() => {
    fetchMock = makeFetchMock()
    vi.stubGlobal('fetch', fetchMock)
    vi.stubGlobal('AudioContext', makeAudioContextMock())
    vi.stubGlobal('requestAnimationFrame', vi.fn())
    vi.stubGlobal('cancelAnimationFrame', vi.fn())
    vi.stubGlobal('performance', { now: vi.fn().mockReturnValue(0) })

    // jsdom@16 + Node 22 experimental localStorage conflict — stub explicitly
    const store = {}
    vi.stubGlobal('localStorage', {
      setItem:    (k, v) => { store[k] = String(v) },
      getItem:    (k) => Object.prototype.hasOwnProperty.call(store, k) ? store[k] : null,
      removeItem: (k) => { delete store[k] },
      clear:      () => { Object.keys(store).forEach(k => delete store[k]) },
    })

    globalThis.localStorage.setItem('plt_candidate_id', 'cand-1')
    globalThis.localStorage.setItem('plt_candidate_name', 'Alice')
    globalThis.localStorage.setItem('plt_job_title', 'Engineer')
    globalThis.localStorage.setItem('plt_skills', '["JavaScript"]')
  })

  afterEach(() => {
    vi.clearAllMocks()
    vi.unstubAllGlobals()
  })

  it('fetches the GLB immediately when Start Interview is clicked', () => {
    renderPage()

    expect(fetchMock).not.toHaveBeenCalledWith('/models/avatar.glb')

    fireEvent.click(screen.getByText('Start Interview'))

    // Synchronous assertion: fetch must have been called before any await
    expect(fetchMock).toHaveBeenCalledWith('/models/avatar.glb')
  })

  it('fetches the GLB exactly once — initThree reuses the prefetched promise', async () => {
    renderPage()
    fireEvent.click(screen.getByText('Start Interview'))

    // Let all async effects (startInterview → setLoading(false) → initThree) settle
    await waitFor(() => {
      expect(fetchMock.mock.calls.filter(([url]) => url === '/models/avatar.glb')).toHaveLength(1)
    })

    // After initThree has had time to run, still only one GLB fetch
    const glbCalls = fetchMock.mock.calls.filter(([url]) => url === '/models/avatar.glb')
    expect(glbCalls).toHaveLength(1)
  })

  it('creates AudioContext synchronously on Start click for browser user-gesture chain', () => {
    renderPage()

    expect(global.AudioContext).not.toHaveBeenCalled()

    fireEvent.click(screen.getByText('Start Interview'))

    expect(global.AudioContext).toHaveBeenCalledTimes(1)
  })

  it('shows the loading spinner after Start is clicked and hides it once the interview loads', async () => {
    renderPage()
    fireEvent.click(screen.getByText('Start Interview'))

    // Spinner is visible while the API call is in flight
    expect(screen.getByText(/preparing your interview/i)).toBeInTheDocument()

    // Once startInterview resolves, the interview view replaces the spinner
    await waitFor(() => {
      expect(screen.queryByText(/preparing your interview/i)).not.toBeInTheDocument()
    })
  })
})
