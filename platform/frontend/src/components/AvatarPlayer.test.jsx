import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { render } from '@testing-library/react'
import { createRef } from 'react'

// Keep the real kit script from replacing the stubbed engine on window.
vi.mock('../avatar-kit/avatar-engine.js', () => ({}))

import AvatarPlayer, { pickInterviewer } from './AvatarPlayer'

describe('pickInterviewer', () => {
  it('assigns Kavya to AI roles', () => {
    expect(pickInterviewer('AI/ML Engineer')).toBe('kavya')
    expect(pickInterviewer('Agentic AI Engineer')).toBe('kavya')
    expect(pickInterviewer('RAG & LLM Developer')).toBe('kavya')
  })

  it('assigns Ananya to core engineering roles and when the role is unknown', () => {
    expect(pickInterviewer('Python Developer')).toBe('ananya')
    expect(pickInterviewer('Full-Stack Developer')).toBe('ananya')
    expect(pickInterviewer('')).toBe('ananya')
    expect(pickInterviewer(undefined)).toBe('ananya')
  })
})

describe('AvatarPlayer', () => {
  let engine

  beforeEach(() => {
    const store = {}
    vi.stubGlobal('localStorage', {
      setItem:    (k, v) => { store[k] = String(v) },
      getItem:    (k) => Object.prototype.hasOwnProperty.call(store, k) ? store[k] : null,
      removeItem: (k) => { delete store[k] },
      clear:      () => { Object.keys(store).forEach(k => delete store[k]) },
    })
    localStorage.setItem('plt_job_title', 'Python Developer')
    engine = {
      speak: vi.fn((id) => {
        const card = document.getElementById(`avatar-card-${id}`)
        card.classList.add('speaking')
        setTimeout(() => card.classList.remove('speaking'), 200)
      }),
      setListening: vi.fn(),
      stopSpeaking: vi.fn(),
    }
    window.AvatarEngine = vi.fn(function AvatarEngine() { return engine })
  })

  afterEach(() => {
    delete window.AvatarEngine
    vi.clearAllMocks()
    vi.unstubAllGlobals()
  })

  it('does not start the engine until an interview session exists', () => {
    const onReady = vi.fn()
    render(<AvatarPlayer onReady={onReady} />)
    expect(window.AvatarEngine).not.toHaveBeenCalled()
    expect(onReady).not.toHaveBeenCalled()
  })

  it('starts the engine once and reports ready when the session is set', () => {
    const onReady = vi.fn()
    const { rerender } = render(<AvatarPlayer interviewId={null} onReady={onReady} />)
    rerender(<AvatarPlayer interviewId="sess-1" onReady={onReady} />)
    rerender(<AvatarPlayer interviewId="sess-1" onReady={onReady} />)
    expect(window.AvatarEngine).toHaveBeenCalledTimes(1)
    expect(window.AvatarEngine).toHaveBeenCalledWith({ assetBasePath: '/avatars' })
    expect(onReady).toHaveBeenCalledTimes(1)
  })

  it('reports an error when the engine script did not load', () => {
    delete window.AvatarEngine
    const onError = vi.fn()
    render(<AvatarPlayer interviewId="sess-1" onError={onError} />)
    expect(onError).toHaveBeenCalledWith(expect.any(Error))
  })

  it('shows only the assigned interviewer card', () => {
    const { container } = render(<AvatarPlayer interviewId="sess-1" />)
    expect(container.querySelector('#avatar-card-ananya').style.display).toBe('')
    expect(container.querySelector('#avatar-card-kavya').style.display).toBe('none')
  })

  it('resolves speak() true after the avatar has spoken, then returns to listening', async () => {
    const ref = createRef()
    render(<AvatarPlayer ref={ref} interviewId="sess-1" />)
    const spoke = await ref.current.speak('What is a closure?')
    expect(spoke).toBe(true)
    expect(engine.speak).toHaveBeenCalledWith('ananya', 'What is a closure?')
    expect(engine.setListening).toHaveBeenCalledWith('ananya', true)
  })

  it('resolves speak() false when there is no session yet', async () => {
    const ref = createRef()
    render(<AvatarPlayer ref={ref} />)
    await expect(ref.current.speak('hello')).resolves.toBe(false)
    expect(engine.speak).not.toHaveBeenCalled()
  })
})
