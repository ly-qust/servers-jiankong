<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { Clock3, Database, HeartPulse, Network, RefreshCw, ShieldCheck, TimerReset } from '@lucide/vue'
import AsyncState from '@/components/AsyncState.vue'
import PageHeader from '@/components/PageHeader.vue'
import StatusPill from '@/components/StatusPill.vue'
import { ApiError, api } from '@/services/api'
import type { HealthResponse, LoadState, SystemSettings } from '@/types/api'
import { formatDateTime } from '@/utils/format'

const settings = ref<SystemSettings | null>(null)
const health = ref<HealthResponse | null>(null)
const state = ref<LoadState>('idle')
const errorMessage = ref<string | null>(null)

async function load(): Promise<void> {
  state.value = 'loading'
  errorMessage.value = null
  const [settingsResult, healthResult] = await Promise.allSettled([
    api.get<SystemSettings>('/settings'),
    api.get<HealthResponse>('/health'),
  ])
  if (healthResult.status === 'fulfilled') health.value = healthResult.value
  if (settingsResult.status === 'fulfilled') {
    settings.value = settingsResult.value
    state.value = 'ready'
  } else {
    const error = settingsResult.reason as unknown
    state.value = error instanceof ApiError && error.status === 403 ? 'forbidden' : 'error'
    errorMessage.value = error instanceof Error ? error.message : '系统设置加载失败'
  }
}

onMounted(load)
</script>

<template>
  <PageHeader title="系统设置" description="采集、保留与会话配置">
    <template #actions>
      <el-tooltip content="刷新" placement="top"><el-button circle aria-label="刷新设置" @click="load"><RefreshCw :size="15" /></el-button></el-tooltip>
    </template>
  </PageHeader>

  <AsyncState :state="state" :message="errorMessage" @retry="load">
    <template v-if="settings">
      <section class="panel health-strip">
        <div class="health-title"><HeartPulse :size="18" /><div><strong>服务健康</strong><span>{{ health ? formatDateTime(health.current_time) : '健康检查不可用' }}</span></div></div>
        <div class="health-items">
          <div><span>API</span><StatusPill :label="health?.status === 'ok' ? '正常' : '异常'" :tone="health?.status === 'ok' ? 'normal' : 'critical'" /></div>
          <div><span>采集器</span><StatusPill :label="health?.collector_running ? '运行中' : settings.collector_enabled ? '未运行' : '已禁用'" :tone="health?.collector_running ? 'normal' : settings.collector_enabled ? 'critical' : 'muted'" /></div>
        </div>
      </section>

      <div class="settings-grid">
        <section class="panel settings-section">
          <header class="panel-header"><div><h2>采集配置</h2><span>当前后端生效值</span></div><TimerReset :size="17" /></header>
          <dl class="settings-list">
            <div><dt><Clock3 :size="15" />实时采样间隔</dt><dd>{{ settings.sample_interval_seconds }} 秒</dd></div>
            <div><dt><Database :size="15" />持久化间隔</dt><dd>{{ settings.persist_interval_seconds }} 秒</dd></div>
            <div><dt><Database :size="15" />历史保留</dt><dd>{{ settings.retention_days }} 天</dd></div>
          </dl>
        </section>
        <section class="panel settings-section">
          <header class="panel-header"><div><h2>主机与安全</h2><span>运行环境</span></div><ShieldCheck :size="17" /></header>
          <dl class="settings-list">
            <div><dt><Network :size="15" />主网卡</dt><dd>{{ settings.primary_interface }}</dd></div>
            <div><dt><Clock3 :size="15" />显示时区</dt><dd>{{ settings.timezone }}</dd></div>
            <div><dt><ShieldCheck :size="15" />运行环境</dt><dd>{{ settings.environment }}</dd></div>
            <div v-if="settings.session_expire_minutes"><dt><ShieldCheck :size="15" />会话有效期</dt><dd>{{ settings.session_expire_minutes }} 分钟</dd></div>
            <div><dt><Database :size="15" />数据库</dt><dd>{{ settings.database_url_redacted }}</dd></div>
          </dl>
        </section>
      </div>

      <section class="panel config-note">
        <strong>运行配置由服务端环境变量管理</strong>
        <span>修改采样间隔、保留天数或主网卡后，需要重启监控服务使配置生效。</span>
      </section>
    </template>
  </AsyncState>
</template>
