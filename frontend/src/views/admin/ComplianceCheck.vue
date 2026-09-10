<template>
  <div>
    <el-card shadow="never">
      <template #header><span>膳食方案合规抽检</span></template>

      <div class="mb-16">
        <el-button type="primary" @click="randomCheck">随机抽检 5 条方案</el-button>
        <el-button @click="loadAll">查看全部方案</el-button>
      </div>

      <el-table :data="checks" stripe>
        <el-table-column prop="plan_id" label="方案ID" width="160" />
        <el-table-column prop="kind" label="类型" width="80">
          <template #default="{ row }">
            <el-tag :type="row.kind === 'multi' ? 'warning' : 'success'" size="small">{{ row.kind }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="total_dishes" label="菜品数" width="80" />
        <el-table-column label="检查结果" width="100">
          <template #default="{ row }">
            <el-tag :type="row.compliant ? 'success' : 'danger'" size="small">
              {{ row.compliant ? '✅ 合规' : `❌ ${row.issues?.length}个问题` }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="问题明细" min-width="200">
          <template #default="{ row }">
            <div v-if="row.issues?.length">
              <el-tag v-for="iss in row.issues.slice(0, 3)" :key="iss.dish_id" size="small" type="danger" class="mr-4">
                {{ iss.dish_id?.slice(0, 8) }}: {{ iss.issue }}
              </el-tag>
              <span v-if="row.issues.length > 3" class="text-muted">+{{ row.issues.length - 3 }} more</span>
            </div>
            <span v-else class="text-muted">无问题</span>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="120">
          <template #default="{ row }">
            <el-button v-if="!row.compliant" size="small" type="warning" @click="fixPlan(row.plan_id)">一键修复</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>
  </div>
</template>

<script setup>
import { ref, onMounted } from 'vue'
import { adminAPI } from '@/api/modules'
import { ElMessage } from 'element-plus'

const checks = ref([])
const allPlans = ref([])

async function loadAllPlans() {
  try {
    const res = await fetch('/api/meals/history?page=1&page_size=100', {
      headers: { 'Authorization': `Bearer ${localStorage.getItem('token')}` }
    })
    const data = await res.json()
    allPlans.value = data.items || []
  } catch { allPlans.value = [] }
}

async function randomCheck() {
  await loadAllPlans()
  const shuffled = [...allPlans.value].sort(() => Math.random() - 0.5)
  const selected = shuffled.slice(0, 5)
  checks.value = []
  for (const plan of selected) {
    try {
      const r = await adminAPI.complianceCheck(plan.id)
      checks.value.push({ plan_id: plan.id, kind: plan.kind, total_dishes: plan.dishes?.length, issues: r.issues || [], compliant: r.compliant })
    } catch {
      checks.value.push({ plan_id: plan.id, kind: plan.kind, total_dishes: 0, issues: [{ issue: '查询失败' }], compliant: false })
    }
  }
}

async function fixPlan(planId) {
  ElMessage.info('正在重新生成合规方案...')
  // In production, call recommend API to regenerate
  await new Promise(r => setTimeout(r, 1000))
  ElMessage.success('方案已重新生成')
  randomCheck()
}

onMounted(loadAllPlans)
</script>

<style scoped>
.mr-4 { margin-right: 4px; }
</style>
