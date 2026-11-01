<template>
  <div class="exam-point-view" v-if="data">
    <div class="ep-summary" v-if="data.summary">{{ data.summary }}</div>
    <div class="ep-graph" v-if="graphOption">
      <div class="ep-graph-title">📊 考点关联图谱</div>
      <div ref="chartEl" class="ep-chart"></div>
    </div>
    <div class="ep-points">
      <div v-for="(p, i) in data.points" :key="p.name + i" class="ep-point">
        <div class="ep-point-head">
          <span class="ep-point-name">{{ p.name }}</span>
          <el-tag v-if="p.importance" size="small" :type="importanceType(p.importance)">{{ p.importance }}</el-tag>
        </div>
        <div class="ep-point-meta">
          <span v-if="p.chapter" class="ep-chapter">📖 {{ p.chapter }}</span>
          <span v-if="p.related?.length" class="ep-related">🔗 {{ p.related.join('、') }}</span>
        </div>
        <p v-if="p.explain" class="ep-explain">{{ p.explain }}</p>
      </div>
    </div>
  </div>
</template>

<script setup>
import { computed, onMounted, onBeforeUnmount, ref, watch } from 'vue'
import * as echarts from 'echarts'

const props = defineProps({
  data: { type: Object, default: null }
})

const chartEl = ref(null)
let chart = null

const importanceType = (level) => {
  if (level.includes('高')) return 'danger'
  if (level.includes('中')) return 'warning'
  return 'info'
}

const graphOption = computed(() => {
  const points = props.data?.points || []
  if (points.length < 2) return null
  const short = (chapter) => {
    if (!chapter) return '考点'
    // 去掉“一、/第X章/一二三、”等序号前缀，并截断过长章节名
    const cleaned = chapter.replace(/^[一二三四五六七八九十]+、/, '').replace(/^第[一二三四五六七八九十\d]+[章节部分]/, '')
    return cleaned.length > 7 ? cleaned.slice(0, 7) + '…' : cleaned
  }
  const nodes = points.map((p) => ({
    id: p.name,
    name: p.name,
    symbolSize: p.importance?.includes('高') ? 42 : (p.importance?.includes('中') ? 32 : 24),
    category: short(p.chapter || '考点'),
    label: { show: true, fontSize: 10 }
  }))
  const edges = []
  points.forEach((p) => {
    ;(p.related || []).forEach((rel) => {
      if (points.some((q) => q.name === rel)) edges.push({ source: p.name, target: rel })
    })
  })
  const categories = [...new Set(points.map((p) => short(p.chapter || '考点')))].map((c) => ({ name: c }))
  return {
    tooltip: { confine: true },
    legend: {
      show: categories.length > 1,
      orient: 'vertical',
      right: 4,
      top: 8,
      type: 'scroll',
      icon: 'circle',
      itemWidth: 8,
      itemHeight: 8,
      itemGap: 6,
      textStyle: { fontSize: 9, color: '#666' },
    },
    series: [{
      type: 'graph',
      layout: 'force',
      roam: true,
      draggable: true,
      left: 4,
      top: 4,
      right: 78,
      bottom: 4,
      force: { repulsion: 220, edgeLength: 80, gravity: 0.1 },
      data: nodes,
      links: edges,
      categories,
      label: { show: true, fontSize: 10, color: '#333' },
      emphasis: { focus: 'adjacency' },
      lineStyle: { color: '#c8b8a8', width: 1.2, curveness: 0.1 },
    }]
  }
})

const renderChart = () => {
  if (!chartEl.value || !graphOption.value) return
  if (!chart) chart = echarts.init(chartEl.value)
  chart.setOption(graphOption.value, true)
}

onMounted(renderChart)
watch(graphOption, renderChart, { deep: true })
onBeforeUnmount(() => { chart?.dispose(); chart = null })
</script>

<style scoped>
.exam-point-view {
  margin-top: 10px;
  border-top: 1px dashed var(--el-border-color);
  padding-top: 10px;
}
.ep-summary {
  font-size: 13px;
  color: var(--el-text-color-regular);
  line-height: 1.6;
  margin-bottom: 8px;
}
.ep-graph-title {
  font-size: 13px;
  font-weight: 600;
  margin: 6px 0;
}
.ep-chart {
  width: 100%;
  height: 280px;
}
.ep-points {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-top: 8px;
}
.ep-point {
  background: var(--el-fill-color-lighter);
  border-radius: 8px;
  padding: 8px 10px;
}
.ep-point-head {
  display: flex;
  align-items: center;
  gap: 8px;
}
.ep-point-name {
  font-weight: 600;
  font-size: 14px;
}
.ep-point-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  margin-top: 3px;
  font-size: 12px;
  color: var(--el-text-color-secondary);
}
.ep-explain {
  margin: 4px 0 0;
  font-size: 13px;
  line-height: 1.55;
  color: var(--el-text-color-regular);
}
</style>
