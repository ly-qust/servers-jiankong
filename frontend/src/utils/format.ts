import type { AlertMetric } from '@/types/api'

const SHANGHAI_TIMEZONE = 'Asia/Shanghai'

export function clampPercent(value: number): number {
  return Math.min(100, Math.max(0, Number.isFinite(value) ? value : 0))
}

export function formatPercent(value: number | null | undefined, digits = 1): string {
  return value == null || !Number.isFinite(value) ? '--' : `${value.toFixed(digits)}%`
}

export function formatBytes(value: number | null | undefined, digits = 1): string {
  if (value == null || !Number.isFinite(value)) return '--'
  const absolute = Math.abs(value)
  const units = ['B', 'KiB', 'MiB', 'GiB', 'TiB', 'PiB']
  let index = 0
  let scaled = absolute
  while (scaled >= 1024 && index < units.length - 1) {
    scaled /= 1024
    index += 1
  }
  const precision = scaled >= 100 || index === 0 ? 0 : digits
  return `${value < 0 ? '-' : ''}${scaled.toFixed(precision)} ${units[index]}`
}

export function formatRate(value: number | null | undefined): string {
  return value == null ? '等待采样' : `${formatBytes(value)}/s`
}

export function formatFrequency(value: number | null | undefined): string {
  if (value == null || !Number.isFinite(value)) return '--'
  return value >= 1000 ? `${(value / 1000).toFixed(2)} GHz` : `${value.toFixed(0)} MHz`
}

export function formatNumber(value: number | null | undefined, digits = 2): string {
  return value == null || !Number.isFinite(value) ? '--' : value.toFixed(digits)
}

function parseUtc(value: string): Date {
  const hasOffset = /(?:Z|[+-]\d{2}:?\d{2})$/i.test(value)
  return new Date(hasOffset ? value : `${value}Z`)
}

export function formatDateTime(value: string | null | undefined, includeSeconds = true): string {
  if (!value) return '--'
  const date = parseUtc(value)
  if (Number.isNaN(date.getTime())) return '--'
  return new Intl.DateTimeFormat('zh-CN', {
    timeZone: SHANGHAI_TIMEZONE,
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: includeSeconds ? '2-digit' : undefined,
    hour12: false,
  }).format(date)
}

export function formatTime(value: string | null | undefined): string {
  if (!value) return '--'
  const date = parseUtc(value)
  if (Number.isNaN(date.getTime())) return '--'
  return new Intl.DateTimeFormat('zh-CN', {
    timeZone: SHANGHAI_TIMEZONE,
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false,
  }).format(date)
}

export function formatDuration(totalSeconds: number | null | undefined): string {
  if (totalSeconds == null || totalSeconds < 0 || !Number.isFinite(totalSeconds)) return '--'
  const days = Math.floor(totalSeconds / 86_400)
  const hours = Math.floor((totalSeconds % 86_400) / 3_600)
  const minutes = Math.floor((totalSeconds % 3_600) / 60)
  if (days) return `${days} 天 ${hours} 小时`
  if (hours) return `${hours} 小时 ${minutes} 分钟`
  return `${minutes} 分钟`
}

export function utilizationTone(value: number): 'normal' | 'warning' | 'critical' {
  if (value >= 90) return 'critical'
  if (value >= 75) return 'warning'
  return 'normal'
}

export const alertMetricLabels: Record<AlertMetric, string> = {
  cpu_percent: 'CPU 使用率',
  memory_percent: '内存使用率',
  disk_percent: '磁盘使用率',
  load_per_cpu: '每核心 1 分钟负载',
}

export const processStatusLabels: Record<string, string> = {
  running: '运行',
  sleeping: '休眠',
  disk_sleep: '磁盘等待',
  stopped: '停止',
  tracing_stop: '跟踪停止',
  zombie: '僵尸',
  dead: '已结束',
  wake_kill: '唤醒终止',
  waking: '唤醒',
  idle: '空闲',
  locked: '锁定',
  waiting: '等待',
}

export function processStatusLabel(status: string): string {
  return processStatusLabels[status] || status || '未知'
}
