<template>
  <div class="single-diet">
    <div class="filter-bar">
      <div class="filter-item">
        <span class="filter-label">档案</span>
        <el-select v-model="form.profile_id" placeholder="请选择档案" size="large" class="filter-select">
          <el-option v-for="p in profiles" :key="p.id" :label="p.name" :value="p.id" />
        </el-select>
      </div>

      <div class="filter-item">
        <span class="filter-label">餐次</span>
        <div class="meal-pills">
          <button
            v-for="meal in mealTypes"
            :key="meal.value"
            :class="['meal-pill', { active: form.meal_type === meal.value }]"
            @click="form.meal_type = meal.value"
          >{{ meal.label }}</button>
        </div>
      </div>

      <div class="filter-item filter-slider">
        <span class="filter-label">目标热量</span>
        <div class="slider-wrap">
          <el-slider
            v-model="form.target_calories"
            :min="300"
            :max="2000"
            :step="50"
            show-tooltip
            class="calories-slider"
          />
          <span class="slider-value">{{ form.target_calories }} kcal</span>
        </div>
      </div>

      <div class="filter-item">
        <span class="filter-label">忌口</span>
        <el-select
          v-model="form.temp_allergens"
          multiple
          placeholder="临时忌口"
          size="large"
          class="filter-select"
        >
          <el-option label="海鲜" value="海鲜" />
          <el-option label="花生" value="花生" />
          <el-option label="鸡蛋" value="鸡蛋" />
          <el-option label="牛奶" value="牛奶" />
          <el-option label="辛辣" value="辛辣" />
        </el-select>
      </div>

      <button class="btn-generate" @click="generate" :disabled="loading">
        <span v-if="loading">生成中...</span>
        <span v-else>生成</span>
      </button>
    </div>

    <div class="constraint-strip" role="status">
      <span><strong>当前约束</strong></span>
      <span>档案：{{ selectedProfileName }}</span>
      <span>餐次：{{ selectedMealLabel }}</span>
      <span>目标能量：约 {{ form.target_calories }} kcal</span>
      <span>临时忌口：{{ form.temp_allergens.length ? form.temp_allergens.join('、') : '无' }}</span>
    </div>

    <div class="section-header">
      <span class="section-icon"><el-icon><Food /></el-icon></span>
      <h2 class="section-title">单人单餐膳食规划</h2>
      <span class="section-line" />
    </div>

    <div class="content-area">
      <template v-if="plan?.dishes?.length">
        <div class="dish-grid">
          <DishCard
            v-for="(dish, i) in plan.dishes"
            :key="dish.recipe_id || i"
            :dish="dish"
            :index="i + 1"
            :show-remove="true"
            @view="recipeId => $router.push({ name: 'recipe-detail', params: { recipe_id: recipeId } })"
            @add="handleAddDish"
            @remove="handleRemoveDish"
          />
        </div>

        <div class="nutrition-panel">
          <div class="panel-header">
            <h3>营养分布</h3>
            <p>以下为估算值</p>
          </div>
          <NutritionChart v-if="plan" :data="plan.total_nutrition" />
          <div class="nutrition-legend">
            <div class="legend-item">
              <span class="dot dot-protein" />
              <span>蛋白质 {{ plan?.total_nutrition?.protein }}g</span>
            </div>
            <div class="legend-item">
              <span class="dot dot-fat" />
              <span>脂肪 {{ plan?.total_nutrition?.fat }}g</span>
            </div>
            <div class="legend-item">
              <span class="dot dot-carbs" />
              <span>碳水 {{ plan?.total_nutrition?.carbs }}g</span>
            </div>
            <div class="legend-item">
              <span class="dot dot-fiber" />
              <span>纤维 {{ plan?.total_nutrition?.fiber || 0 }}g</span>
            </div>
          </div>
        </div>
      </template>

      <div class="empty-state" v-else>
        <el-icon class="empty-icon"><Food /></el-icon>
        <p class="empty-text">选择档案和偏好，点击「生成」开始规划你的膳食</p>
      </div>
    </div>

    <div class="action-bar">
      <button class="btn btn-primary" @click="generate" :disabled="loading">
        重新生成
      </button>

      <button class="btn btn-secondary" @click="$router.push('/front/chat')">
        对话修改
      </button>
    </div>
  </div>
</template>

<script setup>
import { computed, ref, onMounted } from 'vue'
import { useDietStore } from '@/pinia/dietStore'
import dietApi from '@/api/diet'
import archiveApi from '@/api/archive'
import NutritionChart from '@/components/NutritionChart.vue'
import DishCard from '@/components/DishCard.vue'
import { Food } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'

const dietStore = useDietStore()
const loading = ref(false)
const profiles = ref([])
const form = ref({
  profile_id: '',
  meal_type: 'lunch',
  target_calories: 600,
  temp_allergens: []
})
const plan = computed(() => dietStore.currentPlan)
const selectedProfileName = computed(() => profiles.value.find(item => item.id === form.value.profile_id)?.name || '未选择')
const selectedMealLabel = computed(() => mealTypes.find(item => item.value === form.value.meal_type)?.label || '未选择')

const mealTypes = [
  { label: '早餐', value: 'breakfast' },
  { label: '午餐', value: 'lunch' },
  { label: '晚餐', value: 'dinner' }
]

onMounted(async () => {
  try {
    const res = await archiveApi.getList({ page: 1, page_size: 100 })
    profiles.value = res.items
  } catch (err) {
    console.error('获取档案列表失败:', err)
  }
})

const generate = async () => {
  if (!form.value.profile_id) {
    ElMessage.warning('请选择健康档案')
    return
  }

  loading.value = true
  try {
    const res = await dietApi.single(form.value)
    dietStore.setPlan(res)
    ElMessage.success('方案生成成功')
  } catch (err) {
    if (err.response?.status === 409) {
      ElMessage.warning(err.response.data.detail?.conflicts?.join('；') || '需求存在冲突')
    } else {
      console.error('生成方案失败:', err)
      ElMessage.error('生成方案失败')
    }
  } finally {
    loading.value = false
  }
}

const handleAddDish = (dish) => {
  if (plan.value && !plan.value.dishes.find(d => d.recipe_id === dish.recipe_id)) {
    plan.value.dishes.push(dish)
    ElMessage.success(`${dish.name} 已添加`)
  }
}

const handleRemoveDish = (dish) => {
  if (plan.value) {
    plan.value.dishes = plan.value.dishes.filter(d => d.recipe_id !== dish.recipe_id)
    ElMessage.info(`${dish.name} 已移除`)
  }
}
</script>

<style scoped lang="scss">
.single-diet {
  max-width: 1280px;
  margin: 0 auto;
  padding: 28px 32px;
  display: flex;
  flex-direction: column;
  gap: 28px;
}

.filter-bar {
  display: flex;
  align-items: center;
  gap: 20px;
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-card);
  padding: 18px 24px;
  flex-wrap: wrap;
}

.constraint-strip {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: var(--space-2) var(--space-4);
  min-height: 48px;
  padding: 10px 14px;
  border: 1px solid var(--color-primary-100);
  border-radius: var(--radius-sm);
  background: var(--color-primary-50);
  color: var(--color-text-regular);
  font-size: 13px;
}

.constraint-strip strong { color: var(--color-primary-700); }

.filter-item {
  display: flex;
  align-items: center;
  gap: 10px;

  .filter-label {
    font-size: 13px;
    color: var(--color-text-secondary);
    font-weight: 500;
    white-space: nowrap;
  }
}

.filter-select {
  width: 180px;

  :deep(.el-select__wrapper) {
    border-radius: var(--radius-md);
    box-shadow: none;
    border: 1px solid var(--color-border);
    transition: border-color 0.2s;

    &:hover {
      border-color: var(--color-primary-200);
    }

    &.is-focus {
      border-color: var(--color-primary);
    }
  }
}

.meal-pills {
  display: flex;
  background: var(--color-primary-50);
  border-radius: var(--radius-md);
  padding: 4px;
  gap: 2px;
}

.meal-pill {
  padding: 8px 20px;
  border-radius: calc(var(--radius-md) - 4px);
  border: none;
  background: transparent;
  color: var(--color-text-regular);
  font-size: 14px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.2s ease;

  &.active {
    background: #fff;
    color: var(--color-primary);
    box-shadow: 0 2px 8px rgba(31, 58, 43, 0.12);
  }

  &:hover:not(.active) {
    color: var(--color-primary);
  }
}

.filter-slider {
  flex: 1;
  min-width: 280px;

  .slider-wrap {
    display: flex;
    align-items: center;
    gap: 14px;
    flex: 1;
  }
}

.calories-slider {
  flex: 1;

  :deep(.el-slider__runway) {
    background: var(--color-primary-100);
    height: 6px;
    border-radius: 3px;
  }

  :deep(.el-slider__bar) {
    background: linear-gradient(90deg, var(--color-primary), var(--color-primary-hover));
    height: 6px;
    border-radius: 3px;
  }

  :deep(.el-slider__button) {
    border-color: var(--color-primary);
    background: #fff;
    width: 18px;
    height: 18px;
    box-shadow: 0 2px 6px rgba(31, 58, 43, 0.2);
  }
}

.slider-value {
  font-size: 14px;
  font-weight: 600;
  color: var(--color-primary);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
  min-width: 72px;
}

.btn-generate {
  margin-left: auto;
  padding: 14px 40px;
  background: var(--color-primary);
  color: #fff;
  border: none;
  border-radius: var(--radius-md);
  font-size: 16px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.2s ease;
  white-space: nowrap;

  &:hover:not(:disabled) {
    background: var(--color-primary-hover);
    transform: translateY(-1px);
    box-shadow: 0 4px 16px rgba(31, 169, 113, 0.3);
  }

  &:disabled {
    opacity: 0.7;
    cursor: not-allowed;
  }
}

.section-header {
  display: flex;
  align-items: center;
  gap: 14px;

  .section-icon {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 36px;
    height: 36px;
    background: var(--color-primary);
    color: #fff;
    border-radius: 10px;
    font-size: 16px;
    font-weight: 700;
    font-size: 18px;
  }

  .section-title {
    font-size: 22px;
    font-weight: 700;
    color: var(--color-text-primary);
    letter-spacing: -0.02em;
  }

  .section-line {
    flex: 1;
    height: 1px;
    background: var(--color-border);
    margin-left: 8px;
  }
}

.content-area {
  display: flex;
  gap: 28px;
}

.dish-grid {
  flex: 1;
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
  gap: 18px;
  min-width: 0;
}

.nutrition-panel {
  width: 340px;
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-card);
  padding: 24px;
  display: flex;
  flex-direction: column;
  gap: 16px;
  flex-shrink: 0;

  .panel-header h3 {
    font-size: 17px;
    font-weight: 600;
    color: var(--color-text-primary);
    margin: 0;
  }

  .panel-header p { margin: 4px 0 0; color: var(--color-text-secondary); font-size: 12px; }
}

.nutrition-legend {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding-top: 4px;
  border-top: 1px solid var(--color-border);
}

.legend-item {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 13px;
  color: var(--color-text-regular);

  .dot {
    width: 10px;
    height: 10px;
    border-radius: 50%;
  }

  .dot-protein { background: var(--color-primary); }
  .dot-fat { background: #F59E0B; }
  .dot-carbs { background: #6366F1; }
  .dot-fiber { background: var(--color-primary-200); }
}

.empty-state {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 80px 32px;
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-card);
  gap: 16px;

  .empty-icon {
    font-size: 52px;
    color: var(--color-primary-700);
    line-height: 1;
  }

  .empty-text {
    font-size: 16px;
    color: var(--color-text-secondary);
    margin: 0;
  }
}

.action-bar {
  display: flex;
  align-items: center;
  gap: 14px;
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-card);
  padding: 16px 24px;
}

@media (max-width: 900px) {
  .single-diet { padding: 20px 0; }
  .content-area { flex-direction: column; }
  .nutrition-panel { width: 100%; }
  .action-bar { flex-wrap: wrap; }
}

@media (max-width: 640px) {
  .single-diet { gap: var(--space-5); }
  .filter-bar { display: grid; padding: var(--space-4); border-radius: var(--radius-md); }
  .filter-item { display: grid; grid-template-columns: 1fr; align-items: stretch; }
  .filter-select { width: 100%; }
  .filter-slider { min-width: 0; }
  .meal-pills { display: grid; grid-template-columns: repeat(3, 1fr); }
  .meal-pill { min-height: 44px; padding: 8px 10px; }
  .btn-generate { width: 100%; margin-left: 0; }
  .dish-grid { grid-template-columns: 1fr; }
  .action-bar { display: grid; grid-template-columns: 1fr 1fr; padding: var(--space-4); border-radius: var(--radius-md); }
  .action-bar .btn { justify-content: center; padding-inline: 14px; }
}

.btn {
  padding: 12px 28px;
  border-radius: var(--radius-md);
  font-size: 14px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.2s ease;
  border: none;
  display: inline-flex;
  align-items: center;
  gap: 6px;

  &.btn-primary {
    background: var(--color-primary);
    color: #fff;

    &:hover:not(:disabled) {
      background: var(--color-primary-hover);
      box-shadow: 0 4px 14px rgba(31, 169, 113, 0.3);
    }

    &:disabled {
      opacity: 0.7;
      cursor: not-allowed;
    }
  }

  &.btn-secondary {
    background: var(--color-primary-50);
    color: var(--color-primary);

    &:hover {
      background: var(--color-primary-100);
    }
  }
}
</style>
