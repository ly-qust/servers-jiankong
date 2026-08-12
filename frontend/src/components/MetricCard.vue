<script setup lang="ts">
import { computed } from 'vue'
import { clampPercent } from '@/utils/format'

const props = withDefaults(
  defineProps<{
    label: string
    value: string
    detail?: string
    progress?: number | null
    tone?: 'normal' | 'warning' | 'critical' | 'neutral'
  }>(),
  { detail: '', progress: null, tone: 'neutral' },
)

const progressValue = computed(() => clampPercent(props.progress ?? 0))
</script>

<template>
  <section class="metric-card" :class="`tone-${tone}`">
    <div class="metric-card-top">
      <div class="metric-icon"><slot name="icon" /></div>
      <span class="metric-label">{{ label }}</span>
    </div>
    <strong class="metric-value">{{ value }}</strong>
    <div v-if="progress !== null" class="metric-progress" aria-hidden="true">
      <span :style="{ width: `${progressValue}%` }" />
    </div>
    <p class="metric-detail">{{ detail || '\u00a0' }}</p>
  </section>
</template>
