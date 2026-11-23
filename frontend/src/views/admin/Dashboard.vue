<template>
  <div class="dashboard">
    <div class="page-header">
      <div class="page-title">数据仪表盘</div>
      <div class="page-subtitle">系统运行状态概览（实时统计）</div>
    </div>

    <div v-if="loaded" v-loading="loading" class="stats-grid">
      <div v-for="card in statCards" :key="card.key" class="stat-card" role="link" tabindex="0" :class="{ clickable: card.path }" @click="card.path && router.push(card.path)" @keydown.enter="card.path && router.push(card.path)">
        <div class="stat-icon" :style="{ background: card.bg }">
          <el-icon :size="24" :style="{ color: card.color }">
            <component :is="card.icon" />
          </el-icon>
        </div>
        <div class="stat-info">
          <div class="stat-value">{{ card.value }}</div>
          <div class="stat-label">{{ card.label }}</div>
        </div>
      </div>
    </div>
    <div v-else class="empty-state">
      <el-empty description="暂无数据" />
    </div>

    <el-row :gutter="20" class="chart-row">
      <el-col :span="12">
        <div class="section-card">
          <div class="section-header">
            <span class="section-title">知识库文档分类分布</span>
          </div>
          <div ref="docChartRef" class="chart-box"></div>
        </div>
      </el-col>
      <el-col :span="12">
        <div class="section-card">
          <div class="section-header">
            <span class="section-title">用户提问方向</span>
          </div>
          <div ref="topicChartRef" class="chart-box"></div>
        </div>
      </el-col>
    </el-row>

    <el-row :gutter="20" class="chart-row">
      <el-col :span="24">
        <div class="section-card">
          <div class="section-header">
            <span class="section-title">近 7 天提问趋势</span>
          </div>
          <div ref="trendChartRef" class="chart-box"></div>
        </div>
      </el-col>
    </el-row>

    <div class="section-card">
      <div class="section-header">
        <span class="section-title">今日动态</span>
      </div>
      <div class="today-grid">
        <div class="today-item">
          <div class="today-value">{{ overview.today?.conversations ?? 0 }}</div>
          <div class="today-label">今日新增会话</div>
        </div>
        <div class="today-item">
          <div class="today-value">{{ overview.today?.questions ?? 0 }}</div>
          <div class="today-label">今日提问次数</div>
        </div>
        <div class="today-item">
          <div class="today-value">{{ overview.today?.docs ?? 0 }}</div>
          <div class="today-label">今日新增文档</div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, nextTick } from 'vue'
import { useRouter } from 'vue-router'
import adminApi from '@/api/admin'
import * as echarts from 'echarts'
import { User, Document, ChatDotRound, ChatLineRound } from '@element-plus/icons-vue'

const router = useRouter()

const loading = ref(true)
const loaded = ref(false)
const overview = ref({})
const docChartRef = ref(null)
const topicChartRef = ref(null)
const trendChartRef = ref(null)
const charts = []

const statCards = computed(() => [
  {
    key: 'total_users',
    label: '总用户数',
    value: overview.value.total_users ?? 0,
    icon: User,
    bg: 'var(--color-primary-50)',
    color: '#9C3A31',
    path: '/admin/user-manage'
  },
  {
    key: 'total_docs',
    label: '知识库文档',
    value: overview.value.total_docs ?? 0,
    icon: Document,
    bg: 'var(--color-primary-100)',
    color: 'var(--color-primary-700)',
    path: '/admin/knowledge-hub'
  },
  {
    key: 'total_conversations',
    label: '真实对话数',
    value: overview.value.total_conversations ?? 0,
    icon: ChatDotRound,
    bg: 'var(--color-mint)',
    color: 'var(--color-primary-700)'
  },
  {
    key: 'total_questions',
    label: '总提问次数',
    value: overview.value.total_questions ?? 0,
    icon: ChatLineRound,
    bg: 'var(--color-surface-soft)',
    color: 'var(--color-sage)'
  }
])

const TOPIC_COLORS = ['#9C3A31', '#B08D57', '#3F5B72', '#4A6B52', '#7C7264', '#8A6A38', '#C97A6E']

function makeBar(el, data) {
  if (!el) return
  if (!data.length) {
    const chart = echarts.init(el)
    chart.setOption(emptyOption('暂无数据'))
    charts.push(chart)
    return
  }
  const chart = echarts.init(el)
  chart.setOption({
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    grid: { left: 40, right: 20, top: 24, bottom: 40 },
    xAxis: {
      type: 'category',
      data: data.map(d => d.name),
      axisLine: { lineStyle: { color: '#EAE2D6' } },
      axisLabel: { color: '#7C7264', interval: 0 }
    },
    yAxis: {
      type: 'value',
      minInterval: 1,
      axisLine: { show: false },
      axisTick: { show: false },
      splitLine: { lineStyle: { color: '#EAE2D6', type: 'dashed' } },
      axisLabel: { color: '#7C7264' }
    },
    series: [{
      type: 'bar',
      barWidth: '42%',
      data: data.map(d => d.value),
      itemStyle: {
        borderRadius: [4, 4, 0, 0],
        color: '#9C3A31'
      },
      emphasis: { itemStyle: { color: '#7E2E27' } }
    }]
  })
  charts.push(chart)
}

function emptyOption(text) {
  return {
    graphic: {
      type: 'text',
      left: 'center',
      top: 'middle',
      style: { text, fill: '#A79B8B', fontSize: 13, fontFamily: 'PingFang SC, Microsoft YaHei, sans-serif' }
    }
  }
}

function makeTrendLine(el, data) {
  if (!el) return
  const total = data.reduce((sum, d) => sum + (d.value || 0), 0)
  if (!data.length || total === 0) {
    const chart = echarts.init(el)
    chart.setOption(emptyOption('暂无提问记录'))
    charts.push(chart)
    return
  }
  const chart = echarts.init(el)
  chart.setOption({
    tooltip: { trigger: 'axis' },
    grid: { left: 40, right: 20, top: 24, bottom: 40 },
    xAxis: {
      type: 'category',
      boundaryGap: false,
      data: data.map(d => d.date),
      axisLine: { lineStyle: { color: '#EAE2D6' } },
      axisLabel: { color: '#7C7264' }
    },
    yAxis: {
      type: 'value',
      minInterval: 1,
      axisLine: { show: false },
      axisTick: { show: false },
      splitLine: { lineStyle: { color: '#EAE2D6', type: 'dashed' } },
      axisLabel: { color: '#7C7264' }
    },
    series: [{
      name: '提问次数',
      type: 'line',
      data: data.map(d => d.value),
      smooth: true,
      symbol: 'circle',
      symbolSize: 6,
      lineStyle: { color: '#9C3A31', width: 3 },
      itemStyle: { color: '#9C3A31' },
      areaStyle: {
        color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
          { offset: 0, color: 'rgba(156, 58, 49, 0.35)' },
          { offset: 1, color: 'rgba(156, 58, 49, 0.02)' }
        ])
      }
    }]
  })
  charts.push(chart)
}

function renderCharts() {
  const o = overview.value
  makeBar(docChartRef.value, o.doc_dist || [])
  makeBar(topicChartRef.value, o.question_topic_dist || [])
  makeTrendLine(trendChartRef.value, o.daily_trend || [])
}

async function fetchOverview() {
  loading.value = true
  try {
    overview.value = await adminApi.getOverview()
    loaded.value = true
    await nextTick()
    renderCharts()
  } catch (err) {
    console.error('获取看板数据失败:', err)
  } finally {
    loading.value = false
  }
}

function handleResize() {
  charts.forEach(c => c.resize())
}

onMounted(async () => {
  await fetchOverview()
  window.addEventListener('resize', handleResize)
})

onUnmounted(() => {
  window.removeEventListener('resize', handleResize)
  charts.forEach(c => c.dispose())
  charts.length = 0
})
</script>

<style scoped lang="scss">
.dashboard {
  .page-header {
    margin-bottom: 24px;

    .page-title {
      font-size: 22px;
      font-weight: 600;
      color: var(--color-text-primary);
    }

    .page-subtitle {
      margin-top: 4px;
      font-size: 13px;
      color: var(--color-text-secondary);
    }
  }

  .stats-grid {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 0;
    margin-bottom: 24px;
    border: 1px solid var(--color-border);
    border-radius: var(--radius-md);
    background: var(--color-surface);
    overflow: hidden;
  }

  .stat-card {
    display: flex;
    align-items: center;
    gap: 14px;
    padding: 18px 20px;
    background: transparent;
    border: none;
    border-left: 1px solid var(--color-border);
    border-radius: 0;
    box-shadow: none;
    transition: background-color var(--motion-fast) var(--ease-standard);

    &.clickable {
      cursor: pointer;
      &:hover, &:focus-visible {
        background: var(--color-surface-soft);
      }
    }
  }
  .stats-grid > .stat-card:first-child { border-left: none; }

  .stat-icon {
    flex-shrink: 0;
    width: 48px;
    height: 48px;
    border-radius: var(--radius-md);
    display: flex;
    align-items: center;
    justify-content: center;
  }

  .stat-info {
    flex: 1;
    min-width: 0;
  }

  .stat-value {
    font-size: 28px;
    font-weight: 700;
    color: var(--color-text-primary);
    line-height: 1.2;
  }

  .stat-label {
    margin-top: 4px;
    font-size: 13px;
    color: var(--color-text-secondary);
  }

  .chart-row {
    display: grid !important;
    grid-template-columns: repeat(auto-fit, minmax(340px, 1fr));
    gap: 20px;
    margin: 0 0 20px !important;

    :deep(.el-col) {
      max-width: none;
      flex: none;
      width: 100%;
      padding: 0 !important;
    }
  }

  .section-card {
    background: var(--color-surface);
    border: 1px solid var(--color-border);
    border-radius: var(--radius-md);
    box-shadow: none;
    padding: 18px 20px;
    margin-bottom: 0;
  }

  .section-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    margin-bottom: 16px;
    padding-bottom: 12px;
    border-bottom: 1px solid var(--color-border);
  }

  .section-title {
    font-size: 15px;
    font-weight: 600;
    color: var(--color-text-primary);
  }

  .chart-box {
    height: clamp(240px, 26vh, 320px);
  }

  .today-grid {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 0;
    border: 1px solid var(--color-border);
    border-radius: var(--radius-sm);
    overflow: hidden;
  }

  .today-item {
    padding: 18px;
    text-align: center;
    background: transparent;
    border-left: 1px solid var(--color-border);
    border-radius: 0;

    &:first-child { border-left: none; }

    .today-value {
      font-family: var(--font-serif);
      font-size: 26px;
      font-weight: var(--weight-semibold);
      color: var(--color-primary);
      font-variant-numeric: tabular-nums;
    }

    .today-label {
      margin-top: 4px;
      font-size: 12px;
      color: var(--color-text-secondary);
    }
  }

  .empty-state {
    padding: 60px 0;
    display: flex;
    justify-content: center;
  }
}
</style>
