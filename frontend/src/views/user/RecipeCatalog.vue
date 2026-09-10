<template>
  <div>
    <h2 class="page-title">菜谱大全 & 历史方案</h2>

    <el-tabs v-model="activeTab">
      <!-- Tab 1: Recipe Catalog -->
      <el-tab-pane label="📖 菜谱大全" name="recipes">
        <el-card shadow="never" class="mb-16">
          <el-form :inline="true" class="filter-form">
            <el-form-item label="搜索">
              <el-input v-model="filters.keyword" placeholder="菜名/食材" clearable style="width:160px" />
            </el-form-item>
            <el-form-item label="菜系">
              <el-select v-model="filters.cuisines" multiple collapse-tags placeholder="全部" style="width:160px">
                <el-option v-for="c in cuisineOptions" :key="c" :label="c" :value="c" />
              </el-select>
            </el-form-item>
            <el-form-item label="类别">
              <el-select v-model="filters.categories" multiple collapse-tags placeholder="全部" style="width:160px">
                <el-option label="凉菜" value="cold" />
                <el-option label="热荤" value="warm_meat" />
                <el-option label="素菜" value="veg" />
                <el-option label="汤品" value="soup" />
                <el-option label="主食" value="staple" />
              </el-select>
            </el-form-item>
            <el-form-item>
              <el-button type="primary" @click="loadRecipes">搜索</el-button>
              <el-button @click="resetFilters">重置</el-button>
            </el-form-item>
          </el-form>
        </el-card>

        <el-row :gutter="16">
          <el-col :xs="24" :sm="12" :md="8" :lg="6" v-for="r in recipes" :key="r.id">
            <el-card shadow="hover" class="recipe-card" @click="showDetail(r)">
              <div class="recipe-emoji">{{ categoryEmoji(r.category) }}</div>
              <div class="recipe-name">{{ r.name }}</div>
              <div class="recipe-meta">
                <el-tag size="small">{{ r.cuisine }}</el-tag>
                <el-tag size="small" type="success">{{ r.category }}</el-tag>
              </div>
              <div class="recipe-ingredients">{{ r.ingredients?.slice(0, 4).join('、') }}</div>
              <div class="recipe-nutrition">
                <span class="cal">{{ r.nutrition?.calories }}kcal</span>
                <span class="protein">P{{ r.nutrition?.protein }}g</span>
              </div>
              <div class="recipe-tags">
                <el-tag v-for="s in r.suitable_for?.slice(0, 2)" :key="s" size="small" type="info">{{ s }}</el-tag>
              </div>
            </el-card>
          </el-col>
        </el-row>

        <el-pagination v-if="total > pageSize" layout="prev, pager, next" :total="total"
                       :page-size="pageSize" v-model:current-page="filters.page" @current-change="loadRecipes"
                       class="mt-16" />

        <!-- Recipe detail drawer -->
        <el-drawer v-model="detailVisible" :title="detailRecipe?.name" size="480px">
          <div v-if="detailRecipe">
            <h4>食材</h4>
            <el-tag v-for="ing in detailRecipe.ingredients" :key="ing" class="mt-8" style="margin-right:4px">{{ ing }}</el-tag>
            <h4 class="mt-16">烹饪步骤</h4>
            <p class="mt-8">{{ detailRecipe.steps }}</p>
            <h4 class="mt-16">营养成分</h4>
            <el-descriptions :column="2" border class="mt-8">
              <el-descriptions-item label="热量">{{ detailRecipe.nutrition?.calories }} kcal</el-descriptions-item>
              <el-descriptions-item label="蛋白质">{{ detailRecipe.nutrition?.protein }} g</el-descriptions-item>
              <el-descriptions-item label="脂肪">{{ detailRecipe.nutrition?.fat }} g</el-descriptions-item>
              <el-descriptions-item label="碳水">{{ detailRecipe.nutrition?.carbs }} g</el-descriptions-item>
              <el-descriptions-item label="嘌呤">{{ detailRecipe.nutrition?.purine }} mg</el-descriptions-item>
            </el-descriptions>
            <h4 class="mt-16">禁忌人群</h4>
            <el-tag v-for="fc in detailRecipe.forbidden_conditions" :key="fc" type="danger" class="mt-8">{{ fc }}</el-tag>
            <h4 class="mt-16">适用人群</h4>
            <el-tag v-for="sf in detailRecipe.suitable_for" :key="sf" type="success" class="mt-8">{{ sf }}</el-tag>
          </div>
        </el-drawer>
      </el-tab-pane>

      <!-- Tab 2: History -->
      <el-tab-pane label="📋 历史方案" name="history">
        <el-card shadow="never">
          <el-tabs v-model="historyTab">
            <el-tab-pane label="全部" name="all" />
            <el-tab-pane label="单人餐" name="single" />
            <el-tab-pane label="宴席" name="multi" />
          </el-tabs>

          <div v-if="history.length === 0" class="empty-state">
            <el-empty description="暂无历史方案" />
          </div>
          <div v-else class="history-timeline">
            <el-timeline>
              <el-timeline-item v-for="plan in history" :key="plan.id" :timestamp="plan.created_at" placement="top">
                <el-card shadow="hover">
                  <div class="history-header">
                    <el-tag :type="plan.kind === 'multi' ? 'warning' : 'success'">{{ plan.kind === 'multi' ? '多人宴席' : '单人餐' }}</el-tag>
                    <span class="history-notes text-muted">{{ plan.notes }}</span>
                  </div>
                  <div class="history-dishes">
                    <el-tag v-for="d in plan.dishes?.slice(0, 5)" :key="d.dish_id" size="small">{{ d.name }}</el-tag>
                    <el-tag v-if="plan.dishes?.length > 5" size="small" type="info">+{{ plan.dishes.length - 5 }}</el-tag>
                  </div>
                  <div class="history-nutrition" v-if="plan.total_nutrition?.calories">
                    总热量 {{ plan.total_nutrition.calories }}kcal · 蛋白 {{ plan.total_nutrition.protein }}g · 脂肪 {{ plan.total_nutrition.fat }}g
                  </div>
                  <div class="history-actions mt-8">
                    <el-button size="small" @click="reloadPlan(plan)">重新打开调整</el-button>
                    <el-button size="small" type="primary" @click="regeneratePlan(plan)">再次生成类似方案</el-button>
                  </div>
                </el-card>
              </el-timeline-item>
            </el-timeline>
          </div>
          <el-pagination v-if="historyTotal > pageSize" layout="prev, pager, next" :total="historyTotal"
                         :page-size="pageSize" v-model:current-page="historyPage" @current-change="loadHistory"
                         class="mt-16" />
        </el-card>
      </el-tab-pane>
    </el-tabs>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { recipeAPI, recommendAPI } from '@/api/modules'
import { ElMessage } from 'element-plus'

const router = useRouter()
const activeTab = ref('recipes')
const historyTab = ref('all')
const historyPage = ref(1)
const pageSize = ref(20)

const filters = ref({ keyword: '', cuisines: [], categories: [], page: 1 })
const recipes = ref([])
const total = ref(0)
const cuisineOptions = ref(['川菜', '粤菜', '鲁菜', '苏菜', '浙菜', '闽菜', '湘菜', '徽菜', '京菜', '东北菜', '西北菜'])

const detailVisible = ref(false)
const detailRecipe = ref(null)

const history = ref([])
const historyTotal = ref(0)

function categoryEmoji(cat) {
  const map = { cold: '🥗', warm_meat: '🥩', veg: '🥬', soup: '🍲', staple: '🍚' }
  return map[cat] || '🍽️'
}

async function loadRecipes() {
  const res = await recipeAPI.list({
    keyword: filters.value.keyword,
    cuisines: filters.value.cuisines.join(','),
    categories: filters.value.categories.join(','),
    page: filters.value.page,
    page_size: pageSize.value,
  })
  recipes.value = res.items || []
  total.value = res.total || 0
}

function resetFilters() {
  filters.value = { keyword: '', cuisines: [], categories: [], page: 1 }
  loadRecipes()
}

function showDetail(r) { detailRecipe.value = r; detailVisible.value = true }

async function loadHistory() {
  const res = await recommendAPI.history({ kind: historyTab.value, page: historyPage.value, page_size: pageSize.value })
  history.value = res.items || []
  historyTotal.value = res.total || 0
}

function reloadPlan(plan) {
  if (plan.kind === 'single') router.push('/meal-plan/single')
  else router.push('/meal-plan/multi')
}

function regeneratePlan(plan) {
  ElMessage.info('正在生成类似方案...')
  if (plan.kind === 'single') router.push('/meal-plan/single')
  else router.push('/meal-plan/multi')
}

onMounted(() => {
  loadRecipes()
  loadHistory()
})
</script>

<style scoped>
.page-title { font-size: 20px; margin-bottom: 20px; }
.filter-form { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; }
.recipe-card { cursor: pointer; transition: transform 0.15s; margin-bottom: 16px; }
.recipe-card:hover { transform: translateY(-2px); }
.recipe-emoji { font-size: 32px; text-align: center; }
.recipe-name { font-weight: 600; font-size: 15px; margin: 4px 0; }
.recipe-meta { display: flex; gap: 4px; margin: 4px 0; }
.recipe-ingredients { font-size: 12px; color: var(--color-text-muted); }
.recipe-nutrition { display: flex; gap: 8px; margin-top: 4px; font-size: 12px; }
.recipe-nutrition .cal { color: var(--color-primary); font-weight: 600; }
.recipe-nutrition .protein { color: var(--color-text-secondary); }
.recipe-tags { margin-top: 6px; }
.history-header { display: flex; align-items: center; gap: 8px; }
.history-dishes { margin: 6px 0; display: flex; flex-wrap: wrap; gap: 4px; }
.history-nutrition { font-size: 13px; color: var(--color-text-secondary); }
.history-actions { margin-top: 8px; }
.empty-state { padding: 40px 0; text-align: center; }
</style>
