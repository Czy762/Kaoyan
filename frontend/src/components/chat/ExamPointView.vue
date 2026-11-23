<template>
  <div class="exam-point-view" v-if="data">
    <div class="ep-summary" v-if="data.summary">{{ data.summary }}</div>
    <div class="ep-graph" v-if="graphOption">
      <div class="ep-graph-title">📊 考点关联图谱</div>
      <div class="ep-chart-wrap">
        <div ref="chartEl" class="ep-chart"></div>
        <div v-if="chartLoading" class="ep-chart-loading">
          <el-icon class="is-loading"><Loading /></el-icon>
          <span>图谱加载中…</span>
        </div>
      </div>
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
import { Loading } from '@element-plus/icons-vue'

const props = defineProps({
  data: { type: Object, default: null }
})

const chartEl = ref(null)
const chartLoading = ref(false)
let chart = null
let echartsModule = null

// ECharts 按需懒加载：全量包 ~1MB（gzip ~340KB），只有"考点梳理"场景才真正用到，
// 改成动态 import 让首屏不再为图谱白白下载整包。
async function getEcharts() {
  if (!echartsModule) echartsModule = await import('echarts')
  return echartsModule
}

const importanceType = (level) => {
  if (level.includes('高')) return 'danger'
  if (level.includes('中')) return 'warning'
  return 'info'
}

// 图谱配色：沿用金榜书卷主题（中国红/墨蓝/黛绿/鎏金），按章节类别循环取色
const GRAPH_PALETTE = ['#9C3A31', '#3F5B72', '#4A6B52', '#B08D57', '#8A6A38']

const graphOption = computed(() => {
  const points = props.data?.points || []
  if (points.length < 2) return null
  const short = (chapter) => {
    if (!chapter) return '考点'
    // 去掉“一、/第X章/一二三、”等序号前缀，并截断过长章节名
    const cleaned = chapter.replace(/^[一二三四五六七八九十]+、/, '').replace(/^第[一二三四五六七八九十\d]+[章节部分]/, '')
    return cleaned.length > 7 ? cleaned.slice(0, 7) + '…' : cleaned
  }
  const catNames = [...new Set(points.map((p) => short(p.chapter || '考点')))]
  const catIndex = (c) => catNames.indexOf(c)
  const nodes = points.map((p) => {
    const cat = short(p.chapter || '考点')
    return {
      id: p.name,
      name: p.name,
      explain: p.explain || '',
      symbolSize: p.importance?.includes('高') ? 44 : (p.importance?.includes('中') ? 32 : 24),
      category: cat,
      itemStyle: { color: GRAPH_PALETTE[catIndex(cat) % GRAPH_PALETTE.length] },
      label: { show: true, fontSize: 12, color: 'var(--color-text-primary)' }
    }
  })
  const edges = []
  points.forEach((p) => {
    ;(p.related || []).forEach((rel) => {
      if (points.some((q) => q.name === rel)) edges.push({ source: p.name, target: rel })
    })
  })
  const categories = catNames.map((c, i) => ({ name: c, itemStyle: { color: GRAPH_PALETTE[i % GRAPH_PALETTE.length] } }))
  return {
    color: GRAPH_PALETTE,
    tooltip: {
      confine: true,
      backgroundColor: 'rgba(255,255,255,0.96)',
      borderColor: '#EAE2D6',
      textStyle: { color: 'var(--color-text-primary)', fontSize: 12 },
      // hover 显示考点名 + 一句话核心（explain 字段），比默认 tooltip 更有信息量
      formatter: (p) => {
        const d = p.data || {}
        const tip = d.explain ? `<br><span style="color:var(--color-text-secondary);">${d.explain}</span>` : ''
        return `<b style="color:var(--color-primary);">${d.name || ''}</b>${tip}`
      }
    },
    legend: {
      show: categories.length > 1,
      orient: 'vertical',
      right: 4,
      top: 8,
      type: 'scroll',
      icon: 'circle',
      itemWidth: 8,
      itemHeight: 8,
      itemGap: 8,
      textStyle: { fontSize: 11, color: '#635448' },
    },
    series: [{
      type: 'graph',
      layout: 'force',
      roam: true,
      draggable: true,
      left: 4,
      top: 4,
      right: 84,
      bottom: 4,
      force: { repulsion: 240, edgeLength: 90, gravity: 0.12 },
      data: nodes,
      links: edges,
      categories,
      emphasis: { focus: 'adjacency', lineStyle: { width: 2.5, color: '#9C3A31' } },
      lineStyle: { color: '#c8b8a8', width: 1.4, curveness: 0.1, opacity: 0.85 }
    }]
  }
})

let renderSeq = 0
const renderChart = async () => {
  if (!chartEl.value || !graphOption.value) return
  const seq = ++renderSeq
  chartLoading.value = true
  try {
    const ec = await getEcharts()
    if (seq !== renderSeq) return
    if (!chart) chart = ec.init(chartEl.value)
    chart.setOption(graphOption.value, true)
  } finally {
    if (seq === renderSeq) chartLoading.value = false
  }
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
.ep-chart-wrap {
  position: relative;
}
.ep-chart-loading {
  position: absolute;
  inset: 0;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 6px;
  background: rgba(253, 248, 244, 0.8);
  color: var(--color-text-secondary, var(--color-text-secondary));
  font-size: 13px;
  border-radius: 8px;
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
