<template>
  <div>
    <h2 class="page-title">我的健康档案</h2>

    <el-row :gutter="20">
      <!-- Left: Profile List -->
      <el-col :xs="24" :md="8">
        <el-card shadow="hover">
          <template #header>
            <div class="card-header flex-center gap-16">
              <span>个人档案</span>
              <el-button type="primary" size="small" @click="handleCreate">
                <el-icon><Plus /></el-icon> 新建档案
              </el-button>
            </div>
          </template>
          <div class="profile-list">
            <el-empty v-if="profiles.length === 0" description="暂无健康档案" />
            <el-card
              v-for="p in profiles" :key="p.id"
              class="profile-item"
              :class="{ active: selectedId === p.id }"
              shadow="never"
              @click="selectProfile(p)"
            >
              <div class="profile-item-header">
                <strong>{{ p.name }}</strong>
                <el-tag v-if="p.bmi" :type="bmiType(p.bmi)" size="small">{{ bmiLabel(p.bmi) }}</el-tag>
              </div>
              <div class="profile-tags">
                <el-tag v-for="c in p.chronic" :key="c" size="small" type="danger" class="mt-8">{{ c }}</el-tag>
                <el-tag v-for="a in p.allergens" :key="a" size="small" type="warning" class="mt-8">{{ a }}</el-tag>
              </div>
            </el-card>
          </div>
        </el-card>
      </el-col>

      <!-- Right: Profile Editor -->
      <el-col :xs="24" :md="16">
        <el-card shadow="hover" v-if="selectedProfile">
          <template #header>
            <div class="card-header flex-center gap-16">
              <span>编辑档案 — {{ selectedProfile.name }}</span>
              <el-button type="danger" size="small" @click="handleDelete">
                <el-icon><Delete /></el-icon> 删除
              </el-button>
            </div>
          </template>

          <el-form :model="editForm" label-width="90px" class="profile-form">
            <el-row :gutter="16">
              <el-col :span="12">
                <el-form-item label="姓名"><el-input v-model="editForm.name" /></el-form-item>
              </el-col>
              <el-col :span="12">
                <el-form-item label="年龄"><el-input-number v-model="editForm.age" :min="1" :max="150" /></el-form-item>
              </el-col>
            </el-row>
            <el-row :gutter="16">
              <el-col :span="12">
                <el-form-item label="性别">
                  <el-radio-group v-model="editForm.sex">
                    <el-radio value="male">男</el-radio>
                    <el-radio value="female">女</el-radio>
                  </el-radio-group>
                </el-form-item>
              </el-col>
              <el-col :span="12">
                <el-form-item label="BMI"><strong>{{ calcBMI }}</strong></el-form-item>
              </el-col>
            </el-row>
            <el-row :gutter="16">
              <el-col :span="12">
                <el-form-item label="身高(cm)"><el-input-number v-model="editForm.height_cm" :min="50" :max="250" /></el-form-item>
              </el-col>
              <el-col :span="12">
                <el-form-item label="体重(kg)"><el-input-number v-model="editForm.weight_kg" :min="10" :max="300" /></el-form-item>
              </el-col>
            </el-row>

            <el-form-item label="体检指标">
              <el-input v-model="editForm.indicators_raw" placeholder='{"血糖":5.4,"血压":"120/80"}' />
            </el-form-item>

            <el-form-item label="慢性疾病">
              <el-checkbox-group v-model="editForm.chronic">
                <el-checkbox value="高血压">高血压</el-checkbox>
                <el-checkbox value="糖尿病">糖尿病</el-checkbox>
                <el-checkbox value="痛风">痛风</el-checkbox>
                <el-checkbox value="高血脂">高血脂</el-checkbox>
                <el-checkbox value="冠心病">冠心病</el-checkbox>
              </el-checkbox-group>
            </el-form-item>

            <el-form-item label="过敏原">
              <el-checkbox-group v-model="editForm.allergens">
                <el-checkbox value="花生">花生</el-checkbox>
                <el-checkbox value="海鲜">海鲜</el-checkbox>
                <el-checkbox value="鸡蛋">鸡蛋</el-checkbox>
                <el-checkbox value="牛奶">牛奶</el-checkbox>
                <el-checkbox value="大豆">大豆</el-checkbox>
                <el-checkbox value="小麦">小麦</el-checkbox>
                <el-checkbox value="坚果">坚果</el-checkbox>
              </el-checkbox-group>
            </el-form-item>

            <el-form-item label="口味偏好">
              <el-select v-model="editForm.preferences_raw" multiple placeholder="选择偏好" style="width:100%">
                <el-option label="清淡" value="清淡" />
                <el-option label="咸鲜" value="咸鲜" />
                <el-option label="甜辣" value="甜辣" />
                <el-option label="酸辣" value="酸辣" />
                <el-option label="素食" value="素食" />
              </el-select>
            </el-form-item>

            <el-form-item label="每日目标热量">
              <el-slider v-model="editForm.nutrition_goals_raw" :min="800" :max="3000" :step="100" show-input />
              <span>kcal</span>
            </el-form-item>

            <el-form-item>
              <el-button type="primary" :loading="saving" @click="handleSave">保存档案</el-button>
              <el-button @click="handleCreate">新增档案</el-button>
            </el-form-item>
          </el-form>
        </el-card>
        <el-empty v-else description="请从左侧选择或新建一个健康档案" />
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { profileAPI } from '@/api/modules'
import { ElMessage, ElMessageBox } from 'element-plus'

const profiles = ref([])
const selectedId = ref(null)
const selectedProfile = ref(null)
const saving = ref(false)
const editForm = ref({ name: '', age: null, sex: 'male', height_cm: null, weight_kg: null, chronic: [], allergens: [], preferences_raw: [], nutrition_goals_raw: 2000 })

const calcBMI = computed(() => {
  const h = editForm.value.height_cm, w = editForm.value.weight_kg
  if (!h || !w) return '—'
  return (w / ((h / 100) ** 2)).toFixed(1)
})

function bmiType(bmi) {
  if (bmi < 18.5) return 'info'
  if (bmi < 24) return 'success'
  if (bmi < 28) return 'warning'
  return 'danger'
}
function bmiLabel(bmi) {
  if (bmi < 18.5) return '偏瘦'
  if (bmi < 24) return '正常'
  if (bmi < 28) return '偏胖'
  return '肥胖'
}

async function loadProfiles() {
  const res = await profileAPI.list({ page: 1, page_size: 50 })
  profiles.value = res.items || []
}

function selectProfile(p) {
  selectedId.value = p.id
  selectedProfile.value = p
  editForm.value = {
    name: p.name,
    age: p.age,
    sex: p.sex || 'male',
    height_cm: p.height_cm,
    weight_kg: p.weight_kg,
    chronic: [...p.chronic],
    allergens: [...p.allergens],
    preferences_raw: [...(p.preferences?.likes?.split(',') || [])],
    nutrition_goals_raw: p.nutrition_goals?.target_calories || p.nutrition_goals?.daily_calories || 2000,
  }
}

async function handleCreate() {
  selectedId.value = null
  selectedProfile.value = null
  editForm.value = { name: '', age: null, sex: 'male', height_cm: null, weight_kg: null, chronic: [], allergens: [], preferences_raw: [], nutrition_goals_raw: 2000 }
}

async function handleSave() {
  saving.value = true
  try {
    const data = {
      name: editForm.value.name,
      age: editForm.value.age,
      sex: editForm.value.sex,
      height_cm: editForm.value.height_cm,
      weight_kg: editForm.value.weight_kg,
      chronic: editForm.value.chronic,
      allergens: editForm.value.allergens,
      preferences: { likes: editForm.value.preferences_raw.join(',') },
      nutrition_goals: { target_calories: editForm.value.nutrition_goals_raw },
      indicators: {},
    }
    if (selectedId.value) {
      await profileAPI.update(selectedId.value, data)
      ElMessage.success('档案已更新')
    } else {
      const res = await profileAPI.create(data)
      selectedId.value = res.id
      selectedProfile.value = res
      ElMessage.success('档案已创建')
    }
    await loadProfiles()
  } finally {
    saving.value = false
  }
}

async function handleDelete() {
  if (!selectedId.value) return
  await ElMessageBox.confirm('确定要删除此档案？删除后无法恢复。', '警告', { type: 'warning' })
  await profileAPI.remove(selectedId.value)
  ElMessage.success('档案已删除')
  selectedId.value = null
  selectedProfile.value = null
  await loadProfiles()
}

onMounted(loadProfiles)
</script>

<style scoped>
.page-title { font-size: 20px; margin-bottom: 20px; color: var(--color-text-primary); }
.card-header { justify-content: space-between; }
.profile-list { max-height: 600px; overflow-y: auto; }
.profile-item { cursor: pointer; margin-bottom: 8px; transition: all 0.2s; }
.profile-item:hover { border-color: var(--color-primary); }
.profile-item.active { border-color: var(--color-primary); background: var(--color-light-green); }
.profile-item-header { display: flex; align-items: center; justify-content: space-between; }
.profile-tags { margin-top: 6px; }
.profile-form { max-width: 500px; }
</style>
