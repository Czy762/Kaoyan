<template>
  <div>
    <h2 class="page-title">多人宴席规划</h2>

    <!-- Step Indicator -->
    <el-steps :active="currentStep" finish-status="success" class="mb-24">
      <el-step title="组建用餐组" description="选择参与用餐的用户档案" />
      <el-step title="宴席参数" description="配置菜品数量和比例" />
      <el-step title="生成方案" description="查看并调整菜单" />
    </el-steps>

    <!-- Step 1: Select Profiles -->
    <el-card v-if="currentStep === 0" shadow="hover">
      <template #header>
        <span>选择用餐用户（至少2人）</span>
      </template>
      <el-checkbox-group v-model="selectedProfileIds" class="profile-checkbox-group">
        <el-card v-for="p in profiles" :key="p.id" shadow="never" class="profile-select-card" @click="toggleProfile(p.id)">
          <div class="profile-select-header">
            <strong>{{ p.name }}</strong>
            <el-tag v-if="p.bmi" :type="bmiType(p.bmi)" size="small">{{ bmiLabel(p.bmi) }}</el-tag>
          </div>
          <div class="profile-select-tags">
            <el-tag v-for="c in p.chronic" :key="c" size="small" type="danger">{{ c }}</el-tag>
            <el-tag v-for="a in p.allergens" :key="a" size="small" type="warning">{{ a }}</el-tag>
          </div>
        </el-card>
      </el-checkbox-group>

      <!-- Merged Blacklist Preview -->
      <el-alert v-if="mergedAllergens.length > 0" :title="`全员合并禁忌黑名单: ${mergedAllergens.join('、')}`" type="error" :closable="false" class="mt-16" />
      <el-alert v-if="mergedChronics.length > 0" :title="`合并慢病: ${mergedChronics.join('、')}`" type="warning" :closable="false" class="mt-8" />

      <el-button type="primary" :disabled="selectedProfileIds.length < 2" class="mt-16" @click="currentStep = 1">
        下一步
      </el-button>
    </el-card>

    <!-- Step 2: Banquet Parameters -->
    <el-card v-if="currentStep === 1" shadow="hover">
      <template #header><span>宴席参数配置</span></template>
      <el-form label-width="120px">
        <el-form-item label="用餐人数"><el-input-number v-model="form.num_people" :min="2" :max="20" /></el-form-item>
        <el-form-item label="菜品总数">
          <el-slider v-model="form.num_dishes" :min="4" :max="20" :step="2" show-input style="width:300px" />
        </el-form-item>
        <el-form-item label="冷热比例">
          <el-slider v-model="form.ratio_cold" :min="0" :max="50" show-input style="width:300px" />
          <span>凉菜 {{ form.ratio_cold }}% / 热菜 {{ 100 - form.ratio_cold }}%</span>
        </el-form-item>
        <el-form-item label="荤素比例">
          <el-slider v-model="form.ratio_meat" :min="30" :max="80" show-input style="width:300px" />
          <span>肉类 {{ form.ratio_meat }}% / 素食 {{ 100 - form.ratio_meat }}%</span>
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="form.notes" type="textarea" :rows="2" placeholder="如：生日宴、商务接待等" />
        </el-form-item>
        <el-form-item>
          <el-button @click="currentStep = 0">上一步</el-button>
          <el-button type="primary" :loading="generating" @click="handleGenerate">生成宴席方案</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- Step 3: Results -->
    <el-row v-if="currentStep === 2 && result" :gutter="20">
      <el-col :xs="24" :lg="17">
        <el-card shadow="hover">
          <template #header>
            <div class="flex-center gap-16" style="justify-content:space-between">
              <span>宴席菜单</span>
              <div class="gap-8">
                <el-button size="small" @click="currentStep = 1">重新配置</el-button>
                <el-button size="small" type="success" @click="router.push('/chat')">整体微调</el-button>
                <el-button size="small" type="primary" @click="handleSave">保存宴席套餐</el-button>
              </div>
            </div>
          </template>

          <el-alert v-if="result.notes" :title="result.notes" type="info" :closable="false" class="mb-16" />

          <div class="menu-sections">
            <div v-for="section in menuSections" :key="section.category">
              <h4 class="section-title">{{ section.label }}</h4>
              <el-row :gutter="10">
                <el-col :xs="12" :sm="8" :md="6" v-for="dish in section.dishes" :key="dish.dish_id">
                  <el-card shadow="hover" class="dish-card">
                    <div class="dish-name">{{ dish.name }}</div>
                    <div class="dish-ingredients">{{ dish.ingredients?.slice(0, 3).join('、') }}</div>
                    <div class="dish-nutrition">{{ dish.nutrition?.calories }}kcal</div>
                    <el-button size="small" text @click="handleReplace(dish)">换一道</el-button>
                  </el-card>
                </el-col>
              </el-row>
            </div>
          </div>
        </el-card>
      </el-col>

      <el-col :xs="24" :lg="7">
        <el-card shadow="hover" class="mb-16">
          <template #header><span>全员禁忌对照</span></template>
          <div class="blacklist-table">
            <div v-for="pid in selectedProfileIds" :key="pid" class="blacklist-item">
              <strong>{{ profiles.find(p => p.id === pid)?.name || pid }}</strong>
              <div>
                <el-tag v-for="a in (profiles.find(p => p.id === pid)?.allergens || [])" :key="a" size="small" type="danger">{{ a }}</el-tag>
                <el-tag v-for="c in (profiles.find(p => p.id === pid)?.chronic || [])" :key="c" size="small" type="warning">{{ c }}</el-tag>
              </div>
            </div>
          </div>
        </el-card>

        <el-card shadow="hover">
          <template #header><span>分人营养摄入</span></template>
          <div class="per-person-chart" ref="perPersonChartRef"></div>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, nextTick, watch } from 'vue'
import { useRouter } from 'vue-router'
import * as echarts from 'echarts'
import { profileAPI, recommendAPI } from '@/api/modules'
import { ElMessage } from 'element-plus'

const router = useRouter()
const currentStep = ref(0)
const profiles = ref([])
const selectedProfileIds = ref([])
const generating = ref(false)
const result = ref(null)
const perPersonChartRef = ref(null)

const form = ref({ num_people: 4, num_dishes: 8, ratio_cold: 30, ratio_meat: 60, notes: '' })

const mergedAllergens = computed(() => {
  const set = new Set()
  selectedProfileIds.value.forEach(id => {
    const p = profiles.value.find(x => x.id === id)
    ;(p?.allergens || []).forEach(a => set.add(a))
  })
  return [...set]
})
const mergedChronics = computed(() => {
  const set = new Set()
  selectedProfileIds.value.forEach(id => {
    const p = profiles.value.find(x => x.id === id)
    ;(p?.chronic || []).forEach(c => set.add(c))
  })
  return [...set]
})

const menuSections = computed(() => {
  if (!result.value?.dishes) return []
  const sections = { cold: { label: '🥗 凉菜', dishes: [] }, warm_meat: { label: '🥩 热荤', dishes: [] }, veg: { label: '🥬 素菜', dishes: [] }, soup: { label: '🍲 汤品', dishes: [] }, staple: { label: '🍚 主食', dishes: [] } }
  result.value.dishes.forEach(d => {
    const cat = d.category || 'other'
    if (sections[cat]) sections[cat].dishes.push(d)
    else sections.other = sections.other || { label: '🍽️ 其他', dishes: [] }, sections.other.dishes.push(d)
  })
  return Object.values(sections).filter(s => s.dishes.length > 0)
})

function toggleProfile(id) {
  const idx = selectedProfileIds.value.indexOf(id)
  idx >= 0 ? selectedProfileIds.value.splice(idx, 1) : selectedProfileIds.value.push(id)
}

function bmiType(bmi) { if (bmi < 18.5) return 'info'; if (bmi < 24) return 'success'; if (bmi < 28) return 'warning'; return 'danger' }
function bmiLabel(bmi) { if (bmi < 18.5) return '偏瘦'; if (bmi < 24) return '正常'; if (bmi < 28) return '偏胖'; return '肥胖' }

function renderPerPersonChart() {
  nextTick(() => {
    if (!perPersonChartRef.value || !result.value?.per_person_nutrition?.length) return
    const chart = echarts.init(perPersonChartRef.value)
    const persons = result.value.per_person_nutrition
    chart.setOption({
      tooltip: { trigger: 'axis' },
      legend: { data: ['热量', '蛋白', '脂肪', '碳水'], bottom: 0 },
      xAxis: { type: 'category', data: persons.map(p => p.name || p.profile_id) },
      yAxis: { type: 'value' },
      series: [
        { name: '热量', type: 'bar', data: persons.map(p => p.calories || 0) },
        { name: '蛋白', type: 'bar', data: persons.map(p => p.protein || 0) },
        { name: '脂肪', type: 'bar', data: persons.map(p => p.fat || 0) },
        { name: '碳水', type: 'bar', data: persons.map(p => p.carbs || 0) },
      ],
    })
  })
}

watch(result, renderPerPersonChart)

async function handleGenerate() {
  if (selectedProfileIds.value.length < 2) { ElMessage.warning('请至少选择2位用户'); return }
  generating.value = true
  try {
    const res = await recommendAPI.multi({
      group_profile_ids: selectedProfileIds.value,
      num_dishes: form.value.num_dishes,
      ratio_cold_warm: form.value.ratio_cold / 100,
      ratio_meat_veg: form.value.ratio_meat / 100,
    })
    result.value = res
    currentStep.value = 2
  } catch (e) { /* handled by interceptor */ } finally { generating.value = false }
}

function handleReplace(dish) {
  router.push({ path: '/chat', query: { action: 'replace', dish_id: dish.dish_id, dish_name: dish.name } })
}

function handleSave() {
  ElMessage.success('宴席套餐已保存')
  router.push('/history')
}

onMounted(async () => {
  const res = await profileAPI.list({ page: 1, page_size: 50 })
  profiles.value = res.items || []
})
</script>

<style scoped>
.page-title { font-size: 20px; margin-bottom: 20px; }
.profile-checkbox-group { display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 12px; }
.profile-select-card { cursor: pointer; transition: all 0.2s; }
.profile-select-card:hover { border-color: var(--color-primary); }
.profile-select-header { display: flex; justify-content: space-between; align-items: center; }
.profile-select-tags { margin-top: 6px; }
.menu-sections { margin-top: 16px; }
.section-title { font-size: 15px; margin: 12px 0 8px; color: var(--color-dark-green); border-left: 3px solid var(--color-primary); padding-left: 8px; }
.dish-card { margin-bottom: 8px; cursor: pointer; }
.dish-name { font-weight: 600; font-size: 14px; }
.dish-ingredients { font-size: 12px; color: var(--color-text-muted); }
.dish-nutrition { font-size: 12px; color: var(--color-text-secondary); }
.blacklist-table { max-height: 300px; overflow-y: auto; }
.blacklist-item { margin-bottom: 12px; }
.blacklist-item strong { display: block; margin-bottom: 4px; }
.per-person-chart { height: 220px; }
</style>
