import { describe, expect, it } from 'vitest'
import { normalizeMetricsResponse, normalizeNetworkResponse } from '@/services/normalize'

describe('API response normalization', () => {
  it('accepts the dashboard metrics DTO and extracts aggregate disk I/O', () => {
    const result = normalizeMetricsResponse({
      timestamp: '2026-08-11T08:00:00Z',
      sequence: 7,
      cpu: {
        usage_percent: 12,
        per_core_percent: [12],
        logical_cores: 1,
        physical_cores: 1,
        load_1m: null,
        load_5m: null,
        load_15m: null,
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
      disks: [
        {
          device: '/dev/sda2',
          mountpoint: '/',
          fstype: 'ext4',
          total: 1024,
          used: 256,
          free: 768,
          percent: 25,
          read_bps: null,
          write_bps: null,
          read_bytes: 4096,
          write_bytes: 2048,
        },
      ],
      network: { primary_interface: 'ens33', interfaces: [] },
      processes: { total: 1, states: { sleeping: 1 } },
      collection_errors: {},
    })

    expect(result.sequence).toBe(7)
    expect(result.cpu.load_1m).toBeNull()
    expect(result.disk_io).toEqual({
      read_bps: null,
      write_bps: null,
      read_bytes: 4096,
      write_bytes: 2048,
    })
  })

  it('preserves null first-sample network rates instead of converting them to zero', () => {
    const result = normalizeNetworkResponse({
      primary_interface: 'ens33',
      interfaces: [
        {
          name: 'ens33',
          is_up: true,
          ipv4: ['192.168.100.130/24'],
          ipv6: [],
          mac: '00:0c:29:02:88:11',
          rx_bps: null,
          tx_bps: null,
          rx_bytes: 100,
          tx_bytes: 80,
        },
      ],
    })
    expect(result.interfaces[0]?.rx_bps).toBeNull()
    expect(result.interfaces[0]?.tx_bps).toBeNull()
  })
})
