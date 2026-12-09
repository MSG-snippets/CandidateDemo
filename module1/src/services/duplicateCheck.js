/**
 * Checks whether email+roleId already exists as a completed or in-progress application.
 *
 * @param {string} email - Submitted email address
 * @param {string} roleId - Submitted role ID
 * @param {Array} candidates - Completed candidates from the store
 * @param {object|null} draftCandidate - Current draft from the store
 * @param {Array} jobs - All jobs (used to resolve display name)
 * @returns {{ type: 'completed'|'incomplete'|null, roleName?: string }}
 */
export function checkDuplicate(email, roleId, candidates, draftCandidate, jobs) {
  const normalizedEmail = email.toLowerCase()
  const roleName = jobs.find((j) => j.id === roleId)?.title ?? roleId

  const completedMatch = (candidates || []).some(
    (c) => c.email?.toLowerCase() === normalizedEmail && c.selectedRoleId === roleId
  )
  if (completedMatch) return { type: 'completed', roleName }

  const draftMatch =
    draftCandidate &&
    draftCandidate.email?.toLowerCase() === normalizedEmail &&
    draftCandidate.selectedRoleId === roleId
  if (draftMatch) return { type: 'incomplete', roleName }

  return { type: null }
}
