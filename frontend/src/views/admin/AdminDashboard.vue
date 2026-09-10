<template>
  <div>
    <!-- KPI Cards -->
    <el-row :gutter="16" class="mb-24">
      <el-col :xs="12" :sm="6" v-for="card in kpiCards" :key="card.title">
        <el-card shadow="hover" class="kpi-card">
          <div class="kpi-value">{{ card.value }}</div>
          <div class="kpi-label">{{ card.title }}</div>
        </el-card>
      </el-col>
    </el-row>

    <!-- Charts Row -->
    <el-row :gutter="16" class="mb-24">
      <el-col :xs="24" :lg="16">
        <el-card shadow="never">
          <template #header><span>响应延时趋势（近7天）</span></template>
          <div ref="latencyChartRef" style="height:280px"></div>
        </el-card>
      </el-col>
      <el-col :xs="24" :lg="8">
        <el-card shadow="never">
          <template #header><span>超时占比</span></template>
          <div ref="timeoutChartRef" style="height:280px"></div>
        </el-card>
      </el-col>
    </el-row>

    <!-- Bottom Row -->
    <el-row :gutter="16">
      <el-col :xs="24" :lg="12">
        <el-card shadow="never">
          <template #header><span>违规拦截统计</span></template>
          <div ref="violationChartRef" style="height:220px"></div>
        </el-card>
      </el-col>
      <el-col :xs="24" :lg="12">
        <el-card shadow="never">
          <template #header><span>最新告警通知</span></template>
          <div class="alerts-list">
            <div v-for="alert in alerts" :key="alert.id" class="alert-item">
              <el-tag :type="alert.level === 'error' ? 'danger' : alert.level === 'warning' ? 'warning' : 'info'" size="small">
                {{ alert.level }}
              </el-tag>
              <span class="alert-message">{{ alert.message }}</span>
              <span class="alert-time">{{ alert.time }}</span>
            </div>
          </div>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted } from 'vue'
import * as echarts from 'echarts'
import { adminAPI } from '@/api/modules'

const kpiCards = ref([])
const latencyChartRef = ref(null)
const timeoutChartRef = ref(null)
const violationChartRef = ref(null)
const alerts = ref([])
let latencyChart, timeoutChart, violationChart

async function loadMetrics() {
  try {
    const m = await adminAPI.performanceMetrics()
    kpiCards.value = [
      { title: '注册用户数', value: m.total_users, color: '#4CAF50' },
      { title: '菜谱总量', value: m.total_recipes, color: '#2196F3' },
      { title: '平均响应延时', value: `${m.avg_latency_ms}ms`, color: m.avg_latency_ms > 5000 ? '#f44336' : '#4CAF50' },
      { title: '24h违规拦截', value: m.violation_count_24h, color: '#ff9800' },
    ]
    alerts.value = [
      { id: 1, level: 'warning', message: '检测到需求冲突案例', time: '2分钟前' },
      { id: 2, level: 'error', message: 'API超时请求: session-s03', time: '15分钟前' },
      { id: 3, level: 'info', message: '新注册用户: test_user_01', time: '1小时前' },
    ]
  } catch (e) { /* silent */ }
}

function initCharts() {
  // Latency trend (mock data for now)
  if (latencyChartRef.value) {
    latencyChart = echarts.init(latencyChartRef.value)
    latencyChart.setOption({
      tooltip: { trigger: 'axis' },
      legend: { data: ['首Token延迟', '端到端延迟'] },
      xAxis: { type: 'category', data: ['周一','周二','周三','周四','周五','周六','周日'] },
      yAxis: { type: 'value', name: 'ms' },
      series: [
        { name: '首Token延迟', type: 'line', smooth: true, data: [800, 650, 900, 720, 680, 550, 600], areaStyle: { opacity: 0.2 } },
        { name: '端到端延迟', type: 'line', smooth: true, data: [3200, 2800, 4100, 3500, 2900, 2600, 3000], areaStyle: { opacity: 0.2 } },
      ],
    })
  }
  // Timeout pie
  if (timeoutChartRef.value) {
    timeoutChart = echarts.init(timeoutChartRef.value)
    timeoutChart.setOption({
      tooltip: { trigger: 'item' },
      legend: { bottom: 0 },
      series: [{
        type: 'pie', radius: ['40%', '70%'],
        data: [
          { value: 85, name: '优秀(<2s)' },
          { value: 10, name: '合格(2-5s)' },
          { value: 4, name: '超时(>5s)' },
          { value: 1, name: '严重超时(>15s)' },
        ],
        label: { formatter: '{b}\n{d}%' },
      }],
    })
  }
  // Violations bar
  if (violationChartRef.value) {
    violationChart = echarts.init(violationChartRef.value)
    violationChart.setOption({
      tooltip: { trigger: 'axis' },
      xAxis: { type: 'category', data: ['过敏原', '禁忌食材', '菜谱不存在', '营养异常'] },
      yAxis: { type: 'value' },
      series: [{ type: 'bar', data: [12, 8, 3, 2], itemStyle: { color: '#ff9800' } }],
    })
  }
}

onMounted(() => { loadMetrics(); initCharts() })
onUnmounted(() => {
  latencyChart?.dispose()
  timeoutChart?.dispose()
  violationChart?.dispose()
})
</script>

<style scoped>
.kpi-card { text-align: center; padding: 8px; }
.kpi-value { font-size: 32px; font-weight: 700; }
.kpi-label { font-size: 13px; color: var(--color-text-muted); margin-top: 4px; }
.alerts-list { max-height: 200px; overflow-y: auto; }
.alert-item { display: flex; align-items: center; gap: 8px; padding: 8px 0; border-bottom: 1px solid var(--border-color); font-size: 13px; }
.alert-item:last-child { border-bottom: none; }
.alert-message { flex: 1; }
.alert-time { font-size: 11px; color: var(--color-text-muted); }
</style>
