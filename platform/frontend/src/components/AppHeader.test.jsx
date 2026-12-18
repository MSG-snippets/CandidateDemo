import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import AppHeader from './AppHeader'

function renderAt(path) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <AppHeader />
    </MemoryRouter>,
  )
}

describe('AppHeader', () => {
  it('links to Talent Acquisition Gateway and the Talent Pool Planner', () => {
    renderAt('/')
    expect(screen.getByRole('link', { name: /talent acquisition gateway/i })).toHaveAttribute('href', '/tag')
    expect(screen.getByRole('link', { name: /talent pool planner/i })).toHaveAttribute('href', '/supply-demand')
  })

  it('links the logo back to the landing page', () => {
    renderAt('/supply-demand')
    expect(screen.getByRole('link', { name: /hcltech/i })).toHaveAttribute('href', '/')
  })

  it('marks only the current page in the nav', () => {
    renderAt('/supply-demand')
    expect(screen.getByRole('link', { name: /talent pool planner/i })).toHaveAttribute('aria-current', 'page')
    expect(screen.getByRole('link', { name: /talent acquisition gateway/i })).not.toHaveAttribute('aria-current')
  })

  it('shows nav buttons icon-only on narrow screens while keeping accessible names', () => {
    renderAt('/')
    for (const [name, label] of [[/talent acquisition gateway/i, 'Talent Acquisition Gateway'], [/talent pool planner/i, 'Talent Pool Planner']]) {
      const link = screen.getByRole('link', { name })
      expect(link).toHaveAttribute('aria-label', label)
      expect(screen.getByText(label)).toHaveClass('hidden', 'sm:inline')
    }
  })
})
