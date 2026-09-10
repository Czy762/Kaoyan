<template>
  <div class="period-plan-page">
    <header class="page-header">
      <div>
        <h1>周期膳食计划</h1>
        <p>按 3、7 或 30 天规划，锁定满意餐次后可只重排受影响部分。</p>
      </div>
      <el-button v-if="periodStore.plan" :loading="periodStore.loading" @click="openReplan">
        <el-icon><Refresh /></el-icon>局部重规划
      </el-button>
    </header>

    <section v-loading="profileLoading" class="toolbar-card" aria-label="周期计划设置">
      <label>
        <span>健康档案</span>
        <el-select v-model="profileId" placeholder="请选择档案">
          <el-option v-for="profile in profiles" :key="profile.id" :label="profile.name" :value="profile.id" />
        </el-select>
      </label>
      <fieldset>
        <legend>计划周期</legend>
        <el-radio-group v-model="periodStore.horizon">
          <el-radio-button v-for="day in [3, 7, 30]" :key="day" :value="day">{{ day }} 天</el-radio-button>
        </el-radio-group>
      </fieldset>
      <el-button type="primary" size="large" :disabled="!profileId" :loading="periodStore.loading" @click="generatePlan">
        <el-icon><Calendar /></el-icon>{{ periodStore.plan ? '生成新计划' : '开始规划' }}
      </el-button>
    </section>

    <el-alert v-if="profileError" title="健康档案暂时无法加载，请稍后刷新页面。" type="error" show-icon :closable="false" />
    <el-alert v-if="periodStore.error" :title="periodStore.error" type="error" show-icon :closable="false" />

    <template v-if="periodStore.plan">
      <section class="plan-summary">
        <div><span>使用档案</span><strong>{{ selectedProfileName }}</strong></div>
        <div><span>周期</span><strong>{{ periodStore.days.length }} 天</strong></div>
        <div><span>已锁定</span><strong>{{ lockedCount }} 餐</strong></div>
        <div><span>已打卡</span><strong>{{ checkedCount }} 餐</strong></div>
      </section>

      <el-alert class="estimate-alert" type="info" :closable="false" show-icon title="营养数据为菜谱与份量估算。局部重规划只修改未锁定且受影响的餐次。" />

      <div class="week-navigation" v-if="periodStore.days.length > 7">
        <el-button :disabled="weekIndex === 0" aria-label="上一周" @click="weekIndex--"><el-icon><ArrowLeft /></el-icon></el-button>
        <strong>第 {{ weekIndex + 1 }} 周</strong>
        <el-button :disabled="(weekIndex + 1) * 7 >= periodStore.days.length" aria-label="下一周" @click="weekIndex++"><el-icon><ArrowRight /></el-icon></el-button>
      </div>

      <section class="day-grid" aria-label="每日计划">
        <article v-for="(day, dayOffset) in visibleDays" :key="day.date || dayOffset" class="day-card">
          <header>
            <div>
              <span>第 {{ weekIndex * 7 + dayOffset + 1 }} 天</span>
              <strong>{{ formatDate(day.date) }}</strong>
            </div>
            <el-tag v-if="day.nutrition_confidence" :type="confidenceTagType(day.nutrition_confidence)" effect="plain">营养置信度 {{ day.nutrition_confidence }}</el-tag>
          </header>
          <div class="meal-list">
            <div v-for="mealType in mealTypes" :key="mealType.value" class="meal-card" :class="{ locked: mealOf(day, mealType.value)?.locked }">
              <div class="meal-heading">
                <span>{{ mealType.label }}</span>
                <el-button text :aria-label="mealOf(day, mealType.value)?.locked ? `解锁${mealType.label}` : `锁定${mealType.label}`" @click="toggleLock(day, mealType.value)">
                  <el-icon><Unlock v-if="mealOf(day, mealType.value)?.locked" /><Lock v-else /></el-icon>
                  {{ mealOf(day, mealType.value)?.locked ? '已锁定' : '锁定' }}
                </el-button>
              </div>
              <template v-if="mealOf(day, mealType.value)">
                <button class="recipe-link" @click="openRecipe(mealOf(day, mealType.value))">
                  {{ mealOf(day, mealType.value).name || mealOf(day, mealType.value).recipe?.name || '查看餐食' }}
                </button>
                <p>{{ mealOf(day, mealType.value).portion || '默认份量' }}</p>
                <el-button class="checkin-button" :type="mealOf(day, mealType.value).checkin ? 'success' : 'primary'" plain @click="openCheckin(day, mealType.value)">
                  <el-icon><CircleCheck /></el-icon>{{ mealOf(day, mealType.value).checkin ? '已打卡' : '打卡' }}
                </el-button>
              </template>
              <p v-else class="empty-meal">未安排</p>
            </div>
          </div>
        </article>
      </section>
    </template>

    <el-empty v-else description="选择档案和周期后生成计划">
      <el-button type="primary" :disabled="!profileId" @click="generatePlan">开始规划</el-button>
    </el-empty>

    <el-dialog v-model="replanVisible" title="局部重规划" width="min(520px, 92vw)">
      <el-form label-position="top">
        <el-form-item label="需要调整的日期">
          <el-select v-model="replanForm.date" style="width: 100%">
            <el-option v-for="day in periodStore.days" :key="day.date" :label="formatDate(day.date)" :value="day.date" />
          </el-select>
        </el-form-item>
        <el-form-item label="餐次">
          <el-select v-model="replanForm.meal_type" style="width: 100%">
            <el-option v-for="meal in mealTypes" :key="meal.value" :label="meal.label" :value="meal.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="调整原因">
          <el-input v-model="replanForm.reason" type="textarea" :rows="3" placeholder="例如：当天午餐需要 15 分钟内完成" />
        </el-form-item>
        <p class="dialog-note">锁定的日期、餐次和菜品不会被修改。</p>
      </el-form>
      <template #footer>
        <el-button @click="replanVisible = false">取消</el-button>
        <el-button type="primary" :loading="periodStore.loading" @click="submitReplan">应用局部调整</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="checkinVisible" title="餐食打卡" width="min(520px, 92vw)">
      <el-form label-position="top">
        <el-form-item label="完成情况">
          <el-radio-group v-model="checkinForm.status">
            <el-radio-button value="completed">已完成</el-radio-button>
            <el-radio-button value="partial">部分完成</el-radio-button>
            <el-radio-button value="skipped">跳过</el-radio-button>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="实际份量">
          <el-input-number v-model="checkinForm.portion_ratio" :min="0" :max="2" :step="0.1" style="width: 100%" />
        </el-form-item>
        <el-form-item label="饱腹感">
          <el-slider v-model="checkinForm.satiety" :min="1" :max="5" show-stops />
        </el-form-item>
        <el-form-item label="简单反馈">
          <el-input v-model="checkinForm.feedback" type="textarea" :rows="3" placeholder="记录口味、作息、运动或身体感受" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="checkinVisible = false">取消</el-button>
        <el-button type="primary" @click="submitCheckin">保存打卡</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { ArrowLeft, ArrowRight, Calendar, CircleCheck, Lock, Refresh, Unlock } from '@element-plus/icons-vue'
import archiveApi from '@/api/archive'
import { usePeriodPlanStore } from '@/stores/periodPlan'

const router = useRouter()
const periodStore = usePeriodPlanStore()
const profiles = ref([])
const profileId = ref('')
const profileLoading = ref(false)
const profileError = ref(false)
const weekIndex = ref(0)
const replanVisible = ref(false)
const checkinVisible = ref(false)
const replanForm = reactive({ date: '', meal_type: 'lunch', reason: '' })
const checkinForm = reactive({ date: '', meal_type: '', status: 'completed', portion_ratio: 1, satiety: 3, feedback: '' })
const mealTypes = [
  { label: '早餐', value: 'breakfast' },
  { label: '午餐', value: 'lunch' },
  { label: '晚餐', value: 'dinner' },
  { label: '加餐', value: 'snack' }
]

const visibleDays = computed(() => periodStore.days.slice(weekIndex.value * 7, weekIndex.value * 7 + 7))
const allMeals = computed(() => periodStore.days.flatMap(day => mealTypes.map(type => mealOf(day, type.value)).filter(Boolean)))
const lockedCount = computed(() => allMeals.value.filter(meal => meal.locked).length)
const checkedCount = computed(() => allMeals.value.filter(meal => meal.checkin).length)
const selectedProfileName = computed(() => profiles.value.find(profile => profile.id === profileId.value)?.name || '未选择')

function mealOf(day, type) {
  if (Array.isArray(day.meals)) return day.meals.find(meal => meal.meal_type === type || meal.type === type)
  return day.meals?.[type] || day[type] || null
}

function formatDate(value) {
  if (!value) return '日期待定'
  return new Intl.DateTimeFormat('zh-CN', { month: 'long', day: 'numeric', weekday: 'short' }).format(new Date(value))
}

function confidenceTagType(value) {
  const normalized = String(value).toLowerCase()
  return normalized.includes('low') || normalized.includes('低') ? 'warning' : 'success'
}

async function generatePlan() {
  await periodStore.createPlan(profileId.value)
  weekIndex.value = 0
  ElMessage.success('周期计划已生成')
}

async function toggleLock(day, mealType) {
  const meal = mealOf(day, mealType)
  if (!meal) return
  await periodStore.lockMeals([{ date: day.date, meal_type: mealType, recipe_id: meal.recipe_id, locked: !meal.locked }])
  ElMessage.success(meal.locked ? '已锁定该餐次' : '已解锁该餐次')
}

function openReplan() {
  replanForm.date = visibleDays.value[0]?.date || ''
  replanForm.meal_type = 'lunch'
  replanForm.reason = ''
  replanVisible.value = true
}

async function submitReplan() {
  await periodStore.replan({ target: { date: replanForm.date, meal_type: replanForm.meal_type }, reason: replanForm.reason.trim() })
  replanVisible.value = false
  ElMessage.success('已完成局部重规划')
}

function openCheckin(day, mealType) {
  const meal = mealOf(day, mealType)
  checkinForm.date = day.date
  checkinForm.meal_type = mealType
  checkinForm.status = meal?.checkin?.status || 'completed'
  checkinForm.portion_ratio = meal?.checkin?.portion_ratio || 1
  checkinForm.satiety = meal?.checkin?.satiety || 3
  checkinForm.feedback = meal?.checkin?.feedback || ''
  checkinVisible.value = true
}

async function submitCheckin() {
  await periodStore.checkin({ ...checkinForm })
  checkinVisible.value = false
  ElMessage.success('打卡已保存')
}

function openRecipe(meal) {
  const recipeId = meal.recipe_id || meal.recipe?.recipe_id
  if (recipeId) router.push({ name: 'recipe-detail', params: { recipe_id: recipeId } })
}

watch(() => periodStore.horizon, () => { weekIndex.value = 0 })

onMounted(async () => {
  profileLoading.value = true
  profileError.value = false
  try {
    const response = await archiveApi.getList({ page: 1, page_size: 100 })
    profiles.value = response.items || []
    profileId.value = profiles.value[0]?.id || ''
  } catch (error) {
    console.error('获取健康档案失败:', error)
    profileError.value = true
  } finally {
    profileLoading.value = false
  }
})
</script>

<style scoped lang="scss">
.period-plan-page { max-width: 1380px; margin: 0 auto; display: grid; gap: 22px; }
.page-header { display: flex; justify-content: space-between; align-items: flex-end; gap: 18px; }
.page-header h1 { margin: 0 0 6px; font-size: 26px; color: var(--color-text-primary); }
.page-header p { margin: 0; color: var(--color-text-secondary); }
.toolbar-card { display: grid; grid-template-columns: minmax(200px, 1fr) auto auto; align-items: end; gap: 20px; padding: 20px; background: #fff; border: 1px solid var(--color-border); border-radius: var(--radius-lg); box-shadow: var(--shadow-card); }
.toolbar-card label > span, .toolbar-card legend { display: block; margin-bottom: 8px; color: var(--color-text-regular); font-size: 13px; font-weight: 600; }
.toolbar-card fieldset { margin: 0; padding: 0; border: 0; }
.toolbar-card .el-select { width: 100%; }
.plan-summary { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; }
.plan-summary div { padding: 16px; border: 1px solid var(--color-border); border-radius: var(--radius-md); background: #fff; }
.plan-summary span { display: block; color: var(--color-text-secondary); font-size: 12px; margin-bottom: 5px; }
.plan-summary strong { color: var(--color-primary-700); font-size: 21px; }
.week-navigation { display: flex; align-items: center; justify-content: center; gap: 16px; }
.day-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(280px, 1fr)); gap: 16px; }
.day-card { background: #fff; border: 1px solid var(--color-border); border-radius: var(--radius-lg); box-shadow: var(--shadow-card); overflow: hidden; }
.day-card > header { padding: 15px 17px; display: flex; justify-content: space-between; gap: 12px; background: var(--color-primary-50); border-bottom: 1px solid var(--color-border); }
.day-card > header span { display: block; color: var(--color-text-secondary); font-size: 12px; }
.day-card > header strong { display: block; margin-top: 3px; color: var(--color-text-primary); }
.meal-list { padding: 10px; display: grid; gap: 8px; }
.meal-card { min-height: 138px; padding: 12px; border: 1px solid var(--color-border); border-radius: var(--radius-md); background: #fff; }
.meal-card.locked { border-color: var(--color-primary-200); background: var(--color-primary-50); }
.meal-heading { min-height: 44px; display: flex; align-items: center; justify-content: space-between; font-weight: 650; color: var(--color-text-primary); }
.recipe-link { min-height: 44px; padding: 5px 0; border: 0; background: transparent; color: var(--color-primary-700); font: inherit; font-weight: 650; cursor: pointer; text-align: left; }
.meal-card p { margin: 2px 0 10px; color: var(--color-text-secondary); }
.checkin-button { min-height: 44px; width: 100%; }
.empty-meal { padding: 8px 0; }
.dialog-note { margin: 0; color: var(--color-text-secondary); line-height: 1.6; }
.estimate-alert { margin-top: -8px; }

@media (max-width: 900px) {
  .toolbar-card { grid-template-columns: 1fr; align-items: stretch; }
  .plan-summary { grid-template-columns: 1fr 1fr; }
}

@media (max-width: 600px) {
  .page-header { align-items: stretch; flex-direction: column; }
  .plan-summary { grid-template-columns: 1fr; }
  .day-grid { grid-template-columns: 1fr; }
  .toolbar-card :deep(.el-radio-group) { display: grid; grid-template-columns: repeat(3, 1fr); }
  .toolbar-card :deep(.el-radio-button__inner) { width: 100%; padding-inline: 10px; }
}
</style>
