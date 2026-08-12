import { expect, test, type Page, type Route } from '@playwright/test'

const snapshot = {
  timestamp: '2026-08-11T08:00:00Z',
  sequence: 1,
  cpu: {
    usage_percent: 23.4,
    per_core_percent: [18.2, 28.6, 20.1, 26.7],
    logical_cores: 4,
    physical_cores: 2,
    load_1m: 0.42,
    load_5m: 0.37,
    load_15m: 0.31,
    frequency_mhz: 2890,
    temperature: { supported: false, celsius: null },
  },
  memory: {
    total: 8_589_934_592,
    used: 3_435_973_837,
    available: 5_153_960_755,
    cached: 1_073_741_824,
    percent: 40,
    swap_total: 2_147_483_648,
    swap_used: 107_374_182,
    swap_free: 2_040_109_466,
    swap_percent: 5,
  },
  disks: [
    {
      device: '/dev/sda2',
      mountpoint: '/',
      fstype: 'ext4',
      total: 53_687_091_200,
      used: 17_179_869_184,
      free: 36_507_222_016,
      percent: 32,
      read_bps: null,
      write_bps: null,
      read_bytes: 8_589_934_592,
      write_bytes: 4_294_967_296,
    },
  ],
  network: {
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
        rx_bytes: 1_073_741_824,
        tx_bytes: 536_870_912,
      },
    ],
  },
  processes: { total: 143, states: { running: 2, sleeping: 141 } },
}

const backendSnapshot = {
  collected_at: snapshot.timestamp,
  collector: { status: 'running', sequence: snapshot.sequence, last_success_at: snapshot.timestamp, last_error: null },
  system: {
    hostname: 'liyu-VMware-Virtual-Platform',
    operating_system: 'Ubuntu 24.04 LTS',
    os_version: '24.04',
    kernel: '6.8.0-generic',
    architecture: 'x86_64',
    boot_time: '2026-08-10T00:00:00Z',
    uptime_seconds: 115200,
    current_time: snapshot.timestamp,
    timezone: 'Asia/Shanghai',
    online: true,
  },
  cpu: {
    usage_percent: snapshot.cpu.usage_percent,
    per_core_percent: snapshot.cpu.per_core_percent,
    logical_cores: snapshot.cpu.logical_cores,
    physical_cores: snapshot.cpu.physical_cores,
    load: { one: snapshot.cpu.load_1m, five: snapshot.cpu.load_5m, fifteen: snapshot.cpu.load_15m },
    frequency: { supported: true, current_mhz: snapshot.cpu.frequency_mhz, min_mhz: null, max_mhz: null },
    temperature: { supported: false, current_celsius: null, high_celsius: null, sensors: [] },
  },
  memory: {
    total_bytes: snapshot.memory.total,
    used_bytes: snapshot.memory.used,
    available_bytes: snapshot.memory.available,
    cached_bytes: snapshot.memory.cached,
    free_bytes: snapshot.memory.available,
    usage_percent: snapshot.memory.percent,
    swap_total_bytes: snapshot.memory.swap_total,
    swap_used_bytes: snapshot.memory.swap_used,
    swap_free_bytes: snapshot.memory.swap_free,
    swap_percent: snapshot.memory.swap_percent,
  },
  disks: {
    filesystems: snapshot.disks.map((disk) => ({
      device: disk.device,
      mountpoint: disk.mountpoint,
      filesystem: disk.fstype,
      options: 'rw',
      total_bytes: disk.total,
      used_bytes: disk.used,
      free_bytes: disk.free,
      usage_percent: disk.percent,
    })),
    io: { read_bytes: 8_589_934_592, write_bytes: 4_294_967_296, read_count: 100, write_count: 50, read_rate_bytes_per_second: null, write_rate_bytes_per_second: null },
  },
  network: {
    primary_interface: 'ens33',
    primary: null,
    interfaces: snapshot.network.interfaces.map((item) => ({
      name: item.name,
      is_up: item.is_up,
      mtu: 1500,
      speed_mbps: 1000,
      mac: item.mac,
      ipv4: item.ipv4,
      ipv6: item.ipv6,
      bytes_sent: item.tx_bytes,
      bytes_received: item.rx_bytes,
      upload_rate_bytes_per_second: item.tx_bps,
      download_rate_bytes_per_second: item.rx_bps,
    })),
  },
  processes: { total: snapshot.processes.total, status_counts: snapshot.processes.states },
  collection_errors: {},
}

function json(route: Route, body: unknown, status = 200): Promise<void> {
  return route.fulfill({ status, contentType: 'application/json', body: JSON.stringify(body) })
}

async function mockBackend(page: Page): Promise<void> {
  await page.routeWebSocket('**/api/v1/ws/metrics', (ws) => {
    ws.send(JSON.stringify(backendSnapshot))
  })
  await page.route('**/api/v1/**', async (route) => {
    const url = new URL(route.request().url())
    const path = url.pathname
    if (path.endsWith('/auth/me')) return json(route, { detail: { code: 'unauthorized', message: '未登录' } }, 401)
    if (path.endsWith('/auth/login')) {
      return json(route, {
        user: { id: 1, username: 'admin', is_active: true },
        expires_at: '2026-08-11T10:00:00Z',
        csrf_token: 'e2e-csrf-token',
      })
    }
    if (path.endsWith('/system/summary')) {
      return json(route, backendSnapshot.system)
    }
    if (path.endsWith('/metrics/current')) return json(route, backendSnapshot)
    if (path.endsWith('/metrics/history')) return json(route, { range: '1h', from_time: snapshot.timestamp, to_time: snapshot.timestamp, persisted_interval_seconds: 10, points: [] })
    if (path.endsWith('/processes')) {
      return json(route, {
        summary: { total: 1, status_counts: { running: 1 } },
        items: [{ pid: 101, name: 'uvicorn', username: 'monitor', status: 'running', cpu_percent: 1.2, memory_percent: 2.4, memory_rss_bytes: 201326592, create_time: '2026-08-11T00:00:00Z' }],
        total: 1,
        page: 1,
        page_size: 20,
        pages: 1,
        sort_by: 'cpu_percent',
        sort_order: 'desc',
      })
    }
    return json(route, {})
  })
}

test('管理员登录后可查看真实指标并进入进程页', async ({ page }, testInfo) => {
  await mockBackend(page)
  await page.goto('/overview')
  await expect(page).toHaveURL(/\/login/)
  await page.getByPlaceholder('用户名').fill('admin')
  await page.getByPlaceholder('密码').fill('correct-horse-battery-staple')
  await page.getByRole('button', { name: '登录' }).click()

  await expect(page).toHaveURL(/\/overview/)
  await expect(page.getByRole('heading', { name: '系统总览' })).toBeVisible()
  await expect(page.getByText('liyu-VMware-Virtual-Platform')).toBeVisible()
  await expect(page.getByText('23.4%')).toBeVisible()
  if (process.env.PLAYWRIGHT_VISUAL_QA) {
    await page.screenshot({ path: testInfo.outputPath('overview.png'), fullPage: true })
  }

  if (await page.getByRole('button', { name: '打开导航' }).isVisible()) {
    await page.getByRole('button', { name: '打开导航' }).click()
  }
  await page.getByRole('link', { name: '进程' }).click()
  await expect(page.getByRole('heading', { name: '进程' })).toBeVisible()
  await expect(page.getByText('uvicorn')).toBeVisible()

  const hasOverflow = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth)
  expect(hasOverflow).toBe(false)
})
