<template>
  <div class="log-audit">
    <div class="page-header">
      <div class="page-title">日志审计</div>
      <div class="page-subtitle">查看系统操作日志、违规拦截记录与关键事件追踪</div>
    </div>

    <div class="page-card">
      <div class="filter-bar">
        <div class="filter-group">
          <div class="filter-item">
            <label class="filter-label">日志级别</label>
            <el-select
              v-model="filterForm.level"
              placeholder="全部级别"
              clearable
              class="filter-select"
            >
              <el-option label="INFO 信息" value="info" />
              <el-option label="WARNING 警告" value="warning" />
              <el-option label="ERROR 错误" value="error" />
            </el-select>
          </div>

          <div class="filter-item">
            <label class="filter-label">类别</label>
            <el-select
              v-model="filterForm.category"
              placeholder="全部类别"
              clearable
              class="filter-select"
            >
              <el-option label="用户管理" value="user_freeze" />
              <el-option label="管理员操作" value="admin_action" />
              <el-option label="违规拦截" value="violation_intercept" />
              <el-option label="知识库管理" value="knowledge_manage" />
              <el-option label="知识库预警" value="kb_health" />
              <el-option label="知识库质检" value="kb_quality" />
              <el-option label="数据导入" value="data_import" />
            </el-select>
          </div>

          <div class="filter-item">
            <label class="filter-label">关键词</label>
            <el-input
              v-model="filterForm.keyword"
              placeholder="搜索消息或操作人"
              clearable
              class="filter-input"
              @keyup.enter="handleSearch"
            >
              <template #prefix>
                <el-icon><Search /></el-icon>
              </template>
            </el-input>
          </div>
        </div>

        <div class="filter-actions">
          <el-button type="primary" @click="handleSearch">
            <el-icon class="btn-icon"><Search /></el-icon>
            搜索
          </el-button>
          <el-button @click="resetFilter">
            <el-icon class="btn-icon"><RefreshLeft /></el-icon>
            重置
          </el-button>
        </div>
      </div>

      <el-table
        v-loading="tableLoading"
        :data="logs"
        stripe
        border
        style="margin-top: 16px;"
        :header-cell-style="{ background: 'var(--color-surface-muted)', color: 'var(--color-text-regular)' }"
      >
        <el-table-column prop="id" label="ID" width="86" align="center">
          <template #default="{ row }">
            <el-tooltip :content="row.id" placement="top" :show-after="300">
              <span class="id-cell">{{ shortId(row.id) }}</span>
            </el-tooltip>
          </template>
        </el-table-column>
        <el-table-column prop="level" label="级别" width="100" align="center">
          <template #default="{ row }">
            <el-tag :type="levelType[row.level]" effect="dark" size="small">
              {{ levelLabel(row.level) }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="category" label="类别" width="130">
          <template #default="{ row }">
            <el-tag size="small" effect="plain">{{ categoryLabel(row.category) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="message" label="消息内容" min-width="240" show-overflow-tooltip>
          <template #default="{ row }">
            <span class="log-message">{{ row.message }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="actor_id" label="操作人" width="120">
          <template #default="{ row }">
            <div v-if="row.actor_id" class="actor-cell">
              <el-avatar :size="24" class="actor-avatar">
                {{ actorInitial(row.actor_name || row.actor_id) }}
              </el-avatar>
              <span class="actor-name">{{ row.actor_name || row.actor_id }}</span>
            </div>
            <span v-else class="empty-hint">系统</span>
          </template>
        </el-table-column>
        <el-table-column prop="created_at" label="时间" width="170">
          <template #default="{ row }">
            <span class="time-cell">{{ formatDateTime(row.created_at) }}</span>
          </template>
        </el-table-column>
        <el-table-column prop="detail" label="详情" min-width="180" show-overflow-tooltip>
          <template #default="{ row }">
            <span v-if="row.detail" class="detail-cell">{{ row.detail }}</span>
            <span v-else class="empty-hint">-</span>
          </template>
        </el-table-column>

        <template #empty>
          <el-empty v-if="!tableLoading" description="暂无日志记录" />
        </template>
      </el-table>

      <div class="pagination-wrap">
        <el-pagination
          v-model:current-page="currentPage"
          v-model:page-size="pageSize"
          :total="total"
          :page-sizes="[10, 20, 50, 100]"
          layout="total, sizes, prev, pager, next, jumper"
          background
          @change="fetchLogs"
          @size-change="fetchLogs"
        />
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { Search, RefreshLeft } from '@element-plus/icons-vue'
import adminApi from '@/api/admin'
import { formatDateTime } from '@/utils/format'

const logs = ref([])
const total = ref(0)
const currentPage = ref(1)
const pageSize = ref(20)
const tableLoading = ref(false)

const filterForm = ref({
  level: '',
  category: '',
  keyword: ''
})

const levelType = {
  info: 'info',
  warning: 'warning',
  error: 'danger'
}

function levelLabel(level) {
  const map = { info: 'INFO', warning: 'WARN', error: 'ERROR' }
  return map[level] || (level ? level.toUpperCase() : '-')
}

function shortId(id) {
  if (!id) return '-'
  return id.length > 10 ? id.slice(0, 10) + '…' : id
}

function categoryLabel(cat) {
  const map = {
    user_freeze: '用户管理',
    admin_action: '管理员操作',
    violation_intercept: '违规拦截',
    knowledge_manage: '知识库管理',
    kb_health: '知识库预警',
    kb_quality: '知识库质检',
    data_import: '数据导入'
  }
  return map[cat] || cat || '-'
}

function actorInitial(name) {
  if (!name) return '?'
  return String(name).charAt(0).toUpperCase()
}

async function fetchLogs() {
  tableLoading.value = true
  try {
    const params = {
      page: currentPage.value,
      page_size: pageSize.value
    }
    if (filterForm.value.level) {
      params.level = filterForm.value.level
    }
    if (filterForm.value.category) {
      params.category = filterForm.value.category
    }
    if (filterForm.value.keyword?.trim()) {
      params.keyword = filterForm.value.keyword.trim()
    }
    const res = await adminApi.getAuditLogs(params)
    logs.value = res.items || []
    total.value = res.total || 0
  } catch (err) {
    console.error('获取日志失败:', err)
    logs.value = []
    total.value = 0
  } finally {
    tableLoading.value = false
  }
}

function handleSearch() {
  currentPage.value = 1
  fetchLogs()
}

function resetFilter() {
  filterForm.value = { level: '', category: '', keyword: '' }
  currentPage.value = 1
  fetchLogs()
}

onMounted(() => {
  fetchLogs()
})
</script>

<style scoped lang="scss">
.log-audit {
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

  .page-card {
    background: var(--color-card);
    border: 1px solid var(--color-border);
    border-radius: var(--radius-md);
    box-shadow: var(--shadow-card);
    padding: 20px 22px;
  }

  .filter-bar {
    display: flex;
    align-items: flex-end;
    justify-content: space-between;
    gap: 16px;
    flex-wrap: wrap;
    padding-bottom: 16px;
    border-bottom: 1px solid var(--color-border);
  }

  .filter-group {
    display: flex;
    align-items: flex-end;
    gap: 16px;
    flex-wrap: wrap;
  }

  .filter-item {
    display: flex;
    flex-direction: column;
    gap: 6px;

    .filter-label {
      font-size: 12px;
      font-weight: 500;
      color: var(--color-text-regular);
    }
  }

  .filter-select {
    width: 160px;
  }

  .filter-input {
    width: 220px;
  }

  .filter-actions {
    display: flex;
    gap: 8px;

    .btn-icon {
      margin-right: 4px;
    }
  }

  .log-message {
    color: var(--color-text-primary);
    font-size: 13px;
  }

  .actor-cell {
    display: flex;
    align-items: center;
    gap: 8px;

    .actor-avatar {
      background: var(--color-primary-50);
      color: var(--color-primary);
      font-size: 11px;
      font-weight: 600;
    }

    .actor-name {
      font-size: 13px;
      color: var(--color-text-regular);
    }
  }

  .time-cell {
    font-size: 12px;
    color: var(--color-text-secondary);
    font-variant-numeric: tabular-nums;
  }

  .id-cell {
  font-family: var(--font-mono, monospace);
  font-size: 12px;
  color: var(--color-text-muted);
  display: inline-block;
  max-width: 76px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  vertical-align: middle;
  cursor: default;
}

.detail-cell {
    font-size: 12px;
    color: var(--color-text-secondary);
  }

  .empty-hint {
    color: var(--color-text-muted);
    font-size: 12px;
  }

  .pagination-wrap {
    margin-top: 20px;
    display: flex;
    justify-content: flex-end;
  }
}
</style>