<template>
  <div>
    <el-card shadow="never">
      <template #header><span>审计日志</span></template>

      <el-form :inline="true" class="mb-16">
        <el-form-item label="级别">
          <el-select v-model="filters.level" placeholder="全部" clearable style="width:120px">
            <el-option label="INFO" value="info" />
            <el-option label="WARNING" value="warning" />
            <el-option label="ERROR" value="error" />
          </el-select>
        </el-form-item>
        <el-form-item label="类别">
          <el-select v-model="filters.category" placeholder="全部" clearable style="width:140px">
            <el-option label="对话" value="dialog" />
            <el-option label="菜谱调用" value="recipe_call" />
            <el-option label="违规拦截" value="violation_intercept" />
            <el-option label="慢请求" value="slow_request" />
            <el-option label="管理员操作" value="admin_action" />
          </el-select>
        </el-form-item>
        <el-form-item label="时间范围">
          <el-date-picker v-model="dateRange" type="daterange" range-separator="至" start-placeholder="开始" end-placeholder="结束" style="width:240px" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="loadLogs">查询</el-button>
          <el-button @click="exportLogs">导出CSV</el-button>
        </el-form-item>
      </el-form>

      <el-table :data="logs" stripe max-height="500">
        <el-table-column prop="created_at" label="时间" width="160" />
        <el-table-column prop="actor_id" label="操作者" width="120" />
        <el-table-column prop="level" label="级别" width="80">
          <template #default="{ row }">
            <el-tag :type="row.level === 'error' ? 'danger' : row.level === 'warning' ? 'warning' : 'info'" size="small">
              {{ row.level }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="category" label="类别" width="120">
          <template #default="{ row }">
            <el-tag size="small">{{ row.category }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="message" label="消息" min-width="200" show-overflow-tooltip />
        <el-table-column label="详情" min-width="150">
          <template #default="{ row }">
            <el-button size="small" text @click="showDetail(row)">{{ row.detail ? '查看' : '无' }}</el-button>
          </template>
        </el-table-column>
      </el-table>

      <el-pagination v-if="total > pageSize" layout="prev, pager, next" :total="total"
                     :page-size="pageSize" v-model:current-page="page" @current-change="loadLogs" class="mt-16" />
    </el-card>

    <el-dialog v-model="detailVisible" title="日志详情" width="500px">
      <pre class="detail-text">{{ selectedLog?.detail || '暂无详情' }}</pre>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { adminAPI } from '@/api/modules'

const logs = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(20)
const filters = ref({ level: null, category: null })
const dateRange = ref(null)
const detailVisible = ref(false)
const selectedLog = ref(null)

async function loadLogs() {
  const params = { page: page.value, page_size: pageSize.value }
  if (filters.value.level) params.level = filters.value.level
  if (filters.value.category) params.category = filters.value.category
  if (dateRange.value?.[0]) params.start_time = dateRange.value[0].toISOString()
  if (dateRange.value?.[1]) params.end_time = dateRange.value[1].toISOString()

  const res = await adminAPI.auditLogs(params)
  logs.value = res.items || []
  total.value = res.total || 0
}

function showDetail(row) { selectedLog.value = row; detailVisible.value = true }

function exportLogs() {
  const csv = [
    ['时间', '操作者', '级别', '类别', '消息'].join(','),
    ...logs.value.map(l => [l.created_at, l.actor_id, l.level, l.category, `"${l.message}"`.replace(/"/g, '""')].join(','))
  ].join('\n')
  const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url; a.download = `audit_log_${new Date().toISOString().slice(0, 10)}.csv`
  a.click()
}

onMounted(loadLogs)
</script>

<style scoped>
.detail-text { background: #f5f5f5; padding: 12px; border-radius: 4px; font-size: 13px; max-height: 400px; overflow-y: auto; white-space: pre-wrap; word-break: break-all; }
</style>
