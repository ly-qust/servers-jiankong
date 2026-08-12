import { describe, expect, it } from 'vitest'
import {
  formatBytes,
  formatDateTime,
  formatDuration,
  formatRate,
  utilizationTone,
} from '@/utils/format'

describe('format helpers', () => {
  it('formats binary byte units without losing zero', () => {
    expect(formatBytes(0)).toBe('0 B')
    expect(formatBytes(1536)).toBe('1.5 KiB')
    expect(formatBytes(2 * 1024 ** 3)).toBe('2.0 GiB')
  })

  it('keeps first rate sample explicit', () => {
    expect(formatRate(null)).toBe('等待采样')
    expect(formatRate(1024)).toBe('1.0 KiB/s')
  })

  it('formats UTC timestamps in Asia/Shanghai', () => {
    expect(formatDateTime('2026-08-11T00:00:00Z')).toContain('08:00:00')
  })

  it('formats duration and utilization tone boundaries', () => {
    expect(formatDuration(90_061)).toBe('1 天 1 小时')
    expect(utilizationTone(74.9)).toBe('normal')
    expect(utilizationTone(75)).toBe('warning')
    expect(utilizationTone(90)).toBe('critical')
  })
})
