import type {
  HistoryPoint,
  HistoryRange,
  MetricsSnapshot,
  NetworkMetrics,
  ProcessResponse,
} from '@/types/api'

interface RawCollectorStatus {
  sequence: number
}

interface RawCpuMetrics {
  usage_percent: number
  per_core_percent: number[]
  logical_cores: number
  physical_cores: number | null
  load: { one: number | null; five: number | null; fifteen: number | null }
  frequency: { current_mhz: number | null }
  temperature: { supported: boolean; current_celsius: number | null }
}

interface RawMemoryMetrics {
  total_bytes: number
  used_bytes: number
  available_bytes: number
  cached_bytes: number
  usage_percent: number
  swap_total_bytes: number
  swap_used_bytes: number
  swap_free_bytes: number
  swap_percent: number
}

interface RawDiskMetrics {
  filesystems: Array<{
    device: string
    mountpoint: string
    filesystem: string
    total_bytes: number
    used_bytes: number
    free_bytes: number
    usage_percent: number
  }>
  io: {
    read_bytes: number
    write_bytes: number
    read_rate_bytes_per_second: number | null
    write_rate_bytes_per_second: number | null
  } | null
}

interface RawNetworkInterface {
  name: string
  is_up: boolean
  ipv4: string[]
  ipv6: string[]
  mac: string | null
  bytes_sent: number | null
  bytes_received: number | null
  upload_rate_bytes_per_second: number | null
  download_rate_bytes_per_second: number | null
}

export interface RawNetworkMetrics {
  primary_interface: string
  interfaces: RawNetworkInterface[]
}

interface RawProcessSummary {
  total: number
  status_counts: Record<string, number>
}

export interface RawMetricsCurrent {
  collected_at: string | null
  collector: RawCollectorStatus
  cpu: RawCpuMetrics | null
  memory: RawMemoryMetrics | null
  disks: RawDiskMetrics | null
  network: RawNetworkMetrics | null
  processes: RawProcessSummary | null
  collection_errors: Record<string, string>
}

interface RawHistoryPoint {
  collected_at: string
  cpu_percent: number | null
  memory_percent: number | null
  swap_percent: number | null
  disk_percent: number | null
  load_1: number | null
  network_upload_rate: number | null
  network_download_rate: number | null
  disk_read_rate: number | null
  disk_write_rate: number | null
}

export interface RawHistoryResponse {
  range: HistoryRange
  points: RawHistoryPoint[]
}

export interface RawProcessResponse {
  summary: RawProcessSummary
  page: number
  page_size: number
  total: number
  pages: number
  items: Array<{
    pid: number
    name: string
    username: string | null
    status: string
    cpu_percent: number | null
    memory_percent: number | null
    memory_rss_bytes: number | null
    create_time: string | null
  }>
}

export function normalizeNetwork(raw: RawNetworkMetrics): NetworkMetrics {
  return {
    primary_interface: raw.primary_interface,
    interfaces: raw.interfaces.map((item) => ({
      name: item.name,
      is_up: item.is_up,
      ipv4: item.ipv4,
      ipv6: item.ipv6,
      mac: item.mac,
      rx_bps: item.download_rate_bytes_per_second,
      tx_bps: item.upload_rate_bytes_per_second,
      rx_bytes: item.bytes_received,
      tx_bytes: item.bytes_sent,
    })),
  }
}

export function normalizeNetworkResponse(raw: RawNetworkMetrics | NetworkMetrics): NetworkMetrics {
  const first = raw.interfaces[0] as (RawNetworkInterface & { rx_bps?: number | null }) | undefined
  if (!first || 'rx_bps' in first) return raw as NetworkMetrics
  return normalizeNetwork(raw as RawNetworkMetrics)
}

export function normalizeMetrics(raw: RawMetricsCurrent): MetricsSnapshot {
  const missing: string[] = []
  if (!raw.collected_at) missing.push('时间戳')
  if (!raw.cpu) missing.push('CPU')
  if (!raw.memory) missing.push('内存')
  if (!raw.disks) missing.push('磁盘')
  if (!raw.network) missing.push('网络')
  if (!raw.processes) missing.push('进程')
  if (missing.length) {
    const details = Object.values(raw.collection_errors || {}).join('；')
    throw new Error(`采集数据不完整：${missing.join('、')}${details ? `（${details}）` : ''}`)
  }

  const cpu = raw.cpu!
  const memory = raw.memory!
  const disks = raw.disks!
  const processes = raw.processes!
  return {
    timestamp: raw.collected_at!,
    sequence: raw.collector.sequence,
    cpu: {
      usage_percent: cpu.usage_percent,
      per_core_percent: cpu.per_core_percent,
      logical_cores: cpu.logical_cores,
      physical_cores: cpu.physical_cores,
      load_1m: cpu.load.one,
      load_5m: cpu.load.five,
      load_15m: cpu.load.fifteen,
      frequency_mhz: cpu.frequency.current_mhz,
      temperature: {
        supported: cpu.temperature.supported,
        celsius: cpu.temperature.current_celsius,
      },
    },
    memory: {
      total: memory.total_bytes,
      used: memory.used_bytes,
      available: memory.available_bytes,
      cached: memory.cached_bytes,
      percent: memory.usage_percent,
      swap_total: memory.swap_total_bytes,
      swap_used: memory.swap_used_bytes,
      swap_free: memory.swap_free_bytes,
      swap_percent: memory.swap_percent,
    },
    disks: disks.filesystems.map((item) => ({
      device: item.device,
      mountpoint: item.mountpoint,
      fstype: item.filesystem,
      total: item.total_bytes,
      used: item.used_bytes,
      free: item.free_bytes,
      percent: item.usage_percent,
    })),
    disk_io: disks.io
      ? {
          read_bps: disks.io.read_rate_bytes_per_second,
          write_bps: disks.io.write_rate_bytes_per_second,
          read_bytes: disks.io.read_bytes,
          write_bytes: disks.io.write_bytes,
        }
      : null,
    network: normalizeNetwork(raw.network!),
    processes: { total: processes.total, states: processes.status_counts },
    collection_errors: raw.collection_errors || {},
  }
}

export function normalizeHistory(raw: RawHistoryResponse): HistoryPoint[] {
  return raw.points.map((point) => ({
    timestamp: point.collected_at,
    cpu_percent: point.cpu_percent,
    memory_percent: point.memory_percent,
    swap_percent: point.swap_percent,
    disk_percent: point.disk_percent,
    load_1m: point.load_1,
    network_rx_bps: point.network_download_rate,
    network_tx_bps: point.network_upload_rate,
    disk_read_bps: point.disk_read_rate,
    disk_write_bps: point.disk_write_rate,
  }))
}

export function normalizeProcesses(raw: RawProcessResponse): ProcessResponse {
  return {
    page: raw.page,
    page_size: raw.page_size,
    total: raw.total,
    pages: raw.pages,
    state_counts: raw.summary.status_counts,
    items: raw.items.map((item) => ({
      ...item,
      memory_rss: item.memory_rss_bytes,
    })),
  }
}

export function isNormalizedMetrics(value: unknown): value is MetricsSnapshot {
  return Boolean(
    value &&
      typeof value === 'object' &&
      typeof (value as { timestamp?: unknown }).timestamp === 'string' &&
      typeof (value as { sequence?: unknown }).sequence === 'number',
  )
}

export function normalizeMetricsResponse(value: unknown): MetricsSnapshot {
  if (!isNormalizedMetrics(value)) return normalizeMetrics(value as RawMetricsCurrent)

  const response = value as MetricsSnapshot & {
    disk_io?: MetricsSnapshot['disk_io']
    processes: MetricsSnapshot['processes'] & { status_counts?: Record<string, number> }
    collection_errors?: Record<string, string>
  }
  const legacyDisks = response.disks as Array<MetricsSnapshot['disks'][number] & {
    read_bps?: number | null
    write_bps?: number | null
    read_bytes?: number | null
    write_bytes?: number | null
  }>
  const ioDisk = legacyDisks.find(
    (item) => item.read_bytes != null || item.write_bytes != null,
  )
  return {
    ...response,
    disk_io:
      response.disk_io ??
      (ioDisk
        ? {
            read_bps: ioDisk.read_bps ?? null,
            write_bps: ioDisk.write_bps ?? null,
            read_bytes: ioDisk.read_bytes ?? null,
            write_bytes: ioDisk.write_bytes ?? null,
          }
        : null),
    processes: {
      total: response.processes.total,
      states: response.processes.states ?? response.processes.status_counts ?? {},
    },
    collection_errors: response.collection_errors ?? {},
  }
}
