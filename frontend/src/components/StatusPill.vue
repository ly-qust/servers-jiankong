<script setup lang="ts">
withDefaults(
  defineProps<{ label: string; tone?: 'normal' | 'warning' | 'critical' | 'muted'; pulse?: boolean }>(),
  { tone: 'muted', pulse: false },
)
</script>

<template>
  <span class="status-pill" :class="[`status-${tone}`, { pulse }]">
    <span class="status-dot" />
    {{ label }}
  </span>
</template>
