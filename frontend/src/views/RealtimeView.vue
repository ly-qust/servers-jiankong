<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { Activity, Cpu, Download, MemoryStick, RefreshCw, Upload } from '@lucide/vue'
import AsyncState from '@/components/AsyncState.vue'
import MetricCard from '@/components/MetricCard.vue'
import PageHeader from '@/components/PageHeader.vue'
import TimeSeriesChart, { type ChartSeries } from '@/components/TimeSeriesChart.vue'
import { useMetricsStore } from '@/stores/metrics'
import type { HistoryPoint, HistoryRange, LoadState } from '@/types/api'
import { formatPercent, formatRate, utilizationTone } from '@/utils/format'

const metrics = useMetricsStore()
const ranges: Array<{ label: string; value: HistoryRange }> = [
  { label: '1 小时', value: '1h' },
  { label: '6 小时', value: '6h' },
  { label: '24 小时', value: '24h' },
  { label: '7 天', value: '7d' },
]

const current = computed(() => metrics.current)
const primary = computed(() => {
  const network = current.value?.network
  return network?.interfaces.find((item) => item.name === network.primary_interface) || null
})

const effectivePoints = computed<HistoryPoint[]>(() => {
  const points = new Map(metrics.history.map((point) => [point.timestamp, point]))
  for (const snapshot of metrics.realtime) {
    const mainDisk = [...snapshot.disks].sort((a, b) => b.percent - a.percent)[0]
    const net = snapshot.network.interfaces.find((item) => item.name === snapshot.network.primary_interface)
    points.set(snapshot.timestamp, {
      timestamp: snapshot.timestamp,
      cpu_percent: snapshot.cpu.usage_percent,
      memory_percent: snapshot.memory.percent,
      swap_percent: snapshot.memory.swap_percent,
      disk_percent: mainDisk?.percent ?? null,
      load_1m: snapshot.cpu.load_1m,
      network_rx_bps: net?.rx_bps ?? null,
      network_tx_bps: net?.tx_bps ?? null,
      disk_read_bps: snapshot.disk_io?.read_bps ?? null,
      disk_write_bps: snapshot.disk_io?.write_bps ?? null,
    })
  }
  return [...points.values()].sort((a, b) => Date.parse(a.timestamp) - Date.parse(b.timestamp))
})

const viewState = computed<LoadState>(() => {
  if (metrics.historyState === 'loading' && !effectivePoints.value.length) return 'loading'
  if (metrics.historyState === 'forbidden') return 'forbidden'
  if (metrics.historyState === 'error' && !effectivePoints.value.length) return 'error'
  return effectivePoints.value.length ? 'ready' : 'empty'
})

const usageSeries = computed<ChartSeries[]>(() => [
  { name: 'CPU', color: '#35b88f', data: effectivePoints.value.map((p) => [p.timestamp, p.cpu_percent]) },
  { name: '内存', color: '#e6a23c', data: effectivePoints.value.map((p) => [p.timestamp, p.memory_percent]) },
  { name: '磁盘', color: '#d15b64', data: effectivePoints.value.map((p) => [p.timestamp, p.disk_percent]) },
])
const networkSeries = computed<ChartSeries[]>(() => [
  { name: '下载', color: '#35b88f', data: effectivePoints.value.map((p) => [p.timestamp, p.network_rx_bps == null ? null : p.network_rx_bps / 1_048_576]) },
  { name: '上传', color: '#d8a349', data: effectivePoints.value.map((p) => [p.timestamp, p.network_tx_bps == null ? null : p.network_tx_bps / 1_048_576]) },
])
const diskSeries = computed<ChartSeries[]>(() => [
  { name: '读取', color: '#5da9a0', data: effectivePoints.value.map((p) => [p.timestamp, p.disk_read_bps == null ? null : p.disk_read_bps / 1_048_576]) },
  { name: '写入', color: '#d15b64', data: effectivePoints.value.map((p) => [p.timestamp, p.disk_write_bps == null ? null : p.disk_write_bps / 1_048_576]) },
])
const loadSeries = computed<ChartSeries[]>(() => [
  { name: '1 分钟负载', color: '#c2b65d', data: effectivePoints.value.map((p) => [p.timestamp, p.load_1m]) },
])

function changeRange(value: string | number | boolean | undefined): void {
  if (typeof value === 'string') void metrics.fetchHistory(value as HistoryRange)
}

onMounted(() => {
  if (!metrics.current) void metrics.fetchCurrent()
  void metrics.fetchHistory(metrics.historyRange)
})
</script>

<template>
  <PageHeader title="实时监控" description="实时采样与历史趋势">
    <template #actions>
      <el-radio-group :model-value="metrics.historyRange" size="small" @change="changeRange">
        <el-radio-button v-for="range in ranges" :key="range.value" :value="range.value">{{ range.label }}</el-radio-button>
      </el-radio-group>
      <el-tooltip content="刷新历史数据" placement="top">
        <el-button circle aria-label="刷新历史数据" @click="metrics.fetchHistory()"><RefreshCw :size="15" /></el-button>
      </el-tooltip>
    </template>
  </PageHeader>

  <div v-if="current" class="metric-grid metric-grid-4 compact-metrics">
    <MetricCard label="CPU" :value="formatPercent(current.cpu.usage_percent)" :progress="current.cpu.usage_percent" :tone="utilizationTone(current.cpu.usage_percent)">
      <template #icon><Cpu :size="16" /></template>
    </MetricCard>
    <MetricCard label="内存" :value="formatPercent(current.memory.percent)" :progress="current.memory.percent" :tone="utilizationTone(current.memory.percent)">
      <template #icon><MemoryStick :size="16" /></template>
    </MetricCard>
    <MetricCard label="下载" :value="formatRate(primary?.rx_bps)" :detail="primary?.name || '--'" tone="normal">
      <template #icon><Download :size="16" /></template>
    </MetricCard>
    <MetricCard label="上传" :value="formatRate(primary?.tx_bps)" :detail="primary?.name || '--'" tone="warning">
      <template #icon><Upload :size="16" /></template>
    </MetricCard>
  </div>

  <AsyncState :state="viewState" :message="metrics.historyError" @retry="metrics.fetchHistory()">
    <div class="chart-grid">
      <section class="panel chart-panel">
        <header class="panel-header"><div><h2>资源使用率</h2><span>CPU、内存与最高磁盘占用</span></div><Activity :size="17" /></header>
        <TimeSeriesChart :series="usageSeries" unit="%" :y-max="100" />
      </section>
      <section class="panel chart-panel">
        <header class="panel-header"><div><h2>网络吞吐</h2><span>主网卡实时速率</span></div></header>
        <TimeSeriesChart :series="networkSeries" unit=" MiB/s" />
      </section>
      <section class="panel chart-panel">
        <header class="panel-header"><div><h2>磁盘 I/O</h2><span>真实文件系统聚合速率</span></div></header>
        <TimeSeriesChart :series="diskSeries" unit=" MiB/s" />
      </section>
      <section class="panel chart-panel">
        <header class="panel-header"><div><h2>系统负载</h2><span>1 分钟平均负载</span></div></header>
        <TimeSeriesChart :series="loadSeries" />
      </section>
    </div>
  </AsyncState>
</template>
