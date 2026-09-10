<template>
  <div>
    <h2 class="page-title">历史方案</h2>
    <el-card shadow="never">
      <el-tabs v-model="activeTab">
        <el-tab-pane label="全部" name="all" />
        <el-tab-pane label="单人餐" name="single" />
        <el-tab-pane label="宴席" name="multi" />
      </el-tabs>
      <div v-if="plans.length === 0" class="empty-state">
        <el-empty description="暂无历史方案" />
      </div>
      <div v-else>
        <el-table :data="plans" stripe>
          <el-table-column prop="kind" label="类型" width="100">
            <template #default="{ row }">
              <el-tag :type="row.kind === 'multi' ? 'warning' : 'success'">{{ row.kind === 'multi' ? '宴席' : '单人' }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="菜品" min-width="200">
            <template #default="{ row }">
              <el-tag v-for="d in row.dishes?.slice(0, 4)" :key="d.dish_id" size="small" class="mr-4">{{ d.name }}</el-tag>
              <el-tag v-if="row.dishes?.length > 4" size="small" type="info">+{{ row.dishes.length - 4 }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="营养概况" min-width="180">
            <template #default="{ row }">
              <span v-if="row.total_nutrition?.calories">
                {{ row.total_nutrition.calories }}kcal · P{{ row.total_nutrition.protein }}g
              </span>
            </template>
          </el-table-column>
          <el-table-column prop="created_at" label="创建时间" width="160" />
          <el-table-column label="操作" width="160">
            <template #default="{ row }">
              <el-button size="small" @click="reloadPlan(row)">重新打开</el-button>
              <el-button size="small" type="primary" @click="regeneratePlan(row)">再次生成</el-button>
            </template>
          </el-table-column>
        </el-table>
        <el-pagination v-if="total > pageSize" layout="prev, pager, next" :total="total"
                       :page-size="pageSize" v-model:current-page="page" @current-change="loadPlans"
                       class="mt-16" />
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { ref, onMounted, watch } from 'vue'
import { useRouter } from 'vue-router'
import { recommendAPI } from '@/api/modules'
import { ElMessage } from 'element-plus'

const router = useRouter()
const activeTab = ref('all')
const plans = ref([])
const total = ref(0)
const page = ref(1)
const pageSize = ref(10)

async function loadPlans() {
  const res = await recommendAPI.history({ kind: activeTab.value, page: page.value, page_size: pageSize.value })
  plans.value = res.items || []
  total.value = res.total || 0
}

function reloadPlan(plan) {
  if (plan.kind === 'single') router.push('/meal-plan/single')
  else router.push('/meal-plan/multi')
}

function regeneratePlan(plan) {
  ElMessage.info('正在生成类似方案...')
  reloadPlan(plan)
}

watch(activeTab, loadPlans)
onMounted(loadPlans)
</script>

<style scoped>
.page-title { font-size: 20px; margin-bottom: 20px; }
.empty-state { padding: 60px 0; text-align: center; }
.mr-4 { margin-right: 4px; }
</style>
