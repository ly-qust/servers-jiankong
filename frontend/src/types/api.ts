export type LoadState = 'idle' | 'loading' | 'ready' | 'empty' | 'forbidden' | 'error'
export type ConnectionState =
  | 'idle'
  | 'connecting'
  | 'connected'
  | 'disconnected'
  | 'reconnecting'
  | 'forbidden'
  | 'error'

export interface User {
  id: number
  username: string
  is_active: boolean
  session_expires_at?: string
}

export interface LoginResponse {
  user: User
  expires_at: string
  csrf_token: string
}

export interface SystemSummary {
  hostname: string
  operating_system: string
  os_version: string
  kernel: string
  architecture: string
  boot_time: string
  uptime_seconds: number
  current_time: string
  timezone: string
  online: boolean
}

export interface CpuTemperature {
  supported: boolean
  celsius: number | null
}

export interface CpuMetrics {
  usage_percent: number
  per_core_percent: number[]
  logical_cores: number
  physical_cores: number | null
  load_1m: number | null
  load_5m: number | null
  load_15m: number | null
  frequency_mhz: number | null
  temperature: CpuTemperature
}

export interface MemoryMetrics {
  total: number
  used: number
  available: number
  cached: number
  percent: number
  swap_total: number
  swap_used: number
  swap_free: number
  swap_percent: number
}

export interface DiskMetrics {
  device: string
  mountpoint: string
  fstype: string
  total: number
  used: number
  free: number
  percent: number
}

export interface DiskIoMetrics {
  read_bps: number | null
  write_bps: number | null
  read_bytes: number | null
  write_bytes: number | null
}

export interface NetworkInterface {
  name: string
  is_up: boolean
  ipv4: string[]
  ipv6: string[]
  mac: string | null
  rx_bps: number | null
  tx_bps: number | null
  rx_bytes: number | null
  tx_bytes: number | null
}

export interface NetworkMetrics {
  primary_interface: string
  interfaces: NetworkInterface[]
}

export interface ProcessSummary {
  total: number
  states: Record<string, number>
}

export interface MetricsSnapshot {
  timestamp: string
  sequence: number
  cpu: CpuMetrics
  memory: MemoryMetrics
  disks: DiskMetrics[]
  disk_io: DiskIoMetrics | null
  network: NetworkMetrics
  processes: ProcessSummary
  collection_errors: Record<string, string>
}

export interface HistoryPoint {
  timestamp: string
  cpu_percent: number | null
  memory_percent: number | null
  swap_percent: number | null
  disk_percent: number | null
  load_1m: number | null
  network_rx_bps: number | null
  network_tx_bps: number | null
  disk_read_bps: number | null
  disk_write_bps: number | null
}

export type HistoryRange = '1h' | '6h' | '24h' | '7d'

export interface HistoryResponse {
  range: HistoryRange
  start: string
  end: string
  points: HistoryPoint[]
}

export interface NetworkInterfacesResponse extends NetworkMetrics {}

export interface ProcessItem {
  pid: number
  name: string
  username: string | null
  status: string
  cpu_percent: number | null
  memory_percent: number | null
  memory_rss: number | null
  create_time: string | null
}

export type ProcessSort = 'cpu_percent' | 'memory_percent' | 'pid' | 'name'
export type SortOrder = 'asc' | 'desc'

export interface ProcessResponse {
  items: ProcessItem[]
  total: number
  page: number
  page_size: number
  pages: number
  state_counts: Record<string, number>
}

export type AlertMetric = 'cpu_percent' | 'memory_percent' | 'disk_percent' | 'load_per_cpu'

export interface AlertRule {
  id: number
  metric: AlertMetric
  name: string
  comparison: string
  threshold: number
  enabled: boolean
  consecutive_samples: number
  severity: 'warning' | 'critical'
  created_at: string
  updated_at: string
}

export interface AlertRulesResponse {
  rules: AlertRule[]
}

export interface AlertRuleUpdate {
  id: number
  threshold: number
  enabled: boolean
  severity: 'warning' | 'critical'
}

export interface AlertEvent {
  id: number
  rule_id: number
  metric: AlertMetric
  rule_name: string
  event_type: 'triggered' | 'recovered'
  severity: 'warning' | 'critical' | string
  threshold: number
  value: number
  occurred_at: string
  message: string
}

export interface AlertEventsResponse {
  items: AlertEvent[]
  total: number
  page: number
  page_size: number
  pages: number
}

export interface SystemSettings {
  environment: string
  primary_interface: string
  timezone: string
  sample_interval_seconds: number
  persist_interval_seconds: number
  retention_days: number
  database_url_redacted: string
  collector_enabled: boolean
  session_expire_minutes?: number
}

export interface HealthResponse {
  status: 'ok' | 'degraded'
  app: string
  version: string
  current_time: string
  collector_running: boolean
}

export type WsMessage =
  | { type: 'metrics'; data: MetricsSnapshot }
  | { type: 'error'; code: string; message: string }
