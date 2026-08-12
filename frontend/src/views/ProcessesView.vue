<script setup lang="ts">
import { computed, onMounted, onUnmounted, reactive, ref } from 'vue'
import { ListFilter, RefreshCw, Search } from '@lucide/vue'
import AsyncState from '@/components/AsyncState.vue'
import PageHeader from '@/components/PageHeader.vue'
import StatusPill from '@/components/StatusPill.vue'
import { ApiError, api } from '@/services/api'
import { normalizeProcesses, type RawProcessResponse } from '@/services/normalize'
import type { LoadState, ProcessResponse, ProcessSort, SortOrder } from '@/types/api'
import { formatBytes, formatDateTime, formatPercent, processStatusLabel } from '@/utils/format'

const state = ref<LoadState>('idle')
const errorMessage = ref<string | null>(null)
const result = ref<ProcessResponse | null>(null)
const filters = reactive({
  q: '',
  sort: 'cpu_percent' as ProcessSort,
  order: 'desc' as SortOrder,
  page: 1,
  pageSize: 20,
})
let searchTimer: ReturnType<typeof setTimeout> | null = null

const visibleState = computed<LoadState>(() => {
  if (state.value === 'loading') return 'loading'
  if (state.value === 'forbidden' || state.value === 'error') return state.value
  return result.value?.items.length ? 'ready' : 'empty'
})
const statusEntries = computed(() => Object.entries(result.value?.state_counts || {}).sort((a, b) => b[1] - a[1]))

async function load(): Promise<void> {
  state.value = 'loading'
  errorMessage.value = null
  const query = new URLSearchParams({
    search: filters.q.trim(),
    sort_by: filters.sort,
    sort_order: filters.order,
    page: String(filters.page),
    page_size: String(filters.pageSize),
  })
  try {
    result.value = normalizeProcesses(
      await api.get<RawProcessResponse>(`/processes?${query.toString()}`),
    )
    state.value = result.value.items.length ? 'ready' : 'empty'
  } catch (error) {
    state.value = error instanceof ApiError && error.status === 403 ? 'forbidden' : 'error'
    errorMessage.value = error instanceof Error ? error.message : '进程列表加载失败'
  }
}

function search(): void {
  filters.page = 1
  if (searchTimer) clearTimeout(searchTimer)
  searchTimer = setTimeout(() => void load(), 320)
}

function changeSort({ prop, order }: { prop: string; order: 'ascending' | 'descending' | null }): void {
  const supported: ProcessSort[] = ['cpu_percent', 'memory_percent', 'pid', 'name']
  if (!order || !supported.includes(prop as ProcessSort)) return
  filters.sort = prop as ProcessSort
  filters.order = order === 'ascending' ? 'asc' : 'desc'
  filters.page = 1
  void load()
}

function changePage(page: number): void {
  filters.page = page
  void load()
}

function changePageSize(size: number): void {
  filters.pageSize = size
  filters.page = 1
  void load()
}

onMounted(load)
onUnmounted(() => {
  if (searchTimer) clearTimeout(searchTimer)
})
</script>

<template>
  <PageHeader title="进程" description="只读进程列表与资源排行">
    <template #actions>
      <el-tooltip content="刷新" placement="top"><el-button circle aria-label="刷新进程" @click="load"><RefreshCw :size="15" /></el-button></el-tooltip>
    </template>
  </PageHeader>

  <section class="panel process-toolbar">
    <el-input v-model="filters.q" clearable placeholder="搜索进程名、用户或 PID" aria-label="搜索进程" @input="search" @clear="search">
      <template #prefix><Search :size="15" /></template>
    </el-input>
    <div class="process-count"><ListFilter :size="15" /><span>共 {{ result?.total ?? 0 }} 个进程</span></div>
  </section>

  <div v-if="statusEntries.length" class="state-summary">
    <div v-for="([name, count]) in statusEntries" :key="name"><span>{{ processStatusLabel(name) }}</span><strong>{{ count }}</strong></div>
  </div>

  <section class="panel table-panel">
    <AsyncState :state="visibleState" :message="errorMessage || (filters.q ? '没有匹配的进程' : '暂无进程数据')" @retry="load">
      <div class="table-scroll">
        <el-table :data="result?.items || []" row-key="pid" min-width="880" @sort-change="changeSort">
          <el-table-column prop="pid" label="PID" width="92" sortable="custom" />
          <el-table-column prop="name" label="进程" min-width="190" sortable="custom" show-overflow-tooltip />
          <el-table-column prop="username" label="用户" min-width="130" show-overflow-tooltip>
            <template #default="scope">{{ scope.row.username || '--' }}</template>
          </el-table-column>
          <el-table-column prop="status" label="状态" width="110">
            <template #default="scope"><StatusPill :label="processStatusLabel(scope.row.status)" :tone="scope.row.status === 'running' ? 'normal' : 'muted'" /></template>
          </el-table-column>
          <el-table-column prop="cpu_percent" label="CPU" width="105" sortable="custom" align="right">
            <template #default="scope">{{ formatPercent(scope.row.cpu_percent) }}</template>
          </el-table-column>
          <el-table-column prop="memory_percent" label="内存" width="105" sortable="custom" align="right">
            <template #default="scope">{{ formatPercent(scope.row.memory_percent) }}</template>
          </el-table-column>
          <el-table-column prop="memory_rss" label="常驻内存" width="125" align="right">
            <template #default="scope">{{ formatBytes(scope.row.memory_rss) }}</template>
          </el-table-column>
          <el-table-column prop="create_time" label="启动时间" width="175">
            <template #default="scope">{{ formatDateTime(scope.row.create_time) }}</template>
          </el-table-column>
        </el-table>
      </div>
      <footer class="table-footer">
        <el-pagination
          background
          :current-page="result?.page || 1"
          :page-size="result?.page_size || filters.pageSize"
          :page-sizes="[10, 20, 50, 100]"
          :total="result?.total || 0"
          layout="total, sizes, prev, pager, next"
          @current-change="changePage"
          @size-change="changePageSize"
        />
      </footer>
    </AsyncState>
  </section>
</template>
