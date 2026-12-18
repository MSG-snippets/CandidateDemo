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
  createHeyGenSession: vi.fn(),
  heyGenSpeak: vi.fn(),
}))

vi.mock('../components/BehaviorCamera', async () => {
  const { forwardRef } = await import('react')
  return { default: forwardRef(() => null) }
})

vi.mock('../components/AvatarPlayer', async () => {
  const { forwardRef } = await import('react')
  return { default: forwardRef(() => null) }
})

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

describe('InterviewPage – avatar flow', () => {
  beforeEach(() => {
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

  it('shows the splash screen before the interview starts', () => {
    renderPage()
    expect(screen.getByText(/Ready to begin/i)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /start interview/i })).toBeInTheDocument()
  })

  it('shows the loading spinner after Start is clicked and hides it once the interview loads', async () => {
    renderPage()
    fireEvent.click(screen.getByRole('button', { name: /start interview/i }))

    // Spinner is visible while the API call is in flight
    expect(screen.getByText(/preparing your interview/i)).toBeInTheDocument()

    // Once startInterview resolves, the interview view replaces the spinner
    await waitFor(() => {
      expect(screen.queryByText(/preparing your interview/i)).not.toBeInTheDocument()
    })
  })

  it('displays the first question after startInterview resolves', async () => {
    renderPage()
    fireEvent.click(screen.getByRole('button', { name: /start interview/i }))

    await waitFor(() => {
      expect(screen.getByText('What is a closure?')).toBeInTheDocument()
    })
  })

  it('starts a fresh 30 minutes when the earlier attempt ran out, so the answer box stays available', async () => {
    // An abandoned attempt that started 31 minutes ago.
    localStorage.setItem('plt_interview_start_cand-1', String(Date.now() - 31 * 60 * 1000))
    renderPage()
    fireEvent.click(screen.getByRole('button', { name: /start interview/i }))

    await waitFor(() => {
      expect(screen.getByText('What is a closure?')).toBeInTheDocument()
    })
    expect(screen.getByRole('textbox')).toBeEnabled()
    const restartedAt = Number(localStorage.getItem('plt_interview_start_cand-1'))
    expect(Date.now() - restartedAt).toBeLessThan(5000)
  })

  it('does not call HeyGen APIs (the avatar runs locally)', async () => {
    const { createHeyGenSession, heyGenSpeak } = await import('../api')
    renderPage()
    fireEvent.click(screen.getByRole('button', { name: /start interview/i }))

    await waitFor(() => {
      expect(screen.getByText('What is a closure?')).toBeInTheDocument()
    })
    expect(createHeyGenSession).not.toHaveBeenCalled()
    expect(heyGenSpeak).not.toHaveBeenCalled()
  })
})
