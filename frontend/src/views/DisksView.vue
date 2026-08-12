<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { ArrowDownToLine, ArrowUpFromLine, Database, HardDrive, RefreshCw } from '@lucide/vue'
import AsyncState from '@/components/AsyncState.vue'
import PageHeader from '@/components/PageHeader.vue'
import TimeSeriesChart, { type ChartSeries } from '@/components/TimeSeriesChart.vue'
import { useMetricsStore } from '@/stores/metrics'
import type { LoadState } from '@/types/api'
import { formatBytes, formatPercent, formatRate, utilizationTone } from '@/utils/format'

const metrics = useMetricsStore()
const disks = computed(() => metrics.current?.disks || [])
const io = computed(() => metrics.current?.disk_io || null)
const state = computed<LoadState>(() => {
  if (metrics.currentState === 'loading') return 'loading'
  if (metrics.currentState === 'forbidden') return 'forbidden'
  if (metrics.currentState === 'error') return 'error'
  return disks.value.length ? 'ready' : 'empty'
})
const ioSeries = computed<ChartSeries[]>(() => [
  {
    name: '读取',
    color: '#35b88f',
    data: metrics.realtime.map((point) => [
      point.timestamp,
      point.disk_io?.read_bps == null ? null : point.disk_io.read_bps / 1_048_576,
    ]),
  },
  {
    name: '写入',
    color: '#d8a349',
    data: metrics.realtime.map((point) => [
      point.timestamp,
      point.disk_io?.write_bps == null ? null : point.disk_io.write_bps / 1_048_576,
    ]),
  },
])

onMounted(() => void metrics.fetchCurrent())
</script>

<template>
  <PageHeader title="磁盘" description="真实文件系统容量与 I/O">
    <template #actions>
      <el-tooltip content="刷新" placement="top"><el-button circle aria-label="刷新磁盘" @click="metrics.fetchCurrent()"><RefreshCw :size="15" /></el-button></el-tooltip>
    </template>
  </PageHeader>

  <AsyncState :state="state" :message="metrics.error || '未发现真实文件系统'" @retry="metrics.fetchCurrent()">
    <div class="disk-list">
      <section v-for="disk in disks" :key="`${disk.device}-${disk.mountpoint}`" class="panel disk-item">
        <div class="disk-heading">
          <span class="resource-icon"><HardDrive :size="18" /></span>
          <div class="disk-title"><strong>{{ disk.mountpoint }}</strong><span>{{ disk.device }} · {{ disk.fstype }}</span></div>
          <strong :class="`text-${utilizationTone(disk.percent)}`">{{ formatPercent(disk.percent) }}</strong>
        </div>
        <div class="capacity-track"><span :class="`fill-${utilizationTone(disk.percent)}`" :style="{ width: `${Math.min(100, disk.percent)}%` }" /></div>
        <div class="disk-stats">
          <div><span>已用 / 总量</span><strong>{{ formatBytes(disk.used) }} / {{ formatBytes(disk.total) }}</strong></div>
          <div><span>可用</span><strong>{{ formatBytes(disk.free) }}</strong></div>
        </div>
      </section>
    </div>

    <section v-if="io" class="panel io-summary">
      <header class="panel-header"><div><h2>全机磁盘 I/O</h2><span>所有块设备聚合计数器</span></div><Database :size="17" /></header>
      <div class="disk-stats io-stats">
        <div><span><ArrowDownToLine :size="13" />读取速率</span><strong>{{ formatRate(io.read_bps) }}</strong></div>
        <div><span><ArrowUpFromLine :size="13" />写入速率</span><strong>{{ formatRate(io.write_bps) }}</strong></div>
        <div><span>累计读取</span><strong>{{ formatBytes(io.read_bytes) }}</strong></div>
        <div><span>累计写入</span><strong>{{ formatBytes(io.write_bytes) }}</strong></div>
      </div>
    </section>

    <section class="panel page-chart">
      <header class="panel-header"><div><h2>磁盘 I/O 趋势</h2><span>所有真实文件系统聚合</span></div><Database :size="17" /></header>
      <TimeSeriesChart :series="ioSeries" unit=" MiB/s" :height="280" />
    </section>
  </AsyncState>
</template>
