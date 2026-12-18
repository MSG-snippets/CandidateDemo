import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { render } from '@testing-library/react'
import { createRef } from 'react'

// Uses the real AvatarEngine (not mocked) with a fake speech API, to check
// which voice each interviewer actually speaks with.

const VOICES = [
  { name: 'Microsoft David - English (United States)', lang: 'en-US', voiceURI: 'David' },
  { name: 'Microsoft Zira - English (United States)', lang: 'en-US', voiceURI: 'Zira' },
  { name: 'Microsoft Mark - English (United States)', lang: 'en-US', voiceURI: 'Mark' },
]

class FakeUtterance {
  constructor(text) {
    this.text = text
    this.voice = null
    this.pitch = 1
    this.rate = 1
  }
}

import AvatarPlayer from './AvatarPlayer'

describe('avatar voices are female', () => {
  let spoken

  beforeEach(() => {
    spoken = []
    const store = {}
    vi.stubGlobal('localStorage', {
      setItem: (k, v) => { store[k] = String(v) },
      getItem: (k) => (Object.prototype.hasOwnProperty.call(store, k) ? store[k] : null),
      removeItem: (k) => { delete store[k] },
      clear: () => { Object.keys(store).forEach((k) => delete store[k]) },
    })
    vi.stubGlobal('SpeechSynthesisUtterance', FakeUtterance)
    vi.stubGlobal('speechSynthesis', {
      getVoices: () => VOICES,
      speak: vi.fn((u) => { spoken.push(u) }),
      cancel: vi.fn(),
      onvoiceschanged: null,
    })
  })

  afterEach(() => {
    vi.unstubAllGlobals()
    vi.clearAllMocks()
  })

  async function speakAs(jobTitle) {
    localStorage.setItem('plt_job_title', jobTitle)
    const ref = createRef()
    render(<AvatarPlayer ref={ref} interviewId="sess-1" />)
    ref.current.speak('Welcome to the interview.') // resolves via timeout; we only need the utterance
    return spoken[0]
  }

  it('Ananya (core engineering) speaks with a female voice', async () => {
    const u = await speakAs('Python Developer')
    expect(u.voice?.name).toMatch(/Zira/)
    expect(u.pitch).toBe(1.08)
  })

  it('Kavya (AI roles) speaks with a female voice', async () => {
    const u = await speakAs('AI/ML Engineer')
    expect(u.voice?.name).toMatch(/Zira/)
    expect(u.pitch).toBe(1.12)
  })
})
