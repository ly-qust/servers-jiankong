<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  Activity,
  BellRing,
  Gauge,
  HardDrive,
  LayoutDashboard,
  ListTree,
  LogOut,
  Menu,
  Network,
  RefreshCw,
  ServerCog,
  Settings,
  X,
} from '@lucide/vue'
import { ElMessage } from 'element-plus'
import { useAuthStore } from '@/stores/auth'
import { useMetricsStore } from '@/stores/metrics'
import StatusPill from '@/components/StatusPill.vue'
import { formatDateTime } from '@/utils/format'

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const metrics = useMetricsStore()
const drawerOpen = ref(false)
const clock = ref(new Date())
let clockTimer: ReturnType<typeof setInterval> | null = null

const navItems = [
  { path: '/overview', label: '总览', icon: LayoutDashboard },
  { path: '/realtime', label: '实时监控', icon: Activity },
  { path: '/disks', label: '磁盘', icon: HardDrive },
  { path: '/network', label: '网络', icon: Network },
  { path: '/processes', label: '进程', icon: ListTree },
  { path: '/alerts', label: '告警', icon: BellRing },
  { path: '/settings', label: '系统设置', icon: Settings },
]

const connection = computed(() => {
  const states = {
    connected: { label: '实时', tone: 'normal' as const, pulse: true },
    connecting: { label: '连接中', tone: 'warning' as const, pulse: false },
    reconnecting: { label: '重连中', tone: 'warning' as const, pulse: false },
    disconnected: { label: '已断开', tone: 'critical' as const, pulse: false },
    forbidden: { label: '无权限', tone: 'critical' as const, pulse: false },
    error: { label: '连接错误', tone: 'critical' as const, pulse: false },
    idle: { label: '未连接', tone: 'muted' as const, pulse: false },
  }
  return states[metrics.connectionState]
})

const primaryAddress = computed(() => {
  const network = metrics.current?.network
  const primary = network?.interfaces.find((item) => item.name === network.primary_interface)
  return primary?.ipv4[0] || network?.primary_interface || '--'
})

const localClock = computed(() =>
  new Intl.DateTimeFormat('zh-CN', {
    timeZone: 'Asia/Shanghai',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false,
  }).format(clock.value),
)

async function logout(): Promise<void> {
  try {
    metrics.disconnect()
    await auth.logout()
    await router.replace({ name: 'login' })
  } catch {
    ElMessage.error('退出请求失败，本地会话已清除')
    await router.replace({ name: 'login' })
  }
}

onMounted(() => {
  void metrics.fetchCurrent()
  metrics.connect()
  clockTimer = setInterval(() => (clock.value = new Date()), 1_000)
})

onUnmounted(() => {
  metrics.disconnect()
  if (clockTimer) clearInterval(clockTimer)
})

watch(
  () => route.fullPath,
  () => (drawerOpen.value = false),
)
</script>

<template>
  <div class="app-shell">
    <aside class="sidebar" :class="{ open: drawerOpen }">
      <div class="brand">
        <span class="brand-mark"><ServerCog :size="20" /></span>
        <div>
          <strong>服务器监控</strong>
          <small>Linux Console</small>
        </div>
        <el-button class="mobile-close" text circle aria-label="关闭导航" @click="drawerOpen = false">
          <X :size="18" />
        </el-button>
      </div>
      <nav class="sidebar-nav" aria-label="主导航">
        <RouterLink v-for="item in navItems" :key="item.path" :to="item.path" class="nav-item">
          <component :is="item.icon" :size="17" />
          <span>{{ item.label }}</span>
        </RouterLink>
      </nav>
      <div class="sidebar-footer">
        <div class="sidebar-host">
          <Gauge :size="15" />
          <span>{{ primaryAddress }}</span>
        </div>
        <small v-if="metrics.lastUpdated">更新于 {{ formatDateTime(metrics.lastUpdated) }}</small>
        <small v-else>等待首次采样</small>
      </div>
    </aside>
    <button v-if="drawerOpen" class="sidebar-backdrop" aria-label="关闭导航" @click="drawerOpen = false" />

    <div class="app-main">
      <header class="topbar">
        <div class="topbar-left">
          <el-button class="mobile-menu" text circle aria-label="打开导航" @click="drawerOpen = true">
            <Menu :size="19" />
          </el-button>
          <div>
            <strong>{{ route.meta.title }}</strong>
            <span class="topbar-hostname">{{ metrics.current ? primaryAddress : 'Linux 主机' }}</span>
          </div>
        </div>
        <div class="topbar-right">
          <span class="topbar-clock">{{ localClock }}</span>
          <StatusPill :label="connection.label" :tone="connection.tone" :pulse="connection.pulse" />
          <el-tooltip
            v-if="['disconnected', 'reconnecting', 'error'].includes(metrics.connectionState)"
            content="立即重连"
            placement="bottom"
          >
            <el-button
              text
              circle
              aria-label="立即重连"
              @click="metrics.reconnectNow()"
            >
              <RefreshCw :size="16" />
            </el-button>
          </el-tooltip>
          <span class="topbar-user">{{ auth.user?.username }}</span>
          <el-tooltip content="退出登录" placement="bottom">
            <el-button text circle aria-label="退出登录" @click="logout">
              <LogOut :size="16" />
            </el-button>
          </el-tooltip>
        </div>
      </header>

      <div
        v-if="['disconnected', 'reconnecting', 'error', 'forbidden'].includes(metrics.connectionState)"
        class="connection-banner"
        :class="{ critical: metrics.connectionState === 'forbidden' }"
        role="status"
      >
        <RefreshCw v-if="metrics.connectionState === 'reconnecting'" class="spin" :size="14" />
        <span>
          {{ metrics.connectionState === 'reconnecting' ? `实时连接中断，正在第 ${metrics.reconnectAttempt} 次重连` : metrics.error }}
        </span>
      </div>

      <main class="content"><RouterView /></main>
    </div>
  </div>
</template>
