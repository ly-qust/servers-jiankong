<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { BellRing, RefreshCw, Save } from '@lucide/vue'
import { ElMessage } from 'element-plus'
import AsyncState from '@/components/AsyncState.vue'
import PageHeader from '@/components/PageHeader.vue'
import StatusPill from '@/components/StatusPill.vue'
import { ApiError, api } from '@/services/api'
import type {
  AlertEvent,
  AlertEventsResponse,
  AlertMetric,
  AlertRule,
  AlertRulesResponse,
  LoadState,
} from '@/types/api'
import { alertMetricLabels, formatDateTime } from '@/utils/format'

type RuleDraft = Pick<
  AlertRule,
  'id' | 'metric' | 'threshold' | 'enabled' | 'consecutive_samples' | 'severity'
>
type EventFilter = 'all' | 'triggered' | 'recovered'

const rules = ref<RuleDraft[]>([])
const rulesState = ref<LoadState>('idle')
const rulesError = ref<string | null>(null)
const saving = ref(false)
const events = ref<AlertEventsResponse | null>(null)
const eventsState = ref<LoadState>('idle')
const eventsError = ref<string | null>(null)
const eventFilter = ref<EventFilter>('all')
const eventPage = ref(1)
const eventPageSize = 20

const eventViewState = computed<LoadState>(() => {
  if (eventsState.value === 'loading') return 'loading'
  if (eventsState.value === 'forbidden' || eventsState.value === 'error') return eventsState.value
  return events.value?.items.length ? 'ready' : 'empty'
})

async function loadRules(): Promise<void> {
  rulesState.value = 'loading'
  rulesError.value = null
  try {
    const response = await api.get<AlertRulesResponse>('/alerts/rules')
    rules.value = response.rules.map((item) => ({
      id: item.id,
      metric: item.metric,
      threshold: item.threshold,
      enabled: item.enabled,
      consecutive_samples: item.consecutive_samples,
      severity: item.severity,
    }))
    rulesState.value = response.rules.length ? 'ready' : 'empty'
  } catch (error) {
    rulesState.value = error instanceof ApiError && error.status === 403 ? 'forbidden' : 'error'
    rulesError.value = error instanceof Error ? error.message : '告警规则加载失败'
  }
}

async function loadEvents(): Promise<void> {
  eventsState.value = 'loading'
  eventsError.value = null
  const query = new URLSearchParams({ page: String(eventPage.value), page_size: String(eventPageSize) })
  if (eventFilter.value !== 'all') query.set('event_type', eventFilter.value)
  try {
    events.value = await api.get<AlertEventsResponse>(`/alerts/events?${query.toString()}`)
    eventsState.value = events.value.items.length ? 'ready' : 'empty'
  } catch (error) {
    eventsState.value = error instanceof ApiError && error.status === 403 ? 'forbidden' : 'error'
    eventsError.value = error instanceof Error ? error.message : '告警事件加载失败'
  }
}

async function saveRules(): Promise<void> {
  const invalid = rules.value.find(
    (rule) => !Number.isFinite(rule.threshold) || rule.threshold <= 0 || (rule.metric !== 'load_per_cpu' && rule.threshold > 100),
  )
  if (invalid) {
    ElMessage.warning('百分比阈值应在 0 至 100 之间，负载阈值必须大于 0')
    return
  }
  saving.value = true
  try {
    const response = await api.put<AlertRulesResponse>('/alerts/rules', {
      rules: rules.value.map(({ id, threshold, enabled, severity }) => ({ id, threshold, enabled, severity })),
    })
    rules.value = response.rules.map((item) => ({
      id: item.id,
      metric: item.metric,
      threshold: item.threshold,
      enabled: item.enabled,
      consecutive_samples: item.consecutive_samples,
      severity: item.severity,
    }))
    ElMessage.success('告警规则已保存')
  } catch (error) {
    ElMessage.error(error instanceof Error ? error.message : '告警规则保存失败')
  } finally {
    saving.value = false
  }
}

function changeFilter(value: string | number | boolean | undefined): void {
  if (typeof value !== 'string') return
  eventFilter.value = value as EventFilter
  eventPage.value = 1
  void loadEvents()
}

function changeEventPage(page: number): void {
  eventPage.value = page
  void loadEvents()
}

function eventTone(event: AlertEvent): 'normal' | 'warning' | 'critical' {
  if (event.event_type === 'recovered') return 'normal'
  return event.severity === 'critical' ? 'critical' : 'warning'
}

onMounted(() => {
  void loadRules()
  void loadEvents()
})
</script>

<template>
  <PageHeader title="告警" description="阈值规则与触发记录">
    <template #actions>
      <el-tooltip content="刷新" placement="top"><el-button circle aria-label="刷新告警" @click="loadRules(); loadEvents()"><RefreshCw :size="15" /></el-button></el-tooltip>
    </template>
  </PageHeader>

  <section class="panel rules-panel">
    <header class="panel-header">
      <div><h2>阈值规则</h2><span>连续超限 3 次触发，恢复时自动记录</span></div>
      <div class="panel-actions">
        <el-button type="primary" :loading="saving" @click="saveRules"><Save v-if="!saving" :size="15" />保存</el-button>
      </div>
    </header>
    <AsyncState :state="rulesState" :message="rulesError || '暂无告警规则'" compact @retry="loadRules">
      <div class="rule-list">
        <div v-for="rule in rules" :key="rule.id || rule.metric" class="rule-row">
          <div class="rule-name"><BellRing :size="16" /><strong>{{ alertMetricLabels[rule.metric] }}</strong></div>
          <div class="rule-condition">
            <span>超过</span>
            <el-input-number v-model="rule.threshold" :min="0.1" :max="rule.metric === 'load_per_cpu' ? 128 : 100" :precision="1" :step="1" controls-position="right" />
            <span>{{ rule.metric === 'load_per_cpu' ? '' : '%' }}</span>
          </div>
          <span class="rule-samples">连续 {{ rule.consecutive_samples || 3 }} 次</span>
          <el-switch v-model="rule.enabled" inline-prompt active-text="开" inactive-text="关" aria-label="启用规则" />
        </div>
      </div>
    </AsyncState>
  </section>

  <section class="panel events-panel">
    <header class="panel-header events-header">
      <div><h2>告警事件</h2><span>{{ events?.total ?? 0 }} 条记录</span></div>
      <el-radio-group :model-value="eventFilter" @change="changeFilter">
        <el-radio-button value="all">全部</el-radio-button>
        <el-radio-button value="triggered">触发</el-radio-button>
        <el-radio-button value="recovered">恢复</el-radio-button>
      </el-radio-group>
    </header>
    <AsyncState :state="eventViewState" :message="eventsError || '当前范围内没有告警事件'" @retry="loadEvents">
      <div class="table-scroll">
        <el-table :data="events?.items || []" row-key="id">
          <el-table-column label="状态" width="110">
            <template #default="scope"><StatusPill :label="scope.row.event_type === 'recovered' ? '已恢复' : '已触发'" :tone="eventTone(scope.row)" /></template>
          </el-table-column>
          <el-table-column label="指标" width="135">
            <template #default="scope">{{ alertMetricLabels[scope.row.metric as AlertMetric] }}</template>
          </el-table-column>
          <el-table-column prop="message" label="事件" min-width="260" show-overflow-tooltip />
          <el-table-column label="触发值 / 阈值" width="145" align="right">
            <template #default="scope">{{ scope.row.value.toFixed(1) }} / {{ scope.row.threshold.toFixed(1) }}</template>
          </el-table-column>
          <el-table-column label="事件时间" width="175"><template #default="scope">{{ formatDateTime(scope.row.occurred_at) }}</template></el-table-column>
        </el-table>
      </div>
      <footer class="table-footer">
        <el-pagination background :current-page="events?.page || 1" :page-size="eventPageSize" :total="events?.total || 0" layout="total, prev, pager, next" @current-change="changeEventPage" />
      </footer>
    </AsyncState>
  </section>
</template>
