import { defineStore } from 'pinia'
import { ApiError, api } from '@/services/api'
import {
  normalizeHistory,
  normalizeMetricsResponse,
  type RawHistoryResponse,
  type RawMetricsCurrent,
} from '@/services/normalize'
import type {
  ConnectionState,
  HistoryPoint,
  HistoryRange,
  LoadState,
  MetricsSnapshot,
} from '@/types/api'

const MAX_REALTIME_POINTS = 900
const MAX_RECONNECT_DELAY_MS = 30_000

export function reconnectDelay(attempt: number): number {
  return Math.min(1_000 * 2 ** Math.max(0, attempt), MAX_RECONNECT_DELAY_MS)
}

function websocketUrl(): string {
  const configured = import.meta.env.VITE_WS_PATH || '/api/v1/ws/metrics'
  if (/^wss?:\/\//.test(configured)) return configured
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
  const path = configured.startsWith('/') ? configured : `/${configured}`
  return `${protocol}//${window.location.host}${path}`
}

interface MetricsState {
  current: MetricsSnapshot | null
  realtime: MetricsSnapshot[]
  history: HistoryPoint[]
  historyRange: HistoryRange
  currentState: LoadState
  historyState: LoadState
  connectionState: ConnectionState
  error: string | null
  historyError: string | null
  reconnectAttempt: number
  lastUpdated: string | null
}

let socket: WebSocket | null = null
let reconnectTimer: ReturnType<typeof setTimeout> | null = null
let intentionallyClosed = false

export const useMetricsStore = defineStore('metrics', {
  state: (): MetricsState => ({
    current: null,
    realtime: [],
    history: [],
    historyRange: '1h',
    currentState: 'idle',
    historyState: 'idle',
    connectionState: 'idle',
    error: null,
    historyError: null,
    reconnectAttempt: 0,
    lastUpdated: null,
  }),
  actions: {
    acceptSnapshot(snapshot: MetricsSnapshot): void {
      if (this.current && snapshot.sequence < this.current.sequence) return
      this.current = snapshot
      this.currentState = 'ready'
      this.error = null
      this.lastUpdated = snapshot.timestamp
      const previous = this.realtime.at(-1)
      if (!previous || previous.sequence !== snapshot.sequence) {
        this.realtime.push(snapshot)
        if (this.realtime.length > MAX_REALTIME_POINTS) this.realtime.shift()
      }
    },
    async fetchCurrent(): Promise<void> {
      if (!this.current) this.currentState = 'loading'
      try {
        const response = await api.get<RawMetricsCurrent | MetricsSnapshot>('/metrics/current')
        this.acceptSnapshot(normalizeMetricsResponse(response))
      } catch (error) {
        this.currentState = error instanceof ApiError && error.status === 403 ? 'forbidden' : 'error'
        this.error = error instanceof Error ? error.message : '指标采集失败'
      }
    },
    async fetchHistory(range?: HistoryRange): Promise<void> {
      const selectedRange = range ?? this.historyRange
      this.historyRange = selectedRange
      this.historyState = 'loading'
      this.historyError = null
      try {
        const response = await api.get<RawHistoryResponse>(`/metrics/history?range=${selectedRange}`)
        this.history = normalizeHistory(response)
        this.historyState = this.history.length ? 'ready' : 'empty'
      } catch (error) {
        this.historyState = error instanceof ApiError && error.status === 403 ? 'forbidden' : 'error'
        this.historyError = error instanceof Error ? error.message : '历史数据加载失败'
      }
    },
    connect(): void {
      if (socket?.readyState === WebSocket.OPEN || socket?.readyState === WebSocket.CONNECTING) return
      intentionallyClosed = false
      if (reconnectTimer) {
        clearTimeout(reconnectTimer)
        reconnectTimer = null
      }
      this.connectionState = this.reconnectAttempt ? 'reconnecting' : 'connecting'
      const client = new WebSocket(websocketUrl())
      socket = client
      client.onopen = () => {
        if (socket !== client) return
        this.connectionState = 'connected'
        this.reconnectAttempt = 0
        this.error = null
      }
      client.onmessage = (event: MessageEvent<string>) => {
        if (socket !== client) return
        try {
          const message = JSON.parse(event.data) as Record<string, unknown>
          if (message.type === 'error') {
            this.error = typeof message.message === 'string' ? message.message : '实时采集失败'
            if (typeof message.code === 'string' && ['unauthorized', 'session_expired'].includes(message.code)) {
              this.connectionState = 'forbidden'
            } else if (message.code === 'collection_failed') {
              this.currentState = 'error'
            }
            return
          }
          const payload = message.type === 'metrics' ? message.data : message
          this.acceptSnapshot(normalizeMetricsResponse(payload))
        } catch {
          this.error = '收到无法解析的实时指标消息'
          this.connectionState = 'error'
        }
      }
      client.onerror = () => {
        if (socket !== client) return
        if (this.connectionState !== 'forbidden') this.error = '实时连接发生错误'
      }
      client.onclose = (event) => {
        if (socket !== client) return
        socket = null
        if (intentionallyClosed) {
          this.connectionState = 'idle'
          return
        }
        if (event.code === 1008 || event.code === 4401 || this.connectionState === 'forbidden') {
          this.connectionState = 'forbidden'
          this.error = '实时连接无权限，请重新登录'
          return
        }
        this.connectionState = 'disconnected'
        this.scheduleReconnect()
      }
    },
    scheduleReconnect(): void {
      if (intentionallyClosed || reconnectTimer) return
      const delay = reconnectDelay(this.reconnectAttempt)
      this.reconnectAttempt += 1
      this.connectionState = 'reconnecting'
      reconnectTimer = setTimeout(() => {
        reconnectTimer = null
        this.connect()
      }, delay)
    },
    reconnectNow(): void {
      if (reconnectTimer) clearTimeout(reconnectTimer)
      reconnectTimer = null
      this.reconnectAttempt = 0
      if (socket) {
        socket.onclose = null
        socket.close()
      }
      socket = null
      intentionallyClosed = false
      this.connect()
    },
    disconnect(): void {
      intentionallyClosed = true
      if (reconnectTimer) clearTimeout(reconnectTimer)
      reconnectTimer = null
      if (socket) {
        socket.onclose = null
        socket.close(1000, 'client disconnect')
      }
      socket = null
      this.connectionState = 'idle'
      this.reconnectAttempt = 0
    },
  },
})
