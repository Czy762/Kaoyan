<template>
  <figure class="nutrition-figure" aria-labelledby="nutrition-chart-title">
    <figcaption>
      <div>
        <strong id="nutrition-chart-title">营养估算</strong>
        <span>基于菜谱与份量计算，数值保留至 1 位小数</span>
      </div>
      <span class="energy-value">约 {{ formatValue(data.calories) }} kcal</span>
    </figcaption>
    <div
      ref="chartRef"
      class="nutrition-chart"
      role="img"
      :aria-label="chartSummary"
    ></div>
    <details class="data-alternative">
      <summary>查看文字数据</summary>
      <table>
        <caption class="visually-hidden">营养估算明细</caption>
        <thead><tr><th scope="col">项目</th><th scope="col">估算值</th></tr></thead>
        <tbody>
          <tr v-for="item in nutrientRows" :key="item.key">
            <th scope="row">{{ item.label }}</th>
            <td>约 {{ formatValue(item.value) }} {{ item.unit }}</td>
          </tr>
        </tbody>
      </table>
    </details>
  </figure>
</template>

<script setup>
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import * as echarts from 'echarts'

const props = defineProps({
  data: {
    type: Object,
    required: true
  }
})

const chartRef = ref(null)
let chart = null
let resizeObserver = null

const nutrientRows = computed(() => [
  { key: 'calories', label: '能量', value: props.data?.calories, unit: 'kcal' },
  { key: 'protein', label: '蛋白质', value: props.data?.protein, unit: 'g' },
  { key: 'fat', label: '脂肪', value: props.data?.fat, unit: 'g' },
  { key: 'carbs', label: '碳水化合物', value: props.data?.carbs, unit: 'g' },
  { key: 'fiber', label: '膳食纤维', value: props.data?.fiber, unit: 'g' }
])

const chartSummary = computed(() => nutrientRows.value.map(item => `${item.label}约 ${formatValue(item.value)} ${item.unit}`).join('，'))

function formatValue(value) {
  const numeric = Number(value)
  if (!Number.isFinite(numeric)) return '未提供'
  return numeric.toLocaleString('zh-CN', { maximumFractionDigits: 1 })
}

function renderChart() {
  if (!chart) return
  const macros = [
    { value: Number(props.data?.protein) || 0, name: '蛋白质' },
    { value: Number(props.data?.fat) || 0, name: '脂肪' },
    { value: Number(props.data?.carbs) || 0, name: '碳水化合物' },
    { value: Number(props.data?.fiber) || 0, name: '膳食纤维' }
  ]
  chart.setOption({
    animationDuration: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 0 : 220,
    color: ['#178A5C', '#B16A00', '#416B82', '#667A70'],
    grid: { left: 88, right: 42, top: 12, bottom: 24 },
    tooltip: {
      trigger: 'axis',
      axisPointer: { type: 'shadow' },
      valueFormatter: value => `约 ${formatValue(value)} g`
    },
    xAxis: {
      type: 'value',
      name: '克',
      nameTextStyle: { color: '#466855' },
      axisLabel: { color: '#466855' },
      splitLine: { lineStyle: { color: '#E4EFE8' } }
    },
    yAxis: {
      type: 'category',
      data: macros.map(item => item.name),
      axisLabel: { color: '#1F3A2B', fontSize: 13 },
      axisLine: { show: false },
      axisTick: { show: false }
    },
    series: [{
      name: '估算含量',
      type: 'bar',
      data: macros,
      barWidth: 18,
      itemStyle: { borderRadius: [0, 5, 5, 0] },
      label: {
        show: true,
        position: 'right',
        color: '#1F3A2B',
        formatter: params => `${formatValue(params.value)} g`
      }
    }]
  }, true)
}

onMounted(() => {
  chart = echarts.init(chartRef.value)
  renderChart()
  resizeObserver = new ResizeObserver(() => chart?.resize())
  resizeObserver.observe(chartRef.value)
})

watch(() => props.data, renderChart, { deep: true })

onBeforeUnmount(() => {
  resizeObserver?.disconnect()
  chart?.dispose()
  chart = null
})
</script>

<style scoped lang="scss">
.nutrition-figure { margin: 0; }
.nutrition-figure figcaption { display: flex; align-items: flex-start; justify-content: space-between; gap: var(--space-4); margin-bottom: var(--space-2); }
.nutrition-figure figcaption div { display: grid; gap: 3px; }
.nutrition-figure figcaption strong { color: var(--color-text-primary); }
.nutrition-figure figcaption span { color: var(--color-text-secondary); font-size: 12px; }
.nutrition-figure .energy-value { color: var(--color-primary-700); font-size: 15px; font-weight: 700; font-variant-numeric: tabular-nums; white-space: nowrap; }
.nutrition-chart { width: 100%; height: 250px; }
.data-alternative { margin-top: var(--space-2); color: var(--color-text-regular); }
.data-alternative summary { min-height: 44px; display: inline-flex; align-items: center; color: var(--color-primary-700); cursor: pointer; font-weight: 600; }
.data-alternative table { width: 100%; border-collapse: collapse; font-size: 13px; }
.data-alternative th,
.data-alternative td { padding: 9px 10px; border-bottom: 1px solid var(--color-border); text-align: left; }
.data-alternative td { color: var(--color-text-regular); font-variant-numeric: tabular-nums; }

@media (max-width: 520px) {
  .nutrition-figure figcaption { flex-direction: column; }
  .nutrition-chart { height: 230px; }
}
</style>
