<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import {
  Activity,
  Boxes,
  Clock3,
  Cpu,
  HardDrive,
  MemoryStick,
  Network,
  RefreshCw,
  Server,
  Thermometer,
} from '@lucide/vue'
import AsyncState from '@/components/AsyncState.vue'
import MetricCard from '@/components/MetricCard.vue'
import PageHeader from '@/components/PageHeader.vue'
import StatusPill from '@/components/StatusPill.vue'
import TimeSeriesChart, { type ChartSeries } from '@/components/TimeSeriesChart.vue'
import { ApiError, api } from '@/services/api'
import { useMetricsStore } from '@/stores/metrics'
import type { LoadState, SystemSummary } from '@/types/api'
import {
  formatBytes,
  formatDateTime,
  formatDuration,
  formatFrequency,
  formatNumber,
  formatPercent,
  formatRate,
  utilizationTone,
} from '@/utils/format'

const metrics = useMetricsStore()
const summary = ref<SystemSummary | null>(null)
const summaryState = ref<LoadState>('idle')
const summaryError = ref<string | null>(null)

const snapshot = computed(() => metrics.current)
const primaryInterface = computed(() => {
  const network = snapshot.value?.network
  return network?.interfaces.find((item) => item.name === network.primary_interface) || null
})
const busiestDisk = computed(() =>
  [...(snapshot.value?.disks || [])].sort((a, b) => b.percent - a.percent)[0],
)
const viewState = computed<LoadState>(() => {
  if (summaryState.value === 'loading' || metrics.currentState === 'loading') return 'loading'
  if (summaryState.value === 'forbidden' || metrics.currentState === 'forbidden') return 'forbidden'
  if (summaryState.value === 'error' || metrics.currentState === 'error') return 'error'
  return summary.value && snapshot.value ? 'ready' : 'empty'
})
const chartSeries = computed<ChartSeries[]>(() => [
  {
    name: 'CPU',
    color: '#35b88f',
    data: metrics.realtime.map((item) => [item.timestamp, item.cpu.usage_percent]),
  },
  {
    name: '内存',
    color: '#e6a23c',
    data: metrics.realtime.map((item) => [item.timestamp, item.memory.percent]),
  },
])

async function load(): Promise<void> {
  summaryState.value = 'loading'
  summaryError.value = null
  const [, summaryResult] = await Promise.allSettled([
    metrics.fetchCurrent(),
    api.get<SystemSummary>('/system/summary'),
  ])
  if (summaryResult.status === 'fulfilled') {
    summary.value = summaryResult.value
    summaryState.value = 'ready'
  } else {
    const error = summaryResult.reason as unknown
    summaryState.value = error instanceof ApiError && error.status === 403 ? 'forbidden' : 'error'
    summaryError.value = error instanceof Error ? error.message : '系统信息加载失败'
  }
}

onMounted(load)
</script>

<template>
  <PageHeader title="系统总览" description="主机状态与关键资源概况">
    <template #actions>
      <el-tooltip content="刷新" placement="top">
        <el-button circle aria-label="刷新总览" @click="load"><RefreshCw :size="15" /></el-button>
      </el-tooltip>
    </template>
  </PageHeader>

  <AsyncState :state="viewState" :message="summaryError || metrics.error" @retry="load">
    <template v-if="snapshot && summary">
      <el-alert
        v-if="Object.keys(snapshot.collection_errors).length"
        class="collection-alert"
        type="warning"
        :closable="false"
        show-icon
        :title="`部分采集项失败：${Object.keys(snapshot.collection_errors).join('、')}`"
      />
      <div class="metric-grid metric-grid-4">
        <MetricCard
          label="CPU"
          :value="formatPercent(snapshot.cpu.usage_percent)"
          :detail="`${snapshot.cpu.logical_cores} 逻辑核心 · ${formatFrequency(snapshot.cpu.frequency_mhz)}`"
          :progress="snapshot.cpu.usage_percent"
          :tone="utilizationTone(snapshot.cpu.usage_percent)"
        >
          <template #icon><Cpu :size="17" /></template>
        </MetricCard>
        <MetricCard
          label="内存"
          :value="formatPercent(snapshot.memory.percent)"
          :detail="`${formatBytes(snapshot.memory.used)} / ${formatBytes(snapshot.memory.total)}`"
          :progress="snapshot.memory.percent"
          :tone="utilizationTone(snapshot.memory.percent)"
        >
          <template #icon><MemoryStick :size="17" /></template>
        </MetricCard>
        <MetricCard
          label="磁盘"
          :value="busiestDisk ? formatPercent(busiestDisk.percent) : '--'"
          :detail="busiestDisk ? `${busiestDisk.mountpoint} · ${formatBytes(busiestDisk.free)} 可用` : '未发现真实文件系统'"
          :progress="busiestDisk?.percent ?? null"
          :tone="busiestDisk ? utilizationTone(busiestDisk.percent) : 'neutral'"
        >
          <template #icon><HardDrive :size="17" /></template>
        </MetricCard>
        <MetricCard
          label="网络"
          :value="primaryInterface?.is_up ? '已连接' : '未连接'"
          :detail="primaryInterface ? `${primaryInterface.name} · ↓ ${formatRate(primaryInterface.rx_bps)}` : '未发现主网卡'"
          :tone="primaryInterface?.is_up ? 'normal' : 'critical'"
        >
          <template #icon><Network :size="17" /></template>
        </MetricCard>
      </div>

      <div class="dashboard-grid dashboard-grid-main">
        <section class="panel">
          <header class="panel-header">
            <div><h2>资源趋势</h2><span>当前会话实时数据</span></div>
            <Activity :size="17" />
          </header>
          <TimeSeriesChart :series="chartSeries" unit="%" :y-max="100" :height="270" />
        </section>

        <section class="panel">
          <header class="panel-header">
            <div><h2>主机信息</h2><span>{{ summary.hostname }}</span></div>
            <StatusPill :label="summary.online ? '在线' : '离线'" :tone="summary.online ? 'normal' : 'critical'" />
          </header>
          <dl class="info-list">
            <div><dt><Server :size="14" />操作系统</dt><dd>{{ summary.operating_system }} {{ summary.os_version }}</dd></div>
            <div><dt>内核</dt><dd>{{ summary.kernel }}</dd></div>
            <div><dt>架构</dt><dd>{{ summary.architecture }}</dd></div>
            <div><dt><Clock3 :size="14" />启动时间</dt><dd>{{ formatDateTime(summary.boot_time) }}</dd></div>
            <div><dt>运行时长</dt><dd>{{ formatDuration(summary.uptime_seconds) }}</dd></div>
            <div><dt>时区</dt><dd>{{ summary.timezone }}</dd></div>
          </dl>
        </section>
      </div>

      <div class="dashboard-grid dashboard-grid-even">
        <section class="panel">
          <header class="panel-header">
            <div><h2>CPU 核心</h2><span>每核心使用率</span></div>
            <span class="panel-value">负载 {{ formatNumber(snapshot.cpu.load_1m) }}</span>
          </header>
          <div class="core-grid">
            <div v-for="(value, index) in snapshot.cpu.per_core_percent" :key="index" class="core-item">
              <span>CPU {{ index }}</span><strong>{{ formatPercent(value, 0) }}</strong>
              <div class="mini-progress"><span :style="{ width: `${Math.min(100, value)}%` }" /></div>
            </div>
          </div>
          <div v-if="!snapshot.cpu.per_core_percent.length" class="inline-empty">暂无核心数据</div>
        </section>

        <section class="panel">
          <header class="panel-header">
            <div><h2>运行状态</h2><span>采集时间 {{ formatDateTime(snapshot.timestamp) }}</span></div>
            <Boxes :size="17" />
          </header>
          <div class="stat-pairs">
            <div><span>进程总数</span><strong>{{ snapshot.processes.total }}</strong></div>
            <div><span>Swap</span><strong>{{ formatPercent(snapshot.memory.swap_percent) }}</strong></div>
            <div><span>1 / 5 / 15 分钟负载</span><strong>{{ formatNumber(snapshot.cpu.load_1m) }} / {{ formatNumber(snapshot.cpu.load_5m) }} / {{ formatNumber(snapshot.cpu.load_15m) }}</strong></div>
            <div>
              <span><Thermometer :size="14" />CPU 温度</span>
              <strong>{{ snapshot.cpu.temperature.supported && snapshot.cpu.temperature.celsius !== null ? `${snapshot.cpu.temperature.celsius.toFixed(1)} °C` : '不支持' }}</strong>
            </div>
          </div>
        </section>
      </div>
    </template>
  </AsyncState>
</template>
