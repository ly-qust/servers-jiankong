<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ArrowDownToLine, ArrowUpFromLine, Cable, Network, RefreshCw } from '@lucide/vue'
import AsyncState from '@/components/AsyncState.vue'
import PageHeader from '@/components/PageHeader.vue'
import StatusPill from '@/components/StatusPill.vue'
import TimeSeriesChart, { type ChartSeries } from '@/components/TimeSeriesChart.vue'
import { ApiError, api } from '@/services/api'
import { normalizeNetworkResponse, type RawNetworkMetrics } from '@/services/normalize'
import { useMetricsStore } from '@/stores/metrics'
import type { LoadState, NetworkInterfacesResponse } from '@/types/api'
import { formatBytes, formatRate } from '@/utils/format'

const metrics = useMetricsStore()
const response = ref<NetworkInterfacesResponse | null>(null)
const requestState = ref<LoadState>('idle')
const errorMessage = ref<string | null>(null)
const network = computed(() => metrics.current?.network || response.value)
const interfaces = computed(() => network.value?.interfaces || [])
const primary = computed(() => interfaces.value.find((item) => item.name === network.value?.primary_interface) || null)
const state = computed<LoadState>(() => {
  if (requestState.value === 'loading' && !network.value) return 'loading'
  if (requestState.value === 'forbidden') return 'forbidden'
  if (requestState.value === 'error' && !network.value) return 'error'
  return interfaces.value.length ? 'ready' : 'empty'
})
const throughput = computed<ChartSeries[]>(() => [
  {
    name: '下载',
    color: '#35b88f',
    data: metrics.realtime.map((point) => {
      const item = point.network.interfaces.find((entry) => entry.name === point.network.primary_interface)
      return [point.timestamp, item?.rx_bps == null ? null : item.rx_bps / 1_048_576]
    }),
  },
  {
    name: '上传',
    color: '#d8a349',
    data: metrics.realtime.map((point) => {
      const item = point.network.interfaces.find((entry) => entry.name === point.network.primary_interface)
      return [point.timestamp, item?.tx_bps == null ? null : item.tx_bps / 1_048_576]
    }),
  },
])

async function load(): Promise<void> {
  requestState.value = 'loading'
  errorMessage.value = null
  try {
    response.value = normalizeNetworkResponse(
      await api.get<RawNetworkMetrics | NetworkInterfacesResponse>('/network/interfaces'),
    )
    requestState.value = response.value.interfaces.length ? 'ready' : 'empty'
  } catch (error) {
    requestState.value = error instanceof ApiError && error.status === 403 ? 'forbidden' : 'error'
    errorMessage.value = error instanceof Error ? error.message : '网络信息加载失败'
  }
}

onMounted(load)
</script>

<template>
  <PageHeader title="网络" description="主网卡与其他接口状态">
    <template #actions>
      <el-tooltip content="刷新" placement="top"><el-button circle aria-label="刷新网络" @click="load"><RefreshCw :size="15" /></el-button></el-tooltip>
    </template>
  </PageHeader>

  <AsyncState :state="state" :message="errorMessage" @retry="load">
    <template v-if="network">
      <section v-if="primary" class="panel primary-network">
        <header class="panel-header">
          <div class="primary-title"><span class="resource-icon"><Network :size="18" /></span><div><h2>{{ primary.name }}</h2><span>主访问网卡</span></div></div>
          <StatusPill :label="primary.is_up ? 'UP' : 'DOWN'" :tone="primary.is_up ? 'normal' : 'critical'" />
        </header>
        <div class="network-main-grid">
          <div><span>IPv4</span><strong>{{ primary.ipv4.join(', ') || '--' }}</strong></div>
          <div><span>MAC</span><strong>{{ primary.mac || '--' }}</strong></div>
          <div><span><ArrowDownToLine :size="14" />下载</span><strong>{{ formatRate(primary.rx_bps) }}</strong><small>累计 {{ formatBytes(primary.rx_bytes) }}</small></div>
          <div><span><ArrowUpFromLine :size="14" />上传</span><strong>{{ formatRate(primary.tx_bps) }}</strong><small>累计 {{ formatBytes(primary.tx_bytes) }}</small></div>
        </div>
      </section>

      <div class="dashboard-grid dashboard-grid-main network-grid">
        <section class="panel">
          <header class="panel-header"><div><h2>实时吞吐</h2><span>{{ network.primary_interface }}</span></div></header>
          <TimeSeriesChart :series="throughput" unit=" MiB/s" :height="280" />
        </section>
        <section class="panel">
          <header class="panel-header"><div><h2>全部接口</h2><span>{{ interfaces.length }} 个网络接口</span></div><Cable :size="17" /></header>
          <div class="interface-list">
            <div v-for="item in interfaces" :key="item.name" class="interface-row" :class="{ primary: item.name === network.primary_interface }">
              <div><strong>{{ item.name }}</strong><span>{{ item.ipv4.join(', ') || '无 IPv4 地址' }}</span></div>
              <StatusPill :label="item.is_up ? 'UP' : 'DOWN'" :tone="item.is_up ? 'normal' : 'muted'" />
            </div>
          </div>
        </section>
      </div>
    </template>
  </AsyncState>
</template>
