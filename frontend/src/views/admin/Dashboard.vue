<template>
  <div class="dashboard">
    <div class="page-header">
      <div class="page-title">数据仪表盘</div>
      <div class="page-subtitle">系统运行状态概览</div>
    </div>

    <div v-if="statCards.length" v-loading="loading" class="stats-grid">
      <div v-for="card in statCards" :key="card.key" class="stat-card">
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
      <el-col :span="14">
        <div class="section-card">
          <div class="section-header">
            <span class="section-title">性能趋势</span>
          </div>
          <div ref="chartRef" class="chart-box"></div>
        </div>
      </el-col>
      <el-col :span="10">
        <div class="section-card">
          <div class="section-header">
            <span class="section-title">实时监控</span>
          </div>
          <div class="monitor-list">
            <div class="monitor-item">
              <div class="monitor-icon violation">
                <el-icon><Warning /></el-icon>
              </div>
              <div class="monitor-detail">
                <div class="monitor-value">{{ metrics.violation_count_24h }}</div>
                <div class="monitor-label">24h 违规拦截数</div>
              </div>
            </div>
            <div class="monitor-item">
              <div class="monitor-icon session">
                <el-icon><Connection /></el-icon>
              </div>
              <div class="monitor-detail">
                <div class="monitor-value">{{ metrics.active_sessions_24h }}</div>
                <div class="monitor-label">24h 活跃会话</div>
              </div>
            </div>
            <div class="monitor-item">
              <div class="monitor-icon latency">
                <el-icon><Timer /></el-icon>
              </div>
              <div class="monitor-detail">
                <div class="monitor-value">{{ metrics.avg_latency_ms }} ms</div>
                <div class="monitor-label">平均响应时延</div>
              </div>
            </div>
          </div>
        </div>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, onUnmounted, nextTick } from 'vue'
import adminApi from '@/api/admin'
import * as echarts from 'echarts'
import {
  User,
  Document,
  Timer,
  Warning,
  Connection
} from '@element-plus/icons-vue'

const loading = ref(true)
const chartRef = ref(null)
let chartInstance = null

const metrics = ref({
  total_users: 0,
  total_knowledge_docs: 0,
  total_conversations: 0,
  avg_latency_ms: 0,
  violation_count_24h: 0,
  active_sessions_24h: 0
})

const statCards = computed(() => [
  {
    key: 'total_users',
    label: '总用户数',
    value: metrics.value.total_users,
    icon: User,
    bg: 'var(--color-primary-50)',
    color: 'var(--color-primary)'
  },
  {
    key: 'total_knowledge_docs',
    label: '知识库文档',
    value: metrics.value.total_knowledge_docs,
    icon: Document,
    bg: 'var(--color-primary-100)',
    color: 'var(--color-primary-700)'
  },
  {
    key: 'total_conversations',
    label: '对话总数',
    value: metrics.value.total_conversations,
    icon: Document,
    bg: 'var(--color-mint)',
    color: 'var(--color-primary-700)'
  },
  {
    key: 'avg_latency_ms',
    label: '平均响应 (ms)',
    value: metrics.value.avg_latency_ms,
    icon: Timer,
    bg: 'var(--color-surface-soft)',
    color: 'var(--color-sage)'
  }
])

async function fetchMetrics() {
  loading.value = true
  try {
    const res = await adminApi.getPerformanceMetrics()
    metrics.value = {
      total_users: res.total_users ?? 0,
      total_knowledge_docs: res.total_knowledge_docs ?? 0,
      total_conversations: res.total_conversations ?? 0,
      avg_latency_ms: res.avg_latency_ms ?? 0,
      violation_count_24h: res.violation_count_24h ?? 0,
      active_sessions_24h: res.active_sessions_24h ?? 0
    }
  } catch (err) {
    console.error('获取性能指标失败:', err)
  } finally {
    loading.value = false
  }
}

function initChart() {
  if (!chartRef.value) return
  chartInstance = echarts.init(chartRef.value)
  chartInstance.setOption({
    tooltip: {
      trigger: 'axis',
      backgroundColor: 'var(--color-surface)',
      borderColor: 'var(--color-border)',
      textStyle: { color: 'var(--color-text)' }
    },
    grid: { left: 50, right: 20, top: 20, bottom: 40 },
    xAxis: {
      type: 'category',
      boundaryGap: false,
      data: ['周一', '周二', '周三', '周四', '周五', '周六', '周日'],
      axisLine: { lineStyle: { color: 'var(--color-border)' } },
      axisLabel: { color: 'var(--color-text-secondary)' }
    },
    yAxis: {
      type: 'value',
      axisLine: { show: false },
      axisTick: { show: false },
      splitLine: { lineStyle: { color: 'var(--color-border)', type: 'dashed' } },
      axisLabel: { color: 'var(--color-text-secondary)' }
    },
    series: [
      {
        name: '响应时延 (ms)',
        type: 'line',
        data: [120, 132, 101, 134, 90, 230, 210],
        smooth: true,
        symbol: 'circle',
        symbolSize: 6,
        lineStyle: { color: 'var(--color-primary)', width: 3 },
        itemStyle: { color: 'var(--color-primary)' },
        areaStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: 'rgba(31, 169, 113, 0.35)' },
            { offset: 1, color: 'rgba(31, 169, 113, 0.02)' }
          ])
        }
      }
    ]
  })
}

function handleResize() {
  chartInstance?.resize()
}

onMounted(async () => {
  await fetchMetrics()
  await nextTick()
  initChart()
  window.addEventListener('resize', handleResize)
})

onUnmounted(() => {
  window.removeEventListener('resize', handleResize)
  chartInstance?.dispose()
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

    &:hover {
      box-shadow: var(--shadow-card-hover);
      transform: translateY(-2px);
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
    height: 320px;
  }

  .monitor-list {
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  .monitor-item {
    display: flex;
    align-items: center;
    gap: 14px;
    padding: 16px;
    background: var(--color-surface-soft);
    border-radius: var(--radius-sm);
  }

  .monitor-icon {
    width: 44px;
    height: 44px;
    border-radius: var(--radius-sm);
    display: flex;
    align-items: center;
    justify-content: center;

    &.violation {
      background: rgba(229, 99, 106, 0.12);
      color: var(--color-danger);
    }

    &.session {
      background: var(--color-primary-50);
      color: var(--color-primary);
    }

    &.latency {
      background: rgba(109, 185, 214, 0.12);
      color: var(--color-info);
    }
  }

  .monitor-detail {
    .monitor-value {
      font-size: 22px;
      font-weight: 700;
      color: var(--color-text-primary);
    }

    .monitor-label {
      font-size: 12px;
      color: var(--color-text-secondary);
      margin-top: 2px;
    }
  }

  .empty-state {
    padding: 60px 0;
    display: flex;
    justify-content: center;
  }
}
</style>