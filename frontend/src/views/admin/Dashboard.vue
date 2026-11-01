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
    color: 'var(--color-primary)',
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

const TOPIC_COLORS = ['#C23B2E', '#D4A24C', '#3E8E5A', '#4A7FC1', '#7B5CD6', '#B7791F', '#8A97A5']

function makeBar(el, data) {
  if (!el || !data.length) return
  const chart = echarts.init(el)
  chart.setOption({
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    grid: { left: 40, right: 20, top: 24, bottom: 40 },
    xAxis: {
      type: 'category',
      data: data.map(d => d.name),
      axisLine: { lineStyle: { color: 'var(--color-border)' } },
      axisLabel: { color: 'var(--color-text-secondary)', interval: 0 }
    },
    yAxis: {
      type: 'value',
      minInterval: 1,
      axisLine: { show: false },
      axisTick: { show: false },
      splitLine: { lineStyle: { color: 'var(--color-border)', type: 'dashed' } },
      axisLabel: { color: 'var(--color-text-secondary)' }
    },
    series: [{
      type: 'bar',
      barWidth: '42%',
      data: data.map(d => d.value),
      itemStyle: {
        borderRadius: [6, 6, 0, 0],
        color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
          { offset: 0, color: '#C23B2E' },
          { offset: 1, color: '#E8B4A8' }
        ])
      }
    }]
  })
  charts.push(chart)
}

function makeTrendLine(el, data) {
  if (!el || !data.length) return
  const chart = echarts.init(el)
  chart.setOption({
    tooltip: { trigger: 'axis' },
    grid: { left: 40, right: 20, top: 24, bottom: 40 },
    xAxis: {
      type: 'category',
      boundaryGap: false,
      data: data.map(d => d.date),
      axisLine: { lineStyle: { color: 'var(--color-border)' } },
      axisLabel: { color: 'var(--color-text-secondary)' }
    },
    yAxis: {
      type: 'value',
      minInterval: 1,
      axisLine: { show: false },
      axisTick: { show: false },
      splitLine: { lineStyle: { color: 'var(--color-border)', type: 'dashed' } },
      axisLabel: { color: 'var(--color-text-secondary)' }
    },
    series: [{
      name: '提问次数',
      type: 'line',
      data: data.map(d => d.value),
      smooth: true,
      symbol: 'circle',
      symbolSize: 6,
      lineStyle: { color: '#C23B2E', width: 3 },
      itemStyle: { color: '#C23B2E' },
      areaStyle: {
        color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
          { offset: 0, color: 'rgba(194, 59, 46, 0.35)' },
          { offset: 1, color: 'rgba(194, 59, 46, 0.02)' }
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
    grid-template-columns: repeat(4, 1fr);
    gap: 20px;
    margin-bottom: 24px;
  }

  .stat-card {
    display: flex;
    align-items: center;
    gap: 16px;
    padding: 20px 22px;
    background: var(--color-card);
    border: 1px solid var(--color-border);
    border-radius: var(--radius-md);
    box-shadow: var(--shadow-card);
    transition: box-shadow 0.25s ease, transform 0.25s ease;

    &.clickable {
      cursor: pointer;
      &:hover, &:focus-visible {
        box-shadow: var(--shadow-card-hover);
        transform: translateY(-2px);
        border-color: var(--color-primary-200);
      }
    }
  }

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
    margin-bottom: 20px;
  }

  .section-card {
    background: var(--color-card);
    border: 1px solid var(--color-border);
    border-radius: var(--radius-md);
    box-shadow: var(--shadow-card);
    padding: 20px 22px;
    margin-bottom: 20px;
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
    height: 300px;
  }

  .today-grid {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 16px;
  }

  .today-item {
    padding: 18px;
    text-align: center;
    background: var(--color-surface-soft);
    border-radius: var(--radius-sm);

    .today-value {
      font-size: 26px;
      font-weight: 700;
      color: var(--color-primary);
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
