import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { render, act } from '@testing-library/react'
import HeyGenStreamPlayer from './HeyGenStreamPlayer'

vi.mock('../api', () => ({
  heyGenStart: vi.fn(),
  stopHeyGenSession: vi.fn(),
}))

import { heyGenStart, stopHeyGenSession } from '../api'

function makePc() {
  return {
    setRemoteDescription: vi.fn().mockResolvedValue(undefined),
    createAnswer: vi.fn().mockResolvedValue({ sdp: 'answer-sdp' }),
    setLocalDescription: vi.fn().mockResolvedValue(undefined),
    close: vi.fn(),
    ontrack: null,
    onconnectionstatechange: null,
    connectionState: 'new',
    addTransceiver: vi.fn(),
  }
}

let mockPc

beforeEach(() => {
  mockPc = makePc()
  vi.stubGlobal('RTCPeerConnection', vi.fn(() => mockPc))
  heyGenStart.mockResolvedValue(undefined)
  stopHeyGenSession.mockResolvedValue(undefined)
})

afterEach(() => {
  vi.unstubAllGlobals()
  vi.clearAllMocks()
})

describe('HeyGenStreamPlayer', () => {
  it('renders null when sessionId is null', () => {
    const { container } = render(
      <HeyGenStreamPlayer sessionId={null} sdpOffer={null} onReady={vi.fn()} onError={vi.fn()} />
    )
    expect(container.firstChild).toBeNull()
  })

  it('renders null when sessionId is undefined', () => {
    const { container } = render(
      <HeyGenStreamPlayer onReady={vi.fn()} onError={vi.fn()} />
    )
    expect(container.firstChild).toBeNull()
  })

  it('calls heyGenStart after SDP handshake completes', async () => {
    await act(async () => {
      render(
        <HeyGenStreamPlayer
          sessionId="interview-abc"
          sdpOffer={"v=0\r\noffer-sdp"}
          onReady={vi.fn()}
          onError={vi.fn()}
        />
      )
    })

    expect(mockPc.setRemoteDescription).toHaveBeenCalledWith({
      type: 'offer',
      sdp: 'v=0\r\noffer-sdp',
    })
    expect(mockPc.createAnswer).toHaveBeenCalled()
    expect(mockPc.setLocalDescription).toHaveBeenCalled()
    expect(heyGenStart).toHaveBeenCalledWith('interview-abc', 'answer-sdp')
  })

  it('calls onError when RTCPeerConnection constructor throws', async () => {
    vi.stubGlobal('RTCPeerConnection', vi.fn(() => { throw new Error('WebRTC unavailable') }))
    const onError = vi.fn()

    await act(async () => {
      render(
        <HeyGenStreamPlayer
          sessionId="interview-abc"
          sdpOffer={"v=0\r\noffer-sdp"}
          onReady={vi.fn()}
          onError={onError}
        />
      )
    })

    expect(onError).toHaveBeenCalled()
  })

  it('calls stopHeyGenSession and pc.close() on unmount', async () => {
    let unmount
    await act(async () => {
      const result = render(
        <HeyGenStreamPlayer
          sessionId="interview-abc"
          sdpOffer={"v=0\r\noffer-sdp"}
          onReady={vi.fn()}
          onError={vi.fn()}
        />
      )
      unmount = result.unmount
    })

    await act(async () => { unmount() })

    expect(mockPc.close).toHaveBeenCalled()
    expect(stopHeyGenSession).toHaveBeenCalledWith('interview-abc')
  })

  it('does not call onError via onconnectionstatechange after unmount', async () => {
    const onError = vi.fn()
    let unmount

    await act(async () => {
      const result = render(
        <HeyGenStreamPlayer
          sessionId="interview-abc"
          sdpOffer={"v=0\r\noffer-sdp"}
          onReady={vi.fn()}
          onError={onError}
        />
      )
      unmount = result.unmount
    })

    await act(async () => { unmount() })

    // Simulate the state-change event that pc.close() may trigger
    mockPc.connectionState = 'failed'
    act(() => { mockPc.onconnectionstatechange?.() })

    expect(onError).not.toHaveBeenCalled()
  })
})
