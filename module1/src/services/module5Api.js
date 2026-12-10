const M5_BASE = import.meta.env.VITE_MODULE5_URL || 'http://localhost:8005'

export async function applyViaModule5(name, email, cvData, jobTitle) {
  const jobsRes = await fetch(`${M5_BASE}/jobs`)
  if (!jobsRes.ok) throw new Error(`Failed to fetch jobs from pipeline (${jobsRes.status})`)
  const jobs = await jobsRes.json()

  if (jobs.length === 0) throw new Error('No active jobs available in the pipeline.')

  const match = jobs.find((j) => j.title.toLowerCase() === (jobTitle || '').toLowerCase())
  const job = match ?? jobs[0]

  const applyRes = await fetch(`${M5_BASE}/jobs/${job.id}/apply`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name, email, cv_data: cvData }),
  })
  if (!applyRes.ok) throw new Error(`Application submission failed (${applyRes.status})`)

  return applyRes.json()
}
