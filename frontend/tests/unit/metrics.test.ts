import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { reconnectDelay, useMetricsStore } from '@/stores/metrics'
import type { MetricsSnapshot } from '@/types/api'

class MockWebSocket {
  static readonly CONNECTING = 0
  static readonly OPEN = 1
  static readonly CLOSING = 2
  static readonly CLOSED = 3
  static instances: MockWebSocket[] = []
  readyState = MockWebSocket.CONNECTING
  onopen: (() => void) | null = null
  onmessage: ((event: MessageEvent<string>) => void) | null = null
  onerror: (() => void) | null = null
  onclose: ((event: CloseEvent) => void) | null = null

  constructor(public readonly url: string) {
    MockWebSocket.instances.push(this)
  }

  open(): void {
    this.readyState = MockWebSocket.OPEN
    this.onopen?.()
  }

  serverClose(code = 1006): void {
    this.readyState = MockWebSocket.CLOSED
    this.onclose?.(new CloseEvent('close', { code }))
  }

  close(code = 1000): void {
    this.readyState = MockWebSocket.CLOSED
    this.onclose?.(new CloseEvent('close', { code }))
  }
}

function snapshot(sequence: number): MetricsSnapshot {
  return {
    timestamp: `2026-08-11T00:00:0${sequence}Z`,
    sequence,
    cpu: {
      usage_percent: 10,
      per_core_percent: [10],
      logical_cores: 1,
      physical_cores: 1,
      load_1m: 0.1,
      load_5m: 0.1,
      load_15m: 0.1,
      frequency_mhz: null,
      temperature: { supported: false, celsius: null },
    },
    memory: {
      total: 1024,
      used: 512,
      available: 512,
      cached: 128,
      percent: 50,
      swap_total: 0,
      swap_used: 0,
      swap_free: 0,
      swap_percent: 0,
    },
    disks: [],
    disk_io: null,
    network: { primary_interface: 'ens33', interfaces: [] },
    processes: { total: 1, states: { running: 1 } },
    collection_errors: {},
  }
}

describe('metrics store', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
    MockWebSocket.instances = []
    vi.useFakeTimers()
    vi.stubGlobal('WebSocket', MockWebSocket)
  })

  afterEach(() => {
    useMetricsStore().disconnect()
    vi.useRealTimers()
  })

  it('uses capped exponential reconnect delays', () => {
    expect(reconnectDelay(0)).toBe(1_000)
    expect(reconnectDelay(4)).toBe(16_000)
    expect(reconnectDelay(10)).toBe(30_000)
  })

  it('rejects out-of-order snapshots', () => {
    const store = useMetricsStore()
    store.acceptSnapshot(snapshot(2))
    store.acceptSnapshot(snapshot(1))
    expect(store.current?.sequence).toBe(2)
    expect(store.realtime).toHaveLength(1)
  })

  it('automatically reconnects after an abnormal close', async () => {
    const store = useMetricsStore()
    store.connect()
    expect(store.connectionState).toBe('connecting')
    MockWebSocket.instances[0]?.open()
    expect(store.connectionState).toBe('connected')

    MockWebSocket.instances[0]?.serverClose()
    expect(store.connectionState).toBe('reconnecting')
    expect(store.reconnectAttempt).toBe(1)

    await vi.advanceTimersByTimeAsync(999)
    expect(MockWebSocket.instances).toHaveLength(1)
    await vi.advanceTimersByTimeAsync(1)
    expect(MockWebSocket.instances).toHaveLength(2)
  })
})
