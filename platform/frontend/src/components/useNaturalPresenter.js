import { useEffect, useRef, useState } from 'react'

const M3 = import.meta.env.VITE_MODULE3_URL || 'http://localhost:8003'

function pauseForPoll(signal) {
  return new Promise((resolve, reject) => {
    const abort = () => { clearTimeout(timer); reject(signal.reason) }
    const timer = setTimeout(() => { signal.removeEventListener('abort', abort); resolve() }, 1500)
    if (signal.aborted) abort()
    else signal.addEventListener('abort', abort, { once: true })
  })
}

async function request(path, signal, text) {
  const response = await fetch(`${M3}${path}`, {
    signal,
    ...(text === undefined ? {} : {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text }),
    }),
  })
  if (!response.ok) throw new Error('Presenter unavailable')
  return response.json()
}

export default function useNaturalPresenter() {
  const videoRef = useRef(null)
  const pendingRef = useRef(null)
  const [status, setStatus] = useState('idle')
  const [notice, setNotice] = useState('')

  function cancel() {
    pendingRef.current?.abort()
    const video = videoRef.current
    if (video) { video.pause(); video.removeAttribute('src'); video.load() }
    setStatus('idle')
  }

  useEffect(() => () => {
    pendingRef.current?.abort()
    videoRef.current?.pause()
  }, [])

  async function play(text, signal) {
    const controller = new AbortController()
    pendingRef.current = controller
    const abort = () => controller.abort()
    signal.addEventListener('abort', abort, { once: true })
    if (signal.aborted) controller.abort()
    // A failed/hung job must not leave the user waiting indefinitely.
    const timeout = setTimeout(abort, 60 * 60 * 1000)
    try {
      const capability = await request('/presenter/capabilities', controller.signal)
      if (!capability.available) return false
      setNotice('')
      setStatus('preparing')
      let job = await request('/presenter/clips', controller.signal, text)
      while (job.status === 'queued' || job.status === 'rendering') {
        await pauseForPoll(controller.signal)
        job = await request(`/presenter/clips/${job.id}`, controller.signal)
      }
      if (job.status !== 'ready') throw new Error('Video preparation failed')
      if (controller.signal.aborted) throw controller.signal.reason
      const video = videoRef.current
      if (!video) throw new Error('Presenter player is unavailable')
      video.src = `${M3}${job.video_url}`
      video.load()
      await new Promise((resolve, reject) => {
        const cleanup = () => {
          video.removeEventListener('ended', ended)
          video.removeEventListener('error', failed)
          controller.signal.removeEventListener('abort', cancelled)
        }
        const ended = () => { cleanup(); resolve() }
        const failed = () => { cleanup(); reject(new Error('Video playback failed')) }
        const cancelled = () => { video.pause(); cleanup(); reject(controller.signal.reason) }
        video.addEventListener('ended', ended, { once: true })
        video.addEventListener('error', failed, { once: true })
        controller.signal.addEventListener('abort', cancelled, { once: true })
        video.play().then(() => {
          if (!controller.signal.aborted && pendingRef.current === controller) setStatus('playing')
          else video.pause()
        }).catch(error => { cleanup(); reject(error) })
      })
      return true
    } catch (error) {
      if (signal.aborted) throw error
      setNotice(controller.signal.aborted
        ? 'Reading the question aloud.' : 'Video unavailable. Reading the question aloud.')
      return false
    } finally {
      clearTimeout(timeout)
      signal.removeEventListener('abort', abort)
      if (pendingRef.current === controller) {
        pendingRef.current = null
        setStatus('idle')
      }
    }
  }

  return { videoRef, status, notice, play, cancel,
    hearNow: () => pendingRef.current?.abort() }
}
