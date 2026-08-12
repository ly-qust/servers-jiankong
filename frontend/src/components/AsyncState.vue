<script setup lang="ts">
import { CircleAlert, Inbox, LoaderCircle, RefreshCw, ShieldAlert } from '@lucide/vue'
import type { LoadState } from '@/types/api'

withDefaults(
  defineProps<{
    state: LoadState
    message?: string | null
    compact?: boolean
  }>(),
  { message: null, compact: false },
)

const emit = defineEmits<{ retry: [] }>()
</script>

<template>
  <slot v-if="state === 'ready'" />
  <div v-else-if="state === 'loading'" class="state-view" :class="{ compact }" aria-live="polite">
    <LoaderCircle class="state-icon spin" :size="24" />
    <span>正在加载</span>
  </div>
  <div v-else-if="state === 'empty'" class="state-view" :class="{ compact }">
    <Inbox class="state-icon" :size="24" />
    <span>{{ message || '暂无数据' }}</span>
  </div>
  <div v-else-if="state === 'forbidden'" class="state-view state-forbidden" :class="{ compact }">
    <ShieldAlert class="state-icon" :size="24" />
    <span>{{ message || '当前账户无权查看此内容' }}</span>
  </div>
  <div v-else-if="state === 'error'" class="state-view state-error" :class="{ compact }">
    <CircleAlert class="state-icon" :size="24" />
    <span>{{ message || '数据采集失败' }}</span>
    <el-tooltip content="重新加载" placement="top">
      <el-button class="state-retry" circle aria-label="重新加载" @click="emit('retry')">
        <RefreshCw :size="15" />
      </el-button>
    </el-tooltip>
  </div>
  <slot v-else name="idle" />
</template>
