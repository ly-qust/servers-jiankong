<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import * as echarts from 'echarts/core'
import { LineChart, type LineSeriesOption } from 'echarts/charts'
import {
  GridComponent,
  LegendComponent,
  TooltipComponent,
  type GridComponentOption,
  type LegendComponentOption,
  type TooltipComponentOption,
} from 'echarts/components'
import { CanvasRenderer } from 'echarts/renderers'
import type { ComposeOption, EChartsType } from 'echarts/core'

echarts.use([LineChart, GridComponent, LegendComponent, TooltipComponent, CanvasRenderer])

type ECOption = ComposeOption<
  LineSeriesOption | GridComponentOption | LegendComponentOption | TooltipComponentOption
>

export interface ChartSeries {
  name: string
  color: string
  data: Array<[string, number | null]>
}

const props = withDefaults(
  defineProps<{
    series: ChartSeries[]
    unit?: string
    height?: number
    yMax?: number
  }>(),
  { unit: '', height: 260, yMax: undefined },
)

const element = ref<HTMLDivElement | null>(null)
let chart: EChartsType | null = null
let observer: ResizeObserver | null = null

const hasData = computed(() => props.series.some((item) => item.data.some(([, value]) => value !== null)))

function renderChart(): void {
  if (!chart) return
  const timestamps = props.series.flatMap((item) => item.data.map(([timestamp]) => Date.parse(timestamp))).filter(Number.isFinite)
  const firstTimestamp = timestamps.length ? Math.min(...timestamps) : undefined
  const lastTimestamp = timestamps.length ? Math.max(...timestamps) : undefined
  const singleTimestamp = firstTimestamp !== undefined && firstTimestamp === lastTimestamp
  const option: ECOption = {
    animation: false,
    color: props.series.map((item) => item.color),
    grid: { left: 12, right: 16, top: props.series.length > 1 ? 38 : 20, bottom: 22, containLabel: true },
    legend: {
      show: props.series.length > 1,
      top: 4,
      right: 8,
      itemWidth: 14,
      itemHeight: 3,
      textStyle: { color: '#9ba7a2', fontSize: 11 },
    },
    tooltip: {
      trigger: 'axis',
      backgroundColor: '#171d1f',
      borderColor: '#35403d',
      textStyle: { color: '#e5ebe8', fontSize: 12 },
      valueFormatter: (value) =>
        value == null || !Number.isFinite(Number(value))
          ? '不支持'
          : `${Number(value).toFixed(1)}${props.unit}`,
    },
    xAxis: {
      type: 'time',
      min: singleTimestamp ? firstTimestamp - 5 * 60_000 : undefined,
      max: singleTimestamp ? lastTimestamp + 5 * 60_000 : undefined,
      axisLine: { lineStyle: { color: '#35403d' } },
      axisTick: { show: false },
      axisLabel: { color: '#74817c', hideOverlap: true, fontSize: 10 },
      splitLine: { show: false },
    },
    yAxis: {
      type: 'value',
      min: 0,
      max: props.yMax,
      axisLine: { show: false },
      axisTick: { show: false },
      axisLabel: { color: '#74817c', fontSize: 10, formatter: `{value}${props.unit}` },
      splitLine: { lineStyle: { color: '#26302d', type: 'dashed' } },
    },
    series: props.series.map((item) => ({
      name: item.name,
      type: 'line',
      data: item.data,
      showSymbol: item.data.filter(([, value]) => value !== null).length === 1,
      symbol: item.data.filter(([, value]) => value !== null).length === 1 ? 'circle' : 'none',
      symbolSize: 5,
      smooth: 0.18,
      connectNulls: false,
      lineStyle: { width: 1.6 },
      areaStyle: props.series.length === 1 ? { opacity: 0.08 } : undefined,
      sampling: 'lttb',
      emphasis: { disabled: true },
    })),
  }
  chart.setOption(option, { notMerge: true })
}

onMounted(async () => {
  await nextTick()
  if (!element.value) return
  chart = echarts.init(element.value, undefined, { renderer: 'canvas' })
  renderChart()
  observer = new ResizeObserver(() => chart?.resize())
  observer.observe(element.value)
})

watch(() => [props.series, props.unit, props.yMax], renderChart, { deep: true })

onUnmounted(() => {
  observer?.disconnect()
  chart?.dispose()
  observer = null
  chart = null
})
</script>

<template>
  <div class="chart-wrap" :style="{ height: `${height}px` }">
    <div ref="element" class="chart-canvas" />
    <div v-if="!hasData" class="chart-empty">暂无数据</div>
  </div>
</template>
