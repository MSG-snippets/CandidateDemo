import { describe, it, expect } from 'vitest'
import { checkDuplicate } from './duplicateCheck.js'

const jobs = [{ id: 'job-x', title: 'Full Stack Dev' }, { id: 'job-y', title: 'ML Intern' }]

describe('checkDuplicate', () => {
  it('returns completed when candidate list has matching email (case-exact) and roleId', () => {
    const candidates = [{ email: 'a@b.com', selectedRoleId: 'job-x' }]
    const result = checkDuplicate('a@b.com', 'job-x', candidates, null, jobs)
    expect(result).toEqual({ type: 'completed', roleName: 'Full Stack Dev' })
  })

  it('returns completed when submitted email is uppercase (case-insensitive)', () => {
    const candidates = [{ email: 'a@b.com', selectedRoleId: 'job-x' }]
    const result = checkDuplicate('A@B.COM', 'job-x', candidates, null, jobs)
    expect(result).toEqual({ type: 'completed', roleName: 'Full Stack Dev' })
  })

  it('returns null when same email but different roleId exists in candidates', () => {
    const candidates = [{ email: 'a@b.com', selectedRoleId: 'job-x' }]
    const result = checkDuplicate('a@b.com', 'job-y', candidates, null, jobs)
    expect(result).toEqual({ type: null })
  })

  it('returns incomplete when draftCandidate matches email and roleId, no completed match', () => {
    const draft = { email: 'c@d.com', selectedRoleId: 'job-x' }
    const result = checkDuplicate('c@d.com', 'job-x', [], draft, jobs)
    expect(result).toEqual({ type: 'incomplete', roleName: 'Full Stack Dev' })
  })

  it('returns null when draftCandidate matches email but different roleId', () => {
    const draft = { email: 'c@d.com', selectedRoleId: 'job-x' }
    const result = checkDuplicate('c@d.com', 'job-y', [], draft, jobs)
    expect(result).toEqual({ type: null })
  })

  it('returns null when candidates list is empty and draft is null', () => {
    const result = checkDuplicate('x@y.com', 'job-x', [], null, jobs)
    expect(result).toEqual({ type: null })
  })

  it('does not crash and returns null when candidate has no matchResults', () => {
    const candidates = [{ email: 'a@b.com', selectedRoleId: 'job-x' }]
    const result = checkDuplicate('z@z.com', 'job-x', candidates, null, jobs)
    expect(result).toEqual({ type: null })
  })
})
