import { describe, it, expect } from 'vitest'
import { render, screen } from '@testing-library/react'
import { MemoryRouter, Routes, Route } from 'react-router-dom'
import SupplyDemandPage from './SupplyDemandPage'

function renderPage() {
  return render(
    <MemoryRouter initialEntries={['/supply-demand']}>
      <Routes>
        <Route path="/supply-demand" element={<SupplyDemandPage />} />
      </Routes>
    </MemoryRouter>,
  )
}

describe('SupplyDemandPage', () => {
  it('shows the platform header above the embedded dashboard', () => {
    renderPage()
    expect(screen.getByRole('link', { name: /hr portal/i })).toBeInTheDocument()
    expect(screen.getByTitle(/supply vs demand/i)).toHaveAttribute(
      'src',
      '/supply-demand/Employee_Demand_Dashboard.html',
    )
  })

  it('stretches the dashboard to fill the space below the header', () => {
    renderPage()
    expect(screen.getByTitle(/supply vs demand/i)).toHaveClass('flex-1', 'min-h-0')
  })
})
