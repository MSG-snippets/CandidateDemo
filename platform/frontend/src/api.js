const M1 = import.meta.env.VITE_MODULE1_URL || 'http://localhost:8000'
const M2 = import.meta.env.VITE_MODULE2_URL || 'http://localhost:8002'
const M4 = import.meta.env.VITE_MODULE4_URL || 'http://localhost:8004'
const M5 = import.meta.env.VITE_MODULE5_URL || 'http://localhost:8005'

const readError = async (r) => {
  try {
    const data = await r.json()
    if (!data) return 'Request failed (' + r.status + ')'
    return data.detail || data.message || JSON.stringify(data)
  } catch {
    try {
      const text = await r.text()
      return text || 'Request failed (' + r.status + ')'
    } catch {
      return 'Request failed (' + r.status + ')'
    }
  }
}

const json = async (r) => {
  if (!r.ok) return Promise.reject(await readError(r))
  return r.json()
}

const withTimeout = async (ms, fn) => {
  const ctrl = new AbortController()
  const timer = setTimeout(() => ctrl.abort(), ms)
  try {
    return await fn(ctrl.signal)
  } finally {
    clearTimeout(timer)
  }
}

const post = (url, body, { signal } = {}) => fetch(url, {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(body),
  signal,
}).then(json)

const get = (url, { signal } = {}) => fetch(url, { signal }).then(json)

const patch = (url, { signal } = {}) => fetch(url, { method: 'PATCH', signal }).then(json)

// â”€â”€ Module 1 â€” CV â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
export const parseResume = async (file) => {
  const { extractTextFromFile } = await import('./utils/textExtractor.js')
  const { parseResumeText } = await import('./utils/resumeParser.js')

  try {
    const rawText = await extractTextFromFile(file)
    const parsed = parseResumeText(rawText)
    parsed.cvFileName = file.name

    const isSparse = (parsed.skills?.length || 0) < 3 || (parsed.education?.length || 0) === 0

    if (isSparse) {
      try {
        const m1Result = await tryModule1Fallback(file)
        return mergeParsedData(parsed, m1Result)
      } catch {
        return parsed
      }
    }

    return parsed
  } catch (err) {
    const msg = err?.message || String(err)
    throw `Could not parse — ${msg || 'test will use job skill requirements only'}`
  }
}

const tryModule1Fallback = (file) => {
  const fd = new FormData()
  fd.append('file', file)
  return withTimeout(60_000, (signal) =>
    fetch(`${M1}/parse-resume`, { method: 'POST', body: fd, signal }).then(json)
  )
}

const mergeParsedData = (frontendResult, m1Result) => {
  if (!m1Result) return frontendResult
  return {
    ...frontendResult,
    skills: [...new Set([...(m1Result.skills || []), ...(frontendResult.skills || [])])].slice(0, 20),
    education: m1Result.education?.length > frontendResult.education?.length ? m1Result.education : frontendResult.education,
    experience: m1Result.experience?.length > frontendResult.experience?.length ? m1Result.experience : frontendResult.experience,
  }
}

// â”€â”€ Module 2 â€” Written Test â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
export const generateTest = (body) => {
  return withTimeout(180_000, (signal) => (
    post(`${M2}/tests/generate`, body, { signal })
  ))
}
export const getTest = (id) => withTimeout(30_000, (signal) => (
  get(`${M2}/tests/${id}`, { signal })
))
export const submitTest = (id, body) => withTimeout(120_000, (signal) => (
  post(`${M2}/tests/${id}/submit`, body, { signal })
))
export const getM2AdminResults = () => get(`${M2}/module2/admin/results`).catch(() => [])

// â”€â”€ Module 3 â€” AI Interview â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
const M3 = import.meta.env.VITE_MODULE3_URL || 'http://localhost:8003'
export const startInterview = (body) => withTimeout(300_000, (signal) => (
  post(`${M3}/interview/start`, body, { signal })
))
export const submitInterviewAnswer = (id, body) => withTimeout(90_000, (signal) => (
  post(`${M3}/interview/${id}/answer`, body, { signal })
))
export const finishInterviewEarly = (id) => withTimeout(30_000, (signal) => (
  post(`${M3}/interview/${id}/finish`, {}, { signal })
))
export const getInterviewResult = (id) => withTimeout(30_000, (signal) => (
  get(`${M3}/interview/${id}/result`, { signal })
))
export const getM3AdminResults = () => get(`${M3}/module3/admin/results`).catch(() => [])
export const transcribeAudio = (blob) => withTimeout(120_000, async (signal) => {
  const form = new FormData()
  form.append('file', blob, 'audio.webm')
  const res = await fetch(`${M3}/transcribe`, { method: 'POST', body: form, signal })
  return json(res)
})
export const synthesiseSpeech = async (text) => {
  const r = await fetch(`${M3}/tts`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text }),
  })
  if (!r.ok) return Promise.reject(await readError(r))
  return r.blob()
}

export const synthesiseSpeechWithCues = async (text, voice = 'af_heart', signal, session_id = null, q_index = null) => {
  const body = { text, voice }
  if (session_id !== null && q_index !== null) { body.session_id = session_id; body.q_index = q_index }
  const r = await fetch(`${M3}/tts-with-cues`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
    signal,
  })
  if (!r.ok) return Promise.reject(await readError(r))
  const { audio_b64, cues } = await r.json()
  const bytes = Uint8Array.from(atob(audio_b64), c => c.charCodeAt(0))
  const audioBlob = new Blob([bytes], { type: 'audio/wav' })
  return { audioBlob, cues: cues ?? null }
}

// HeyGen signalling — used by HeyGenStreamPlayer (U3)
export const heyGenStart = (sessionId, sdpAnswer) =>
  withTimeout(15_000, (signal) =>
    post(`${M3}/heygen/session/${encodeURIComponent(sessionId)}/start`, { sdp_answer: sdpAnswer }, { signal })
  )
export const stopHeyGenSession = (sessionId) =>
  withTimeout(10_000, (signal) =>
    fetch(`${M3}/heygen/session/${encodeURIComponent(sessionId)}`, { method: 'DELETE', signal }).then(r => {
      if (!r.ok && r.status !== 404) return Promise.reject(`stopHeyGenSession failed: ${r.status}`)
    })
  )
// HeyGen session management — used by InterviewPage (U4)
export const createHeyGenSession = (interviewId) =>
  withTimeout(15_000, (signal) =>
    post(`${M3}/heygen/session`, { interview_id: interviewId }, { signal })
  )
export const heyGenSpeak = (interviewId, text) =>
  withTimeout(15_000, (signal) =>
    post(`${M3}/heygen/session/${encodeURIComponent(interviewId)}/speak`, { text }, { signal })
  )

// â”€â”€ Module 4 â€” Coding â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
export const startCodingSession = (body) => withTimeout(60_000, (signal) => (
  post(`${M4}/session/start`, body, { signal })
))
export const getProblems = () => withTimeout(30_000, (signal) => (
  get(`${M4}/problems`, { signal })
))
export const getProblem = (id) => withTimeout(30_000, (signal) => (
  get(`${M4}/problems/${id}`, { signal })
))
export const runCode = (problemId, body) => withTimeout(180_000, (signal) => (
  post(`${M4}/problems/${problemId}/run`, body, { signal })
))
export const runCustom = (problemId, body) => withTimeout(180_000, (signal) => (
  post(`${M4}/problems/${problemId}/run-custom`, body, { signal })
))
export const submitCode = (problemId, body) => withTimeout(120_000, (signal) => (
  post(`${M4}/problems/${problemId}/submit`, body, { signal })
))
export const getM4AdminResults = () => withTimeout(30_000, (signal) => (
  get(`${M4}/module4/admin/results`, { signal })
)).catch(() => [])

// â”€â”€ Module 5 â€” Jobs / Applications / Reports â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
export const listJobs = () => get(`${M5}/jobs`)
export const getJob = (id) => get(`${M5}/jobs/${id}`)
export const createJob = (body) => post(`${M5}/jobs`, body)
export const toggleJob = (id) => patch(`${M5}/jobs/${id}`)
export const applyToJob = (jobId, body) => withTimeout(60_000, (signal) => (
  post(`${M5}/jobs/${jobId}/apply`, body, { signal })
))
export const getApplication = (candidateId) => get(`${M5}/applications/${candidateId}`)
export const getApplicationStatus = (candidateId) => get(`${M5}/applications/${candidateId}/status`)
export const setHRDecision = (candidateId, body) => fetch(`${M5}/applications/${candidateId}/decision`, { method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) }).then(json)
export const listApplications = () => get(`${M5}/module5/admin/applications`).catch(() => [])
export const deleteApplication = (candidateId) => fetch(`${M5}/applications/${candidateId}`, { method: 'DELETE' }).then(json)
export const generateFinalReport = (body) => post(`${M5}/module5/report`, body)
export const getFinalReport = (candidateId) => get(`${M5}/module5/report/${candidateId}`)
export const getAllFinalReports = () => get(`${M5}/module5/admin/reports`).catch(() => [])
