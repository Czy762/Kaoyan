<template>
  <div>
    <h2 class="page-title">单人单餐规划</h2>

    <el-row :gutter="20">
      <!-- Left: Parameters -->
      <el-col :xs="24" :lg="7">
        <el-card shadow="hover">
          <template #header><span>参数配置</span></template>
          <el-form label-width="90px">
            <el-form-item label="健康档案">
              <el-select v-model="form.profile_id" placeholder="选择档案" style="width:100%">
                <el-option v-for="p in profiles" :key="p.id" :label="p.name" :value="p.id" />
              </el-select>
            </el-form-item>
            <el-form-item label="用餐时段">
              <el-radio-group v-model="form.meal_type">
                <el-radio value="breakfast">早餐</el-radio>
                <el-radio value="lunch">午餐</el-radio>
                <el-radio value="dinner">晚餐</el-radio>
                <el-radio value="snack">加餐</el-radio>
              </el-radio-group>
            </el-form-item>
            <el-form-item label="目标热量">
              <el-slider v-model="form.target_calories" :min="300" :max="1200" :step="50" show-input />
            </el-form-item>
            <el-form-item label="临时忌口">
              <el-select v-model="form.temp_allergens" multiple filterable allow-create placeholder="回车添加" style="width:100%">
                <el-option label="花生" value="花生" />
                <el-option label="海鲜" value="海鲜" />
                <el-option label="鸡蛋" value="鸡蛋" />
                <el-option label="牛奶" value="牛奶" />
                <el-option label="大豆" value="大豆" />
                <el-option label="小麦" value="小麦" />
                <el-option label="坚果" value="坚果" />
              </el-select>
            </el-form-item>
            <el-form-item>
              <el-button type="primary" :loading="generating" style="width:100%" @click="handleGenerate">
                <el-icon><MagicStick /></el-icon> 生成膳食方案
              </el-button>
            </el-form-item>
          </el-form>
        </el-card>
      </el-col>

      <!-- Right: Results -->
      <el-col :xs="24" :lg="17">
        <el-card shadow="hover" v-if="result">
          <template #header>
            <div class="result-header flex-center gap-16" style="justify-content:space-between">
              <span>膳食方案</span>
              <div class="gap-8">
                <el-button size="small" @click="handleGenerate">重新生成</el-button>
                <el-button size="small" type="success" @click="router.push('/chat')">微调</el-button>
                <el-button size="small" type="primary" @click="handleSave">保存方案</el-button>
              </div>
            </div>
          </template>

          <el-alert v-if="result.conflicts?.length" :title="'需求冲突：' + result.conflicts.join('；')" type="warning" :closable="false" class="mb-16" />
          <el-alert v-if="result.notes" :title="result.notes" type="info" :closable="false" class="mb-16" />

          <el-row :gutter="12">
            <el-col :xs="12" :sm="8" :md="6" v-for="dish in result.dishes" :key="dish.dish_id">
              <el-card shadow="hover" class="dish-card">
                <div class="dish-name">{{ dish.name }}</div>
                <el-tag size="small" :type="categoryTag(dish.category)">{{ dish.category }}</el-tag>
                <div class="dish-ingredients">{{ dish.ingredients?.slice(0, 4).join('、') }}</div>
                <div class="dish-nutrition">
                  {{ dish.nutrition?.calories }}kcal · P{{ dish.nutrition?.protein }}g
                </div>
              </el-card>
            </el-col>
          </el-row>

          <div class="nutrition-chart" ref="chartRef"></div>
        </el-card>
        <el-empty v-else description="请选择健康档案并点击生成" />
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref, onMounted, nextTick, watch } from 'vue'
import { useRouter } from 'vue-router'
import * as echarts from 'echarts'
import { profileAPI, recommendAPI } from '@/api/modules'
import { ElMessage } from 'element-plus'

const router = useRouter()
const profiles = ref([])
const generating = ref(false)
const result = ref(null)
const chartRef = ref(null)

const form = ref({ profile_id: '', meal_type: 'lunch', target_calories: 600, temp_allergens: [] })

function categoryTag(cat) {
  const map = { cold: '', warm_meat: 'warning', veg: 'success', soup: 'info', staple: '' }
  return map[cat] || ''
}

function renderChart(data) {
  nextTick(() => {
    if (!chartRef.value) return
    const chart = echarts.init(chartRef.value)
    chart.setOption({
      tooltip: { trigger: 'item' },
      legend: { bottom: 0 },
      series: [{
        type: 'pie',
        radius: ['40%', '70%'],
        data: [
          { value: data.total_nutrition?.protein || 0, name: '蛋白质' },
          { value: data.total_nutrition?.fat || 0, name: '脂肪' },
          { value: data.total_nutrition?.carbs || 0, name: '碳水' },
          { value: data.total_nutrition?.purine || 0, name: '嘌呤' },
        ],
        label: { formatter: '{b}: {c}g' },
      }],
    })
  })
}

watch(result, (val) => { if (val) renderChart(val) })

async function handleGenerate() {
  if (!form.value.profile_id) { ElMessage.warning('请先选择健康档案'); return }
  generating.value = true
  try {
    const res = await recommendAPI.single({
      profile_id: form.value.profile_id,
      meal_type: form.value.meal_type,
      target_calories: form.value.target_calories,
      temp_allergens: form.value.temp_allergens,
    })
    result.value = res
  } catch (e) { /* handled by interceptor */ } finally { generating.value = false }
}

async function handleSave() {
  if (!result.value?.id) { ElMessage.warning('请先生成方案'); return }
  ElMessage.success('方案已保存')
  router.push('/history')
}

onMounted(async () => {
  const res = await profileAPI.list({ page: 1, page_size: 50 })
  profiles.value = res.items || []
})
</script>

<style scoped>
.page-title { font-size: 20px; margin-bottom: 20px; }
.result-header { margin-bottom: 0; }
.dish-card { margin-bottom: 12px; cursor: pointer; transition: transform 0.15s; }
.dish-card:hover { transform: scale(1.02); }
.dish-name { font-weight: 600; font-size: 14px; margin-bottom: 4px; }
.dish-ingredients { font-size: 12px; color: var(--color-text-muted); margin: 4px 0; }
.dish-nutrition { font-size: 12px; color: var(--color-text-secondary); }
.nutrition-chart { height: 220px; margin-top: 16px; }
</style>
