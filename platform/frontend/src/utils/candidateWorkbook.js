const valueOrUnavailable = (value) => value == null || value === '' ? 'Not available' : value

const reportScore = (report, key) => (
  report?.scores?.[key] ?? report?.[`${key}_score`] ?? 'Not available'
)

const saveBlob = (blob, fileName) => {
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = fileName
  document.body.appendChild(link)
  link.click()
  link.remove()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}

export async function downloadAllCandidatesWorkbook({ applications, reports, jobs, statuses }) {
  const { default: writeXlsxFile } = await import('write-excel-file/browser')
  const reportById = new Map(reports.map((report) => [report.candidate_id, report]))
  const jobById = new Map(jobs.map((job) => [job.id, job]))
  const header = (labels) => labels.map((value) => ({ value, fontWeight: 'bold' }))
  const stageLabels = [...new Set(Object.values(statuses).flatMap((s) => (s?.stages || []).map((x) => x.label)))]

  const candidateRows = applications.map((application) => {
    const report = reportById.get(application.candidate_id)
    const status = statuses[application.candidate_id]
    const stageDone = new Map((status?.stages || []).map((stage) => [stage.label, stage.done]))
    return [
      application.candidate_id,
      valueOrUnavailable(application.name),
      valueOrUnavailable(application.email),
      valueOrUnavailable(application.job_title || jobById.get(application.job_id)?.title),
      valueOrUnavailable(application.applied_at),
      valueOrUnavailable(application.hr_decision),
      valueOrUnavailable(report?.recommendation_label),
      ...['cv', 'written', 'interview', 'behavior', 'coding', 'final'].map((key) => reportScore(report, key)),
      ...stageLabels.map((label) => (stageDone.has(label) ? (stageDone.get(label) ? 'Complete' : 'Incomplete') : 'Not available')),
    ]
  })

  const jobRows = jobs.map((job) => [
    job.id,
    valueOrUnavailable(job.title),
    valueOrUnavailable(job.company),
    job.is_active ? 'Active' : 'Closed',
    valueOrUnavailable(job.difficulty),
    valueOrUnavailable(job.num_questions),
    (job.required_skills || []).join(', ') || 'Not available',
    valueOrUnavailable(job.description),
    applications.filter((application) => application.job_id === job.id).length,
  ])

  const workbook = await writeXlsxFile([
    {
      data: [
        header(['Candidate ID', 'Name', 'Email', 'Job', 'Applied at', 'HR decision', 'Recommendation',
          'CV score', 'Written score', 'Interview score', 'Behavior score', 'Coding score', 'Final score', ...stageLabels]),
        ...candidateRows,
      ],
      sheet: 'Candidates',
      columns: [{ width: 24 }, { width: 24 }, { width: 30 }, { width: 28 }, { width: 24 }, { width: 14 }, { width: 18 },
        ...Array(6).fill({ width: 14 }), ...stageLabels.map(() => ({ width: 18 }))],
    },
    {
      data: [
        header(['Job ID', 'Title', 'Company', 'Status', 'Difficulty', 'Questions', 'Required skills', 'Description', 'Applicants']),
        ...jobRows,
      ],
      sheet: 'Job Requirements',
      columns: [{ width: 24 }, { width: 28 }, { width: 22 }, { width: 10 }, { width: 12 }, { width: 10 }, { width: 40 }, { width: 60 }, { width: 11 }],
    },
  ]).toBlob()

  saveBlob(workbook, `all-candidates-${new Date().toISOString().slice(0, 10)}.xlsx`)
}

export async function downloadCandidateWorkbook({ application, status, job, report }) {
  const { default: writeXlsxFile } = await import('write-excel-file/browser')
  const stages = Array.isArray(status?.stages) ? status.stages : []
  const requiredSkills = Array.isArray(job?.required_skills) ? job.required_skills : []
  const assessedSkills = status?.resume?.skills || application.merged_skills || []
  const scoreRows = [
    ['Resume / CV', reportScore(report, 'cv')],
    ['Written test', reportScore(report, 'written')],
    ['Interview', reportScore(report, 'interview')],
    ['Behavior (camera)', reportScore(report, 'behavior')],
    ['Coding test', reportScore(report, 'coding')],
    ['Final', reportScore(report, 'final')],
  ]
  const timeTaken = report?.time_taken || {}

  const statusRows = [
    ['Candidate Status and Evaluation'],
    ['Generated at', new Date().toISOString()],
    [],
    ['Candidate / Application'],
    ['Candidate ID', valueOrUnavailable(application.candidate_id)],
    ['Name', valueOrUnavailable(status?.name || application.name)],
    ['Email', valueOrUnavailable(status?.email || application.email)],
    ['Job title', valueOrUnavailable(job?.title || application.job_title)],
    ['Company', valueOrUnavailable(job?.company)],
    ['Applied at', valueOrUnavailable(application.applied_at)],
    ['HR decision', valueOrUnavailable(status?.hr_decision || application.hr_decision)],
    ['Recommendation', valueOrUnavailable(report?.recommendation_label || report?.recommendation)],
    ['Report summary', valueOrUnavailable(report?.summary)],
    ['Strengths', valueOrUnavailable(report?.strengths?.join('; '))],
    ['Concerns', valueOrUnavailable(report?.concerns?.join('; '))],
    [],
    ['Assessment Progress'],
    ['Stage', 'Status'],
    ...stages.map((stage) => [stage.label, stage.done ? 'Complete' : 'Incomplete']),
    [],
    ['Scores (out of 100)'],
    ['Assessment', 'Score'],
    ...scoreRows,
    [],
    ['Time Taken'],
    ['Assessment', 'Seconds'],
    ['Written test', valueOrUnavailable(timeTaken.written_seconds)],
    ['Interview', valueOrUnavailable(timeTaken.interview_seconds)],
    ['Coding test', valueOrUnavailable(timeTaken.coding_seconds)],
  ]

  const requirementsRows = [
    ['Job Requirements and Assessment Skills'],
    ['Job ID', valueOrUnavailable(job?.id || application.job_id)],
    ['Job title', valueOrUnavailable(job?.title || application.job_title)],
    ['Company', valueOrUnavailable(job?.company)],
    ['Description', valueOrUnavailable(job?.description)],
    ['Difficulty', valueOrUnavailable(job?.difficulty || status?.resume?.difficulty)],
    ['Written-test question count', valueOrUnavailable(job?.num_questions || status?.resume?.num_questions)],
    [],
    ['Skill category', 'Skill'],
    ...requiredSkills.map((skill) => ['Required for the job', skill]),
    ...assessedSkills.map((skill) => ['Included in assessment', skill]),
  ]

  const workbook = await writeXlsxFile([
    {
      data: statusRows,
      sheet: 'Candidate Status',
      columns: [{ width: 30 }, { width: 60 }],
    },
    {
      data: requirementsRows,
      sheet: 'Job Requirements',
      columns: [{ width: 32 }, { width: 60 }],
    },
  ]).toBlob()

  const candidateId = String(application.candidate_id || 'candidate').replace(/[^a-zA-Z0-9_-]/g, '_')
  const url = URL.createObjectURL(workbook)
  const link = document.createElement('a')
  link.href = url
  link.download = `candidate-${candidateId}-status.xlsx`
  document.body.appendChild(link)
  link.click()
  link.remove()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}
