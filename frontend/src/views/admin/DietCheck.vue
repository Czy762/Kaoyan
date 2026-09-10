<template>
  <div class="diet-check">
    <div class="page-header">
      <div class="page-title">膳食合规抽检</div>
      <div class="page-subtitle">对生成的膳食方案进行合规性检查，识别过敏原和禁忌冲突</div>
    </div>

    <div class="page-card">
      <div class="card-toolbar">
        <el-select
          v-model="form.plan_id"
          filterable
          placeholder="选择膳食方案"
          class="plan-select"
          :loading="planLoading"
          @change="onPlanChange"
        >
          <el-option
            v-for="plan in planList"
            :key="plan.id"
            :label="formatPlanLabel(plan)"
            :value="plan.id"
          />
        </el-select>
        <el-button
          type="primary"
          :disabled="!form.plan_id"
          :loading="checking"
          @click="checkCompliance"
        >
          <el-icon class="btn-icon"><CircleCheck /></el-icon>
          检查合规性
        </el-button>
        <el-button @click="resetAll">重置</el-button>
      </div>

      <div v-if="result" class="result-section">
        <el-alert
          :title="result.compliant ? '方案合规 ✓' : '发现违规项'"
          :type="result.compliant ? 'success' : 'error'"
          :closable="false"
          show-icon
          class="result-alert"
        >
          <template v-if="!result.compliant" #default>
            共检测到 <strong>{{ result.issues?.length || 0 }}</strong> 项问题
          </template>
        </el-alert>

        <div v-if="!result.compliant && result.issues?.length" class="issues-section">
          <div class="section-title">违规问题详情</div>
          <el-table
            :data="result.issues"
            stripe
            border
            :header-cell-style="{ background: '#F4FAF6', color: 'var(--color-text-regular)' }"
          >
            <el-table-column type="index" label="#" width="50" />
            <el-table-column prop="dish_id" label="菜品ID" width="100" />
            <el-table-column prop="dish_name" label="菜品名称" min-width="120" show-overflow-tooltip>
              <template #default="{ row }">
                <span v-if="row.dish_name">{{ row.dish_name }}</span>
                <span v-else class="empty-hint">-</span>
              </template>
            </el-table-column>
            <el-table-column prop="ingredient" label="违规食材" min-width="120" show-overflow-tooltip>
              <template #default="{ row }">
                <el-tag type="danger" effect="light" size="small">{{ row.ingredient }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="allergen" label="过敏原/禁忌" width="140">
              <template #default="{ row }">
                <el-tag :type="allergenTagType(row.allergen)" effect="plain" size="small">
                  {{ row.allergen }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="issue" label="问题描述" min-width="200" show-overflow-tooltip>
              <template #default="{ row }">
                <span :class="['issue-text', issueClass(row.issue_type)]">{{ row.issue }}</span>
              </template>
            </el-table-column>
            <el-table-column prop="severity" label="严重程度" width="100">
              <template #default="{ row }">
                <el-tag :type="severityType(row.severity)" effect="dark" size="small">
                  {{ severityLabel(row.severity) }}
                </el-tag>
              </template>
            </el-table-column>
          </el-table>
        </div>
      </div>

      <el-empty
        v-if="!result && !checking"
        description="请选择膳食方案并点击检查"
        :image-size="120"
      >
        <template #image>
          <div class="empty-icon">🥗</div>
        </template>
      </el-empty>
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { CircleCheck } from '@element-plus/icons-vue'
import adminApi from '@/api/admin'
import dietApi from '@/api/diet'
import { ElMessage } from 'element-plus'

const form = ref({ plan_id: '' })
const result = ref(null)
const planList = ref([])
const planLoading = ref(false)
const checking = ref(false)

function formatPlanLabel(plan) {
  const id = plan.id || plan.plan_id || '未知'
  const name = plan.name || plan.plan_name || plan.title || ''
  const user = plan.owner_name || plan.user_name || plan.username || ''
  const date = plan.created_at ? new Date(plan.created_at).toLocaleDateString('zh-CN') : ''
  const parts = [`#${id}`]
  if (name) parts.push(name)
  if (user) parts.push(`· ${user}`)
  if (date) parts.push(`· ${date}`)
  return parts.join(' ')
}

function onPlanChange() {
  result.value = null
}

function allergenTagType(allergen) {
  const map = {
    '花生': 'danger', '海鲜': 'danger', '坚果': 'danger',
    '鸡蛋': 'warning', '牛奶': 'warning', '大豆': 'warning',
    '小麦': 'warning', '芝麻': 'warning'
  }
  return map[allergen] || ''
}

function issueClass(type) {
  if (type === 'allergen') return 'issue-danger'
  if (type === 'chronic') return 'issue-warning'
  return 'issue-info'
}

function severityType(level) {
  const map = { high: 'danger', medium: 'warning', low: 'info' }
  return map[level] || 'info'
}

function severityLabel(level) {
  const map = { high: '高', medium: '中', low: '低' }
  return map[level] || level || '-'
}

async function fetchPlanList() {
  planLoading.value = true
  try {
    const res = await dietApi.getHistory({ page: 1, page_size: 100 })
    planList.value = res.items || res.data || []
  } catch (err) {
    console.error('获取方案列表失败:', err)
    planList.value = []
  } finally {
    planLoading.value = false
  }
}

async function checkCompliance() {
  if (!form.value.plan_id) {
    ElMessage.warning('请先选择膳食方案')
    return
  }
  checking.value = true
  result.value = null
  try {
    result.value = await adminApi.checkCompliance(form.value.plan_id)
  } catch (err) {
    console.error('合规检查失败:', err)
    ElMessage.error('检查失败，请稍后重试')
  } finally {
    checking.value = false
  }
}

function resetAll() {
  form.value.plan_id = ''
  result.value = null
}

onMounted(() => {
  fetchPlanList()
})
</script>

<style scoped lang="scss">
.diet-check {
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

  .card-toolbar {
    display: flex;
    align-items: center;
    gap: 12px;
    flex-wrap: wrap;
    padding-bottom: 20px;
    border-bottom: 1px solid var(--color-border);

    .plan-select {
      width: 360px;
    }
  }

  .btn-icon {
    margin-right: 4px;
  }

  .result-section {
    margin-top: 20px;
  }

  .result-alert {
    margin-bottom: 20px;
    border-radius: var(--radius-sm);
  }

  .issues-section {
    .section-title {
      font-size: 14px;
      font-weight: 600;
      color: var(--color-text-primary);
      margin-bottom: 12px;
    }
  }

  .empty-hint {
    color: var(--color-text-muted);
    font-size: 12px;
  }

  .issue-text {
    font-size: 13px;
    line-height: 1.5;

    &.issue-danger {
      color: var(--color-danger);
    }

    &.issue-warning {
      color: var(--color-warning);
    }

    &.issue-info {
      color: var(--color-text-regular);
    }
  }

  .empty-icon {
    font-size: 48px;
    line-height: 1;
  }
}
</style>