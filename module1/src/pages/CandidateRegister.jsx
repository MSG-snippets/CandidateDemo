import { useMemo, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useAppStore } from '../store/appStore'
import { checkDuplicate } from '../services/duplicateCheck'
import OnboardingShell from '../components/OnboardingShell'
import { Alert, AlertDescription, AlertTitle } from '../components/ui/alert'
import { Button } from '../components/ui/button'
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle
} from '../components/ui/card'
import { Input } from '../components/ui/input'
import { Label } from '../components/ui/label'

const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/

export default function CandidateRegister() {
  const navigate = useNavigate()
  const draftCandidate = useAppStore((state) => state.draftCandidate)
  const setDraftCandidate = useAppStore((state) => state.setDraftCandidate)
  const candidates = useAppStore((state) => state.candidates)
  const jobs = useAppStore((state) => state.jobs)

  const activeJobs = useMemo(() => jobs.filter((job) => job.isActive), [jobs])

  const [form, setForm] = useState({
    name: draftCandidate?.name || '',
    email: draftCandidate?.email || '',
    phone: draftCandidate?.phone || '',
    selectedRoleId: draftCandidate?.selectedRoleId || activeJobs[0]?.id || ''
  })
  const [errors, setErrors] = useState({})
  const [duplicateError, setDuplicateError] = useState(null)
  const [resumeDraftData, setResumeDraftData] = useState(null)

  const clearDuplicateState = () => {
    setDuplicateError(null)
    setResumeDraftData(null)
  }

  const handleSubmit = (event) => {
    event.preventDefault()
    const nextErrors = {}
    if (!form.name.trim()) nextErrors.name = 'Full Name is required.'
    if (!form.email.trim()) nextErrors.email = 'Email Address is required.'
    else if (!emailRegex.test(form.email)) nextErrors.email = 'Please enter a valid email address.'
    if (!form.selectedRoleId) nextErrors.selectedRoleId = 'Please select a role.'

    setErrors(nextErrors)
    if (Object.keys(nextErrors).length > 0) return

    const duplicateResult = checkDuplicate(
      form.email,
      form.selectedRoleId,
      candidates,
      draftCandidate,
      jobs
    )

    if (duplicateResult.type === 'completed') {
      setDuplicateError(
        `You have already applied for ${duplicateResult.roleName}. Each candidate may only apply once per role.`
      )
      return
    }

    if (duplicateResult.type === 'incomplete') {
      setResumeDraftData(draftCandidate)
      return
    }

    clearDuplicateState()
    setDraftCandidate({
      id: draftCandidate?.id || crypto.randomUUID(),
      name: form.name.trim(),
      email: form.email.trim(),
      phone: form.phone.trim() || null,
      selectedRoleId: form.selectedRoleId
    })
    navigate('/upload')
  }

  return (
    <OnboardingShell
      step={1}
      title="Tell us a little about yourself"
      description="Start by entering your contact details so we can attach them to your application."
      compact
    >
      <div className="max-w-3xl">
        <Card>
          <CardHeader>
            <CardTitle>Candidate Details</CardTitle>
            <CardDescription>These details are used to create your application profile.</CardDescription>
          </CardHeader>
          <CardContent>
            {duplicateError && (
              <Alert variant="destructive" className="mb-6">
                <AlertTitle>Application already submitted</AlertTitle>
                <AlertDescription>{duplicateError}</AlertDescription>
              </Alert>
            )}

            {resumeDraftData && (
              <Alert variant="warning" className="mb-6">
                <AlertTitle>Unfinished application</AlertTitle>
                <AlertDescription className="space-y-3">
                  <p>
                    You have an unfinished application for{' '}
                    {jobs.find((j) => j.id === resumeDraftData.selectedRoleId)?.title ?? resumeDraftData.selectedRoleId}.
                  </p>
                  <Button
                    type="button"
                    variant="outline"
                    onClick={() => {
                      setDraftCandidate({
                        ...resumeDraftData,
                        name: form.name.trim(),
                        phone: form.phone.trim() || null,
                      })
                      navigate('/upload')
                    }}
                    className="border-amber-300 bg-white"
                  >
                    Continue Application
                  </Button>
                </AlertDescription>
              </Alert>
            )}

            <form className="space-y-6" onSubmit={handleSubmit}>
              <div className="space-y-2">
                <Label htmlFor="name">Full Name</Label>
                <Input
                  id="name"
                  value={form.name}
                  onChange={(event) => setForm((current) => ({ ...current, name: event.target.value }))}
                />
                {errors.name && <p className="text-sm text-rose-600">{errors.name}</p>}
              </div>

              <div className="space-y-2">
                <Label htmlFor="email">Email Address</Label>
                <Input
                  id="email"
                  type="email"
                  value={form.email}
                  onChange={(event) => {
                    clearDuplicateState()
                    setForm((current) => ({ ...current, email: event.target.value }))
                  }}
                />
                {errors.email && <p className="text-sm text-rose-600">{errors.email}</p>}
              </div>

              <div className="space-y-2">
                <Label htmlFor="phone">Phone Number</Label>
                <Input
                  id="phone"
                  value={form.phone}
                  onChange={(event) => setForm((current) => ({ ...current, phone: event.target.value }))}
                />
              </div>

              <div className="space-y-2">
                <Label htmlFor="selectedRoleId">Role You Are Applying For</Label>
                {activeJobs.length === 0 ? (
                  <p className="text-sm text-slate-500">No open roles currently available.</p>
                ) : (
                  <select
                    id="selectedRoleId"
                    value={form.selectedRoleId}
                    onChange={(event) => {
                      clearDuplicateState()
                      setForm((current) => ({ ...current, selectedRoleId: event.target.value }))
                    }}
                    aria-invalid={errors.selectedRoleId ? 'true' : undefined}
                    aria-describedby={errors.selectedRoleId ? 'selectedRoleId-error' : undefined}
                    className="flex h-10 w-full rounded-md border border-input bg-background px-3 py-2 text-sm ring-offset-background focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-50"
                  >
                    {activeJobs.map((job) => (
                      <option key={job.id} value={job.id}>
                        {job.title}
                      </option>
                    ))}
                  </select>
                )}
                {errors.selectedRoleId && (
                  <p id="selectedRoleId-error" className="text-sm text-rose-600">
                    {errors.selectedRoleId}
                  </p>
                )}
              </div>

              <CardFooter className="justify-between px-0 pb-0">
                <Link to="/" className="text-sm font-medium text-slate-600 hover:text-slate-900">
                  Back
                </Link>
                <Button type="submit" disabled={activeJobs.length === 0 || !!duplicateError}>
                  Continue to Resume Upload
                </Button>
              </CardFooter>
            </form>
          </CardContent>
        </Card>
      </div>
    </OnboardingShell>
  )
}
