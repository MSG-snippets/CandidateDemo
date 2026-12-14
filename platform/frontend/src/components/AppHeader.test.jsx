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
  it('links to the HR Portal and the Supply vs Demand dashboard', () => {
    renderAt('/')
    expect(screen.getByRole('link', { name: /hr portal/i })).toHaveAttribute('href', '/hr')
    expect(screen.getByRole('link', { name: /supply vs demand/i })).toHaveAttribute('href', '/supply-demand')
  })

  it('links the logo back to the landing page', () => {
    renderAt('/supply-demand')
    expect(screen.getByRole('link', { name: /hcl eval platform/i })).toHaveAttribute('href', '/')
  })

  it('marks only the current page in the nav', () => {
    renderAt('/supply-demand')
    expect(screen.getByRole('link', { name: /supply vs demand/i })).toHaveAttribute('aria-current', 'page')
    expect(screen.getByRole('link', { name: /hr portal/i })).not.toHaveAttribute('aria-current')
  })

  it('shows nav buttons icon-only on narrow screens while keeping accessible names', () => {
    renderAt('/')
    for (const [name, label] of [[/hr portal/i, 'HR Portal'], [/supply vs demand/i, 'Supply vs Demand']]) {
      const link = screen.getByRole('link', { name })
      expect(link).toHaveAttribute('aria-label', label)
      expect(screen.getByText(label)).toHaveClass('hidden', 'sm:inline')
    }
  })
})
