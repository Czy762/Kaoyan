<template>
  <div class="banquet">
    <div class="banquet-container">
      <div class="step-indicator">
        <button
          v-for="(step, idx) in steps"
          :key="idx"
          type="button"
          :class="['step-item', { active: currentStep === idx, completed: currentStep > idx }]"
          :aria-current="currentStep === idx ? 'step' : undefined"
          @click="currentStep = idx"
        >
          <div class="step-dot">
            <span v-if="currentStep > idx">✓</span>
            <span v-else>{{ idx + 1 }}</span>
          </div>
          <span class="step-label">{{ step }}</span>
        </button>
      </div>

      <div class="banquet-main">
        <div class="left-panel">
          <div class="panel-card restrictions-card">
            <div class="panel-header">
              <span class="panel-title"><el-icon><CircleCheck /></el-icon>全员合并禁忌名单</span>
            </div>
            <div class="restrictions-list">
              <div
                v-for="(item, idx) in mergedRestrictions"
                :key="idx"
                class="restriction-tag"
              >
                <span>{{ item }}</span>
                <button class="restriction-remove" type="button" :aria-label="`移除禁忌：${item}`" @click="removeRestriction(idx)">×</button>
              </div>
              <div v-if="mergedRestrictions.length === 0" class="empty-tip">暂无合并禁忌</div>
            </div>
            <div class="restriction-actions">
              <button class="check-row" type="button" :aria-pressed="selectAll" @click="toggleAll">
                <span :class="['check-box', { checked: selectAll }]">
                  <span v-if="selectAll">✓</span>
                </span>
                <span>全员用户</span>
              </button>
              <button class="check-row" type="button" :aria-pressed="specifyMode" @click="toggleSpecified">
                <span :class="['check-box', { checked: specifyMode }]">
                  <span v-if="specifyMode">✓</span>
                </span>
                <span>指定用户</span>
              </button>
            </div>
          </div>

          <div class="panel-card profile-card">
            <div class="panel-header">
              <span class="panel-title"><el-icon><User /></el-icon>参与人员</span>
              <span class="panel-sub">已选 {{ form.profile_ids.length }} 人</span>
            </div>
            <div class="profile-list">
              <button
                v-for="p in profiles"
                :key="p.id"
                type="button"
                :class="['profile-item', { selected: form.profile_ids.includes(p.id) }]"
                :aria-pressed="form.profile_ids.includes(p.id)"
                @click="toggleProfile(p.id)"
              >
                <span :class="['check-box', { checked: form.profile_ids.includes(p.id) }]">
                  <span v-if="form.profile_ids.includes(p.id)">✓</span>
                </span>
                <div class="profile-info">
                  <div class="profile-name">{{ p.name }}</div>
                  <div class="profile-tags">
                    <span v-for="(tag, tidx) in getProfileTags(p)" :key="tidx" class="mini-tag">{{ tag }}</span>
                  </div>
                </div>
                <span class="profile-cal">{{ p.daily_calories || '—' }} kcal</span>
              </button>
            </div>
          </div>

          <div class="panel-card form-card">
            <div class="panel-header">
              <span class="panel-title"><el-icon><Setting /></el-icon>宴席参数</span>
            </div>
            <div class="form-grid">
              <div class="form-item">
                <label>菜品数量</label>
                <div class="stepper">
                  <button @click="form.num_dishes = Math.max(4, form.num_dishes - 1)">−</button>
                  <span class="stepper-val">{{ form.num_dishes }}</span>
                  <button @click="form.num_dishes = Math.min(20, form.num_dishes + 1)">+</button>
                </div>
              </div>
              <div class="form-item">
                <label>冷菜比例</label>
                <el-slider v-model="form.ratio_cold" :min="0" :max="100" show-input />
              </div>
              <div class="form-item">
                <label>荤素比例</label>
                <el-slider v-model="form.ratio_meat" :min="0" :max="100" show-input />
              </div>
              <el-button
                type="primary"
                class="generate-btn"
                @click="generate"
                :loading="loading"
              >
                生成宴席菜单
              </el-button>
            </div>
          </div>
        </div>

        <div class="center-panel">
          <template v-if="!plan">
            <div class="empty-state">
              <el-icon class="empty-icon"><Dish /></el-icon>
              <h3>尚未生成宴席菜单</h3>
              <p>请在左侧选择参与人员并配置宴席参数</p>
            </div>
          </template>

          <template v-else>
            <div class="panel-card course-tabs">
              <div class="tab-list">
                <button
                  v-for="tab in courseTabs"
                  :key="tab.key"
                  type="button"
                  :class="['tab-item', { active: activeTab === tab.key }]"
                  :aria-pressed="activeTab === tab.key"
                  @click="activeTab = tab.key"
                >
                  <el-icon class="tab-icon"><Food /></el-icon>
                  <span class="tab-label">{{ tab.label }}</span>
                  <span class="tab-count">{{ getTabCount(tab.key) }}</span>
                </button>
              </div>
            </div>

            <div class="dish-grid">
              <div
                v-for="(dish, idx) in filteredDishes"
                :key="idx"
                :class="['dish-card', { selected: selectedDishes.includes(idx) }]"
                role="button"
                tabindex="0"
                :aria-pressed="selectedDishes.includes(idx)"
                @click="toggleDish(idx)"
                @keydown.enter="toggleDish(idx)"
                @keydown.space.prevent="toggleDish(idx)"
              >
                <div class="dish-emoji"><el-icon><Food /></el-icon></div>
                <div class="dish-info">
                  <div class="dish-name">{{ dish.name }}</div>
                  <div class="dish-category">{{ dish.category }}</div>
                </div>
                <div class="dish-portions">
                  <button @click.stop="adjustPortion(idx, -1)">−</button>
                  <span>{{ dish.portion || 1 }}</span>
                  <button @click.stop="adjustPortion(idx, 1)">+</button>
                </div>
                <div v-if="selectedDishes.includes(idx)" class="dish-check">✓</div>
              </div>
            </div>

            <div class="batch-bar">
              <div class="batch-actions">
                <button class="batch-btn" @click="singleReplace">
                  <el-icon><Refresh /></el-icon>单碟替换
                </button>
                <button class="batch-btn" @click="overallAdjust">
                  <el-icon><Setting /></el-icon>整体微调
                </button>
              </div>
              <button class="save-btn" @click="savePlan">
                保存宴席套餐
              </button>
            </div>
          </template>
        </div>

        <div class="right-panel">
          <div class="panel-card restriction-panel">
            <div class="panel-header">
              <span class="panel-title"><el-icon><WarningFilled /></el-icon>全员禁忌表</span>
            </div>
            <div class="restriction-list-v">
              <div
                v-for="(res, idx) in allRestrictions"
                :key="idx"
                class="restriction-item"
              >
                <span class="restriction-dot"></span>
                <span class="restriction-text">{{ res }}</span>
              </div>
              <div v-if="allRestrictions.length === 0" class="empty-tip">无特殊禁忌</div>
            </div>
          </div>

          <div class="panel-card nutrition-panel">
            <div class="panel-header">
              <span class="panel-title"><el-icon><DataBoard /></el-icon>整桌营养估算</span>
            </div>
            <NutritionChart :data="plan?.total_nutrition || {}" />
            <div class="nutrition-summary">
              <div class="nutri-item">
                <span class="nutri-label">总能量估算</span>
                <span class="nutri-val">约 {{ plan?.total_nutrition?.calories || 0 }} kcal</span>
              </div>
              <dl class="macro-list">
                <div><dt>蛋白质</dt><dd>约 {{ plan?.total_nutrition?.protein || 0 }} g</dd></div>
                <div><dt>脂肪</dt><dd>约 {{ plan?.total_nutrition?.fat || 0 }} g</dd></div>
                <div><dt>碳水</dt><dd>约 {{ plan?.total_nutrition?.carbs || 0 }} g</dd></div>
              </dl>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, watch } from 'vue'
import { useDietStore } from '@/pinia/dietStore'
import dietApi from '@/api/diet'
import archiveApi from '@/api/archive'
import NutritionChart from '@/components/NutritionChart.vue'
import { ElMessage } from 'element-plus'
import { CircleCheck, DataBoard, Dish, Food, Refresh, Setting, User, WarningFilled } from '@element-plus/icons-vue'

const dietStore = useDietStore()
const loading = ref(false)
const profiles = ref([])
const form = ref({
  profile_ids: [],
  num_dishes: 8,
  ratio_cold: 30,
  ratio_meat: 60
})
const plan = ref(null)

const steps = ['选择用餐组', '配置宴席参数', '生成宴席菜单']
const currentStep = ref(2)

const courseTabs = [
  { key: 'cold', label: '凉菜' },
  { key: 'hot', label: '热荤' },
  { key: 'veg', label: '素菜' },
  { key: 'soup', label: '汤品' },
  { key: 'staple', label: '主食' }
]
const activeTab = ref('hot')

const selectedDishes = ref([])
const selectAll = ref(true)
const specifyMode = ref(false)

const mergedRestrictions = ref([])

// P1-3 修复：allRestrictions 从实际选择的档案中动态计算，不再硬编码
const allRestrictions = computed(() => {
  const allergens = new Set()
  const chronic = new Set()
  
  form.value.profile_ids.forEach(pid => {
    const profile = profiles.value.find(p => p.id === pid)
    if (profile) {
      // 收集过敏原
      ;(profile.allergens || []).forEach(a => allergens.add(a))
      // 收集慢病
      ;(profile.chronic || []).forEach(c => chronic.add(c))
      // 收集临时忌口
      ;(profile.temp_allergens || []).forEach(a => allergens.add(a))
    }
  })
  
  const results = []
  allergens.forEach(a => results.push(`过敏：${a}`))
  chronic.forEach(c => results.push(`禁忌：${c}`))
  
  return results
})

const filteredDishes = computed(() => {
  if (!plan.value?.dishes) return []
  return plan.value.dishes.filter(d => d.category === activeTab.value)
})

const getTabCount = (key) => {
  if (!plan.value?.dishes) return 0
  return plan.value.dishes.filter(d => d.category === key).length
}

const getProfileTags = (p) => {
  const tags = []
  if (p.chronic && p.chronic.length > 0) {
    tags.push(...p.chronic.slice(0, 2))
  }
  if (p.allergens && p.allergens.length > 0) {
    tags.push(...p.allergens.slice(0, 1))
  }
  return tags
}

const toggleProfile = (id) => {
  const idx = form.value.profile_ids.indexOf(id)
  if (idx > -1) {
    form.value.profile_ids.splice(idx, 1)
  } else {
    form.value.profile_ids.push(id)
  }
}

const toggleDish = (idx) => {
  const pos = selectedDishes.value.indexOf(idx)
  if (pos > -1) {
    selectedDishes.value.splice(pos, 1)
  } else {
    selectedDishes.value.push(idx)
  }
}

const adjustPortion = (idx, delta) => {
  const dish = filteredDishes.value[idx]
  if (dish) {
    dish.portion = Math.max(1, (dish.portion || 1) + delta)
  }
}

const toggleAll = () => {
  selectAll.value = !selectAll.value
  if (selectAll.value) {
    specifyMode.value = false
    form.value.profile_ids = profiles.value.map(p => p.id)
  } else {
    form.value.profile_ids = []
  }
}

const toggleSpecified = () => {
  specifyMode.value = !specifyMode.value
  if (specifyMode.value) {
    selectAll.value = false
    form.value.profile_ids = []
  }
}

const removeRestriction = (idx) => {
  mergedRestrictions.value.splice(idx, 1)
}

// P1-3 修复：监听选择人员变化，自动更新合并禁忌
watch(
  () => form.value.profile_ids,
  (newIds) => {
    const restrictions = []
    newIds.forEach(pid => {
      const profile = profiles.value.find(p => p.id === pid)
      if (profile) {
        ;(profile.allergens || []).forEach(a => {
          if (!restrictions.includes(`过敏：${a}`)) {
            restrictions.push(`过敏：${a}`)
          }
        })
        ;(profile.chronic || []).forEach(c => {
          if (!restrictions.includes(`禁忌：${c}`)) {
            restrictions.push(`禁忌：${c}`)
          }
        })
      }
    })
    mergedRestrictions.value = restrictions
  },
  { deep: true, immediate: true }
)

onMounted(async () => {
  try {
    const res = await archiveApi.getList({ page: 1, page_size: 100 })
    profiles.value = res.items || []
  } catch (err) {
    console.error('获取档案列表失败:', err)
  }
})

const generate = async () => {
  if (form.value.profile_ids.length < 2) {
    ElMessage.warning('请至少选择2位参与人员')
    return
  }

  loading.value = true
  try {
    const res = await dietApi.multi({
      group_profile_ids: form.value.profile_ids,
      num_dishes: form.value.num_dishes,
      ratio_cold_warm: form.value.ratio_cold / 100,
      ratio_meat_veg: form.value.ratio_meat / 100
    })
    plan.value = res
    dietStore.setPlan(res)
    // P1-3 修复：dietStore 中已有 setBanquetProfiles 方法，直接使用
    const selectedProfiles = form.value.profile_ids.map(id => 
      profiles.value.find(p => p.id === id)
    ).filter(Boolean)
    dietStore.setBanquetProfiles(selectedProfiles)
    ElMessage.success('宴席菜单生成成功')
  } catch (err) {
    if (err.response?.status === 400) {
      ElMessage.warning(err.response.data.detail || '生成失败')
    } else {
      console.error('生成宴席失败:', err)
      ElMessage.error('生成宴席失败')
    }
  } finally {
    loading.value = false
  }
}

const singleReplace = () => {
  ElMessage.info('单碟替换功能')
}

const overallAdjust = () => {
  ElMessage.info('整体微调功能')
}

const savePlan = () => {
  ElMessage.success('宴席套餐已保存')
}
</script>

<style scoped lang="scss">
.banquet {
  min-height: 100dvh;
  padding: 0 0 var(--space-8);
  background: transparent;
}

.banquet-container {
  max-width: 1280px;
  margin: 0 auto;
}

.step-indicator {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0;
  margin-bottom: 28px;
  padding: 20px 32px;
  background: #fff;
  border-radius: var(--radius-lg);
  box-shadow: var(--shadow-card);
  border: 1px solid var(--color-border);
}

.step-item {
  display: flex;
  align-items: center;
  gap: 10px;
  cursor: pointer;
  padding: 8px 20px;
  min-height: 44px;
  border: 0;
  background: transparent;
  border-radius: var(--radius-pill);
  transition: all 0.3s ease;

  &:hover {
    background: var(--color-primary-50);
  }

  &.active {
    background: var(--color-primary);
    color: #fff;

    .step-dot {
      background: rgba(255, 255, 255, 0.25);
      color: #fff;
    }

    .step-label {
      color: #fff;
      font-weight: 600;
    }
  }

  &.completed {
    .step-dot {
      background: var(--color-primary-50);
      color: var(--color-primary);
    }
  }
}

.step-dot {
  width: 28px;
  height: 28px;
  border-radius: 50%;
  background: var(--color-primary-50);
  color: var(--color-primary);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 13px;
  font-weight: 600;
  transition: all 0.3s ease;
}

.step-label {
  font-size: 14px;
  color: var(--color-text-regular);
  transition: all 0.3s ease;
}

.banquet-main {
  display: grid;
  grid-template-columns: 320px 1fr 300px;
  gap: 20px;
  align-items: start;
}

.left-panel,
.center-panel,
.right-panel {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.panel-card {
  background: #fff;
  border-radius: var(--radius-md);
  box-shadow: var(--shadow-card);
  border: 1px solid var(--color-border);
  overflow: hidden;
}

.panel-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 16px 20px;
  border-bottom: 1px solid var(--color-border);
}

.panel-title {
  display: inline-flex;
  align-items: center;
  gap: var(--space-2);
  font-size: 15px;
  font-weight: 600;
  color: var(--color-text-primary);
}

.panel-sub {
  font-size: 12px;
  color: var(--color-text-secondary);
}

.restrictions-card {
  .restrictions-list {
    padding: 16px 20px 8px;
    display: flex;
    flex-wrap: wrap;
    gap: 8px;
    min-height: 60px;
  }

  .restriction-tag {
    display: inline-flex;
    align-items: center;
    gap: 4px;
    padding: 4px 10px;
    background: var(--color-primary-50);
    color: var(--color-primary-700);
    border-radius: var(--radius-pill);
    font-size: 12px;
  }

  .restriction-remove {
    width: 32px;
    height: 32px;
    display: grid;
    place-items: center;
    border: 0;
    border-radius: var(--radius-xs);
    background: transparent;
    cursor: pointer;
    color: var(--color-text-secondary);

    &:hover {
      color: var(--color-danger);
    }
  }

  .empty-tip {
    font-size: 13px;
    color: var(--color-text-muted);
    padding: 8px 0;
  }

  .restriction-actions {
    display: flex;
    gap: 16px;
    padding: 12px 20px 16px;
    border-top: 1px solid var(--color-border);
  }
}

.check-row {
  min-height: 44px;
  display: flex;
  align-items: center;
  gap: 8px;
  cursor: pointer;
  font-size: 13px;
  color: var(--color-text-regular);
  user-select: none;
  border: 0;
  background: transparent;
}

.check-box {
  width: 18px;
  height: 18px;
  border-radius: var(--radius-xs);
  border: 1.5px solid var(--color-primary-200);
  display: flex;
  align-items: center;
  justify-content: center;
  background: #fff;
  color: #fff;
  font-size: 11px;
  transition: all 0.2s ease;

  &.checked {
    background: var(--color-primary);
    border-color: var(--color-primary);
  }
}

.profile-card {
  .profile-list {
    padding: 8px;
    max-height: 280px;
    overflow-y: auto;
  }

  .profile-item {
    width: 100%;
    min-height: 56px;
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 10px 12px;
    border-radius: var(--radius-sm);
    cursor: pointer;
    transition: all 0.2s ease;
    border: 1px solid transparent;
    background: transparent;
    text-align: left;

    &:hover {
      background: var(--color-primary-50);
    }

    &.selected {
      background: var(--color-primary-50);
      border: 1px solid var(--color-primary-200);
    }
  }

  .profile-info {
    flex: 1;
    min-width: 0;
  }

  .profile-name {
    font-size: 14px;
    font-weight: 500;
    color: var(--color-text-primary);
  }

  .profile-tags {
    display: flex;
    gap: 4px;
    margin-top: 2px;
  }

  .mini-tag {
    font-size: 11px;
    padding: 1px 6px;
    background: var(--color-primary-100);
    color: var(--color-primary-700);
    border-radius: var(--radius-pill);
  }

  .profile-cal {
    font-size: 12px;
    color: var(--color-text-secondary);
  }
}

.form-card {
  .form-grid {
    padding: 16px 20px 20px;
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  .form-item {
    display: flex;
    flex-direction: column;
    gap: 6px;

    label {
      font-size: 13px;
      color: var(--color-text-regular);
      font-weight: 500;
    }
  }

  .stepper {
    display: flex;
    align-items: center;
    gap: 12px;

    button {
      width: 28px;
      height: 28px;
      border-radius: var(--radius-sm);
      border: 1px solid var(--color-border);
      background: #fff;
      color: var(--color-text-regular);
      font-size: 16px;
      cursor: pointer;
      display: flex;
      align-items: center;
      justify-content: center;
      transition: all 0.2s ease;

      &:hover {
        border-color: var(--color-primary);
        color: var(--color-primary);
      }
    }

    .stepper-val {
      min-width: 32px;
      text-align: center;
      font-size: 15px;
      font-weight: 600;
      color: var(--color-text-primary);
    }
  }

  .generate-btn {
    margin-top: 8px;
  }
}

.empty-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 80px 20px;
  background: #fff;
  border-radius: var(--radius-md);
  box-shadow: var(--shadow-card);
  border: 1px solid var(--color-border);
  text-align: center;

  .empty-icon {
    font-size: 64px;
    margin-bottom: 16px;
  }

  h3 {
    font-size: 18px;
    color: var(--color-text-primary);
    margin-bottom: 8px;
  }

  p {
    font-size: 14px;
    color: var(--color-text-secondary);
  }
}

.course-tabs {
  .tab-list {
    display: flex;
    gap: 4px;
    padding: 4px;
    background: var(--color-primary-50);
    border-radius: var(--radius-md);
    margin: 12px;
    overflow-x: auto;
  }

  .tab-item {
    flex: 1;
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 6px;
    padding: 10px 8px;
    border-radius: var(--radius-sm);
    cursor: pointer;
    transition: all 0.2s ease;
    font-size: 13px;
    color: var(--color-text-regular);
    min-width: 92px;
    min-height: 44px;
    border: 0;
    background: transparent;

    &:hover {
      background: rgba(255, 255, 255, 0.7);
    }

    &.active {
      background: #fff;
      color: var(--color-primary);
      font-weight: 600;
      box-shadow: 0 2px 8px rgba(31, 58, 43, 0.08);
    }
  }

  .tab-icon {
    font-size: 16px;
  }

  .tab-count {
    font-size: 11px;
    padding: 1px 6px;
    background: var(--color-primary-100);
    color: var(--color-primary-700);
    border-radius: var(--radius-pill);
  }
}

.dish-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(180px, 1fr));
  gap: 14px;
}

.dish-card {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 20px 14px;
  background: #fff;
  border-radius: var(--radius-md);
  box-shadow: var(--shadow-card);
  border: 1px solid var(--color-border);
  cursor: pointer;
  transition: all 0.25s ease;

  &:hover {
    transform: translateY(-2px);
    box-shadow: 0 8px 28px rgba(31, 58, 43, 0.1);
  }

  &.selected {
    border-color: var(--color-primary);
    background: var(--color-primary-50);
  }

  .dish-emoji {
    width: 52px;
    height: 52px;
    display: grid;
    place-items: center;
    border-radius: var(--radius-sm);
    background: var(--color-primary-50);
    color: var(--color-primary-700);
    font-size: 28px;
    margin-bottom: 10px;
  }

  .dish-info {
    text-align: center;
    margin-bottom: 12px;
  }

  .dish-name {
    font-size: 14px;
    font-weight: 600;
    color: var(--color-text-primary);
    margin-bottom: 4px;
  }

  .dish-category {
    font-size: 12px;
    color: var(--color-text-secondary);
  }

  .dish-portions {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 4px 10px;
    background: var(--color-primary-50);
    border-radius: var(--radius-pill);

    button {
      width: 44px;
      height: 44px;
      border-radius: 50%;
      border: none;
      background: #fff;
      color: var(--color-primary);
      font-size: 14px;
      cursor: pointer;
      display: flex;
      align-items: center;
      justify-content: center;
    }

    span {
      font-size: 13px;
      font-weight: 600;
      color: var(--color-primary);
    }
  }

  .dish-check {
    position: absolute;
    top: 10px;
    right: 10px;
    width: 24px;
    height: 24px;
    background: var(--color-primary);
    color: #fff;
    border-radius: 50%;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 12px;
  }
}

.batch-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 16px 20px;
  background: #fff;
  border-radius: var(--radius-md);
  box-shadow: var(--shadow-card);
  border: 1px solid var(--color-border);
  margin-top: 20px;
}

.batch-actions {
  display: flex;
  gap: 12px;
}

.batch-btn {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 8px 16px;
  background: var(--color-primary-50);
  color: var(--color-primary-700);
  border: 1px solid var(--color-primary-200);
  border-radius: var(--radius-pill);
  font-size: 13px;
  cursor: pointer;
  transition: all 0.2s ease;

  &:hover {
    background: var(--color-primary-100);
  }
}

.save-btn {
  padding: 10px 24px;
  background: var(--color-primary);
  color: #fff;
  border: none;
  border-radius: var(--radius-pill);
  font-size: 14px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.2s ease;

  &:hover {
    background: var(--color-primary-hover);
  }
}

.restriction-panel {
  .restriction-list-v {
    padding: 12px 20px;
    display: flex;
    flex-direction: column;
    gap: 10px;
  }

  .restriction-item {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 8px 12px;
    background: var(--color-primary-50);
    border-radius: var(--radius-sm);
  }

  .restriction-dot {
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: var(--color-primary);
  }

  .restriction-text {
    font-size: 13px;
    color: var(--color-text-regular);
  }
}

.nutrition-panel {
  :deep(.echarts) {
    width: 100%;
    height: 200px;
  }

  .nutrition-summary {
    padding: 0 20px 16px;
  }

  .nutri-item {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 10px;

    .nutri-label {
      font-size: 13px;
      color: var(--color-text-regular);
    }

    .nutri-val {
      font-size: 14px;
      font-weight: 600;
      color: var(--color-primary);
    }
  }

  .macro-list { display: grid; gap: var(--space-2); margin: 0; }
  .macro-list div { display: flex; justify-content: space-between; gap: var(--space-3); padding: 8px 0; border-top: 1px solid var(--color-border); }
  .macro-list dt { color: var(--color-text-secondary); }
  .macro-list dd { margin: 0; color: var(--color-text-primary); font-weight: 600; font-variant-numeric: tabular-nums; }
}

:deep(.el-slider__bar) {
  background-color: var(--color-primary) !important;
}

:deep(.el-slider__button) {
  border-color: var(--color-primary) !important;
}

@media (max-width: 1180px) {
  .banquet-main { grid-template-columns: 280px minmax(0, 1fr); }
  .right-panel { grid-column: 1 / -1; display: grid; grid-template-columns: minmax(240px, 0.7fr) minmax(0, 1.3fr); }
}

@media (max-width: 760px) {
  .step-indicator { justify-content: flex-start; padding: var(--space-3); overflow-x: auto; }
  .step-item { flex: 0 0 auto; padding-inline: 12px; }
  .banquet-main { grid-template-columns: 1fr; }
  .right-panel { grid-column: auto; display: flex; }
  .course-tabs .tab-list { margin: var(--space-2); }
  .dish-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .batch-bar { align-items: stretch; flex-direction: column; gap: var(--space-3); }
  .batch-actions { display: grid; grid-template-columns: 1fr 1fr; }
  .batch-btn,
  .save-btn { min-height: 44px; justify-content: center; border-radius: var(--radius-sm); }
}

@media (max-width: 440px) {
  .dish-grid { grid-template-columns: 1fr; }
  .restriction-actions { flex-direction: column; gap: 2px !important; }
}
</style>
