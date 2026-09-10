<template>
  <div class="archive-page">
    <div class="page-header">
      <div>
        <h1 class="page-title">我的健康档案</h1>
        <p class="page-desc">管理个人健康档案，定制专属饮食标准</p>
      </div>
      <el-button type="primary" @click="openDialog()">
        <el-icon style="margin-right: 6px;"><Plus /></el-icon>
        新建档案
      </el-button>
    </div>

    <div class="archive-layout">
      <!-- 左侧档案列表 -->
      <aside class="profile-list">
        <div class="profile-list-inner">
          <div
            v-for="p in profiles"
            :key="p.id"
            class="profile-item"
            :class="{ active: currentProfile?.id === p.id }"
            @click="selectProfile(p)"
          >
            <div class="profile-avatar">
              <span>{{ (p.name || '?').charAt(0) }}</span>
            </div>
            <div class="profile-info">
              <div class="profile-name">{{ p.name }}</div>
              <div class="profile-meta">
                <el-tag
                  v-for="(c, i) in (p.chronic || []).slice(0, 2)"
                  :key="i"
                  size="small"
                  class="chronic-tag"
                >
                  {{ c }}
                </el-tag>
                <span v-if="p.age" class="age">{{ p.age }}岁</span>
              </div>
            </div>
            <el-icon class="profile-arrow"><ArrowRight /></el-icon>
          </div>

          <div v-if="!profiles.length" class="empty-profiles">
            <div class="empty-icon">👤</div>
            <div>还没有档案</div>
          </div>
        </div>
      </aside>

      <!-- 右侧档案详情 -->
      <section class="profile-detail" v-if="currentProfile">
        <div class="detail-header">
          <div class="detail-title-row">
            <div class="detail-title">档案详情</div>
            <div class="detail-sub">更新于 {{ formatDate(currentProfile.updated_at || currentProfile.created_at) }}</div>
          </div>
          <div class="detail-actions">
            <el-button @click="openDialog(currentProfile)">
              <el-icon style="margin-right: 6px;"><Edit /></el-icon>
              编辑
            </el-button>
            <el-button type="danger" plain @click="deleteProfile(currentProfile.id)">
              <el-icon style="margin-right: 6px;"><Delete /></el-icon>
              删除
            </el-button>
          </div>
        </div>

        <div class="detail-grid">
          <div class="detail-col">
            <div class="info-card">
              <div class="info-card-title">基本信息</div>
              <div class="info-row">
                <span class="label">姓名</span>
                <span class="value">{{ currentProfile.name || '—' }}</span>
              </div>
              <div class="info-row">
                <span class="label">性别</span>
                <span class="value">{{ currentProfile.sex === 'female' ? '女' : currentProfile.sex === 'male' ? '男' : '—' }}</span>
              </div>
              <div class="info-row">
                <span class="label">年龄</span>
                <span class="value">{{ currentProfile.age || '—' }}</span>
              </div>
              <div class="info-row">
                <span class="label">身高</span>
                <span class="value">{{ currentProfile.height_cm ? currentProfile.height_cm + ' cm' : '—' }}</span>
              </div>
              <div class="info-row">
                <span class="label">体重</span>
                <span class="value">{{ currentProfile.weight_kg ? currentProfile.weight_kg + ' kg' : '—' }}</span>
              </div>
            </div>

            <div class="info-card">
              <div class="info-card-title">BMI 评估</div>
              <div class="bmi-display">
                <div class="bmi-value">{{ calcBmi }}</div>
                <div class="bmi-info">
                  <div class="bmi-level" :class="bmiLevelClass">{{ bmiLevel }}</div>
                  <div class="bmi-hint">
                    正常范围：18.5 - 24
                  </div>
                </div>
              </div>
              <div class="bmi-bar">
                <div class="bmi-track">
                  <div
                    class="bmi-fill"
                    :style="{ width: Math.min(calcBmi / 40 * 100, 100) + '%' }"
                  ></div>
                  <div
                    class="bmi-marker"
                    :style="{ left: Math.min(calcBmi / 40 * 100, 100) + '%' }"
                  ></div>
                  <div class="bmi-range bmi-range-low" :style="{ left: '46%' }"></div>
                  <div class="bmi-range bmi-range-high" :style="{ left: '60%' }"></div>
                </div>
                <div class="bmi-scale">
                  <span>15</span><span>18.5</span><span>24</span><span>28</span>
                </div>
              </div>
            </div>
          </div>

          <div class="detail-col">
            <div class="info-card">
              <div class="info-card-title">慢性病</div>
              <div class="tag-list">
                <el-tag
                  v-for="c in (currentProfile.chronic || [])"
                  :key="c"
                  class="disease-tag"
                  type="warning"
                  effect="light"
                >
                  {{ c }}
                </el-tag>
                <span v-if="!currentProfile.chronic?.length" class="empty-tip">暂无记录</span>
              </div>
            </div>

            <div class="info-card">
              <div class="info-card-title">过敏原</div>
              <div class="tag-list">
                <el-tag
                  v-for="a in (currentProfile.allergens || [])"
                  :key="a"
                  class="allergen-tag"
                  type="danger"
                  effect="light"
                >
                  {{ a }}
                </el-tag>
                <span v-if="!currentProfile.allergens?.length" class="empty-tip">暂无记录</span>
              </div>
            </div>

            <div class="info-card">
              <div class="info-card-title">饮食偏好</div>
              <div class="preference-list">
                <div class="preference-item">
                  <span class="pref-label">口味偏好</span>
                  <span class="pref-value">{{ currentProfile.taste_preference || '未设置' }}</span>
                </div>
                <div class="preference-item">
                  <span class="pref-label">营养目标</span>
                  <span class="pref-value">{{ currentProfile.nutrition_goal || '未设置' }}</span>
                </div>
                <div class="preference-item">
                  <span class="pref-label">每日热量目标</span>
                  <span class="pref-value">{{ currentProfile.target_calories ? currentProfile.target_calories + ' kcal' : '未设置' }}</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      <section v-else class="no-profile">
        <div class="no-profile-icon">📋</div>
        <div class="no-profile-text">请选择或新建一个健康档案</div>
      </section>
    </div>

    <!-- 新建/编辑 弹窗 -->
    <el-dialog v-model="showDialog" :title="editingProfile?.id ? '编辑健康档案' : '新建健康档案'" width="620px">
      <el-form :model="form" label-position="top" class="archive-form">
        <div class="form-grid">
          <el-form-item label="姓名">
            <el-input v-model="form.name" placeholder="请输入姓名" />
          </el-form-item>
          <el-form-item label="性别">
            <el-radio-group v-model="form.sex">
              <el-radio-button value="male">男</el-radio-button>
              <el-radio-button value="female">女</el-radio-button>
            </el-radio-group>
          </el-form-item>
          <el-form-item label="年龄">
            <el-input-number v-model="form.age" :min="1" :max="150" controls-position="right" style="width: 100%;" />
          </el-form-item>
          <el-form-item label="身高 (cm)">
            <el-input-number v-model="form.height_cm" :min="50" :max="250" controls-position="right" style="width: 100%;" />
          </el-form-item>
          <el-form-item label="体重 (kg)">
            <el-input-number v-model="form.weight_kg" :min="20" :max="300" controls-position="right" style="width: 100%;" />
          </el-form-item>
          <el-form-item label="每日热量目标 (kcal)">
            <el-input-number v-model="form.target_calories" :min="1000" :max="4000" :step="50" controls-position="right" style="width: 100%;" />
          </el-form-item>
        </div>
        <el-form-item label="慢性病">
          <div class="tag-input-wrapper" @click="focusInput('chronic')">
            <el-tag
              v-for="(item, idx) in form.chronic"
              :key="'c-' + idx"
              closable
              class="selected-tag"
              @close="removeTag('chronic', idx)"
            >{{ item }}</el-tag>
            <el-input
              ref="chronicInputRef"
              v-model="chronicInput"
              :placeholder="form.chronic.length ? '' : '输入后按逗号或回车添加'"
              size="small"
              class="tag-input"
              @keyup.enter="addTags('chronic', chronicInput)"
              @keyup="handleCommaKey($event, 'chronic', chronicInput)"
              @blur="handleInputBlur('chronic')"
            />
          </div>
          <div class="preset-options" v-if="form.chronic.length < chronicOptions.length">
            <span
              v-for="opt in chronicOptions"
              :key="'co-' + opt"
              class="preset-chip"
              :class="{ active: form.chronic.includes(opt) }"
              @click.stop="togglePreset('chronic', opt)"
            >{{ opt }}</span>
          </div>
        </el-form-item>
        <el-form-item label="过敏原">
          <div class="tag-input-wrapper" @click="focusInput('allergens')">
            <el-tag
              v-for="(item, idx) in form.allergens"
              :key="'a-' + idx"
              closable
              class="selected-tag"
              @close="removeTag('allergens', idx)"
            >{{ item }}</el-tag>
            <el-input
              ref="allergenInputRef"
              v-model="allergenInput"
              :placeholder="form.allergens.length ? '' : '输入后按逗号或回车添加'"
              size="small"
              class="tag-input"
              @keyup.enter="addTags('allergens', allergenInput)"
              @keyup="handleCommaKey($event, 'allergens', allergenInput)"
              @blur="handleInputBlur('allergens')"
            />
          </div>
          <div class="preset-options" v-if="form.allergens.length < allergenOptions.length">
            <span
              v-for="opt in allergenOptions"
              :key="'ao-' + opt"
              class="preset-chip"
              :class="{ active: form.allergens.includes(opt) }"
              @click.stop="togglePreset('allergens', opt)"
            >{{ opt }}</span>
          </div>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showDialog = false">取消</el-button>
        <el-button type="primary" @click="saveProfile">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted, watch, nextTick } from 'vue'
import archiveApi from '@/api/archive'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, ArrowRight, Edit, Delete } from '@element-plus/icons-vue'

const profiles = ref([])
const showDialog = ref(false)
const editingProfile = ref(null)
const currentProfile = ref(null)

const form = ref(createEmptyForm())

const chronicOptions = ['高血压', '糖尿病', '痛风', '高血脂', '脂肪肝']
const allergenOptions = ['海鲜', '花生', '鸡蛋', '牛奶', '大豆', '小麦', '坚果']

const chronicInput = ref('')
const allergenInput = ref('')
const chronicInputRef = ref(null)
const allergenInputRef = ref(null)

function splitInput(value) {
  return value
    .split(/[,，;；]/)
    .map(s => s.trim())
    .filter(s => s.length > 0)
}

function addTags(field, raw) {
  if (!raw || !raw.trim()) return
  const parts = splitInput(raw)
  const target = field === 'chronic' ? form.value.chronic : form.value.allergens
  parts.forEach(p => {
    if (!target.includes(p)) target.push(p)
  })
  if (field === 'chronic') {
    chronicInput.value = ''
    nextTick(() => chronicInputRef.value?.focus?.())
  } else {
    allergenInput.value = ''
    nextTick(() => allergenInputRef.value?.focus?.())
  }
}

function removeTag(field, index) {
  const arr = field === 'chronic' ? form.value.chronic : form.value.allergens
  arr.splice(index, 1)
}

function togglePreset(field, opt) {
  const arr = field === 'chronic' ? form.value.chronic : form.value.allergens
  const idx = arr.indexOf(opt)
  if (idx >= 0) {
    arr.splice(idx, 1)
  } else {
    arr.push(opt)
  }
}

function handleCommaKey(e, field, value) {
  if (e.key === ',' || e.key === '，' || e.key === ';' || e.key === '；') {
    e.preventDefault()
    addTags(field, value)
  }
}

function handleInputBlur(field) {
  const val = field === 'chronic' ? chronicInput.value : allergenInput.value
  if (val && val.trim()) {
    addTags(field, val)
  }
}

function focusInput(field) {
  nextTick(() => {
    if (field === 'chronic') {
      chronicInputRef.value?.focus?.()
    } else {
      allergenInputRef.value?.focus?.()
    }
  })
}

function createEmptyForm() {
  return {
    name: '',
    age: null,
    sex: 'male',
    height_cm: null,
    weight_kg: null,
    chronic: [],
    allergens: [],
    taste_preference: '',
    nutrition_goal: '',
    target_calories: null
  }
}

const calcBmi = computed(() => {
  const p = currentProfile.value
  if (!p?.height_cm || !p?.weight_kg) return '--'
  const m = p.height_cm / 100
  return (p.weight_kg / (m * m)).toFixed(1)
})

const bmiLevel = computed(() => {
  const v = parseFloat(calcBmi.value)
  if (isNaN(v)) return '未知'
  if (v < 18.5) return '偏瘦'
  if (v < 24) return '正常'
  if (v < 28) return '超重'
  return '肥胖'
})

const bmiLevelClass = computed(() => {
  const map = { '偏瘦': 'level-low', '正常': 'level-normal', '超重': 'level-high', '肥胖': 'level-high' }
  return map[bmiLevel.value] || 'level-unknown'
})

const formatDate = (d) => {
  if (!d) return '—'
  return new Date(d).toLocaleString('zh-CN', {
    year: 'numeric', month: '2-digit', day: '2-digit',
    hour: '2-digit', minute: '2-digit'
  })
}

onMounted(async () => {
  try {
    const res = await archiveApi.getList({ page: 1, page_size: 100 })
    profiles.value = res.items
    if (res.items.length && !currentProfile.value) {
      currentProfile.value = res.items[0]
    }
  } catch (err) {
    console.error('获取档案列表失败:', err)
  }
})

watch(profiles, (list) => {
  if (list.length && (!currentProfile.value || !list.find(p => p.id === currentProfile.value.id))) {
    currentProfile.value = list[0]
  }
}, { deep: true })

const selectProfile = (p) => {
  currentProfile.value = p
}

const openDialog = (profile) => {
  if (profile) {
    editingProfile.value = profile
    form.value = { ...profile, chronic: [...(profile.chronic || [])], allergens: [...(profile.allergens || [])] }
  } else {
    editingProfile.value = null
    form.value = createEmptyForm()
  }
  chronicInput.value = ''
  allergenInput.value = ''
  showDialog.value = true
}

const deleteProfile = async (id) => {
  try {
    await ElMessageBox.confirm('确定要删除该档案吗？', '提示', { type: 'warning' })
    await archiveApi.delete(id)
    ElMessage.success('删除成功')
    profiles.value = profiles.value.filter(p => p.id !== id)
    if (currentProfile.value?.id === id) {
      currentProfile.value = profiles.value[0] || null
    }
  } catch (err) {
    if (err !== 'cancel') console.error('删除失败:', err)
  }
}

const saveProfile = async () => {
  try {
    if (editingProfile.value?.id) {
      const res = await archiveApi.update(editingProfile.value.id, form.value)
      const idx = profiles.value.findIndex(p => p.id === editingProfile.value.id)
      if (idx !== -1) profiles.value.splice(idx, 1, res)
      currentProfile.value = res
    } else {
      const res = await archiveApi.create(form.value)
      profiles.value.push(res)
      currentProfile.value = res
    }
    ElMessage.success('保存成功')
    showDialog.value = false
  } catch (err) {
    console.error('保存失败:', err)
  }
}
</script>

<style scoped lang="scss">
.archive-page {
  max-width: 1280px;
  margin: 0 auto;
}

.page-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-end;
  margin-bottom: 24px;

  .page-title {
    font-size: 26px;
    font-weight: 700;
    color: var(--color-text-primary);
    margin: 0 0 6px;
  }
  .page-desc {
    font-size: 14px;
    color: var(--color-text-secondary);
    margin: 0;
  }
}

.archive-layout {
  display: grid;
  grid-template-columns: 280px 1fr;
  gap: 24px;
  align-items: start;
}

.profile-list {
  position: sticky;
  top: 88px;
}

.profile-list-inner {
  background: #fff;
  border: 1px solid var(--color-border);
  border-radius: 20px;
  padding: 12px;
  box-shadow: var(--shadow-card);
  max-height: calc(100vh - 140px);
  overflow-y: auto;
}

.profile-item {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 14px;
  border-radius: 14px;
  cursor: pointer;
  transition: all 0.2s ease;
  margin-bottom: 6px;

  &:last-child { margin-bottom: 0; }

  &:hover {
    background: var(--color-primary-50);
  }

  &.active {
    background: linear-gradient(135deg, #E4F4EC 0%, #DCEFE3 100%);
    border: 1px solid var(--color-primary-200);
  }

  .profile-avatar {
    width: 42px;
    height: 42px;
    border-radius: 14px;
    background: linear-gradient(135deg, #5EC49A 0%, #1FA971 100%);
    color: #fff;
    font-weight: 600;
    font-size: 16px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
  }

  .profile-info {
    flex: 1;
    min-width: 0;
    .profile-name {
      font-size: 14px;
      font-weight: 600;
      color: var(--color-text-primary);
      margin-bottom: 4px;
    }
    .profile-meta {
      display: flex;
      flex-wrap: wrap;
      gap: 4px;
      align-items: center;
      .chronic-tag {
        font-size: 11px !important;
        padding: 0 8px !important;
        height: 20px !important;
        line-height: 20px !important;
      }
      .age {
        font-size: 12px;
        color: var(--color-text-muted);
      }
    }
  }

  .profile-arrow {
    color: var(--color-text-muted);
    font-size: 14px;
  }
}

.empty-profiles {
  text-align: center;
  padding: 32px 12px;
  color: var(--color-text-muted);
  font-size: 13px;
  .empty-icon {
    font-size: 32px;
    margin-bottom: 8px;
  }
}

.profile-detail,
.no-profile {
  background: #fff;
  border: 1px solid var(--color-border);
  border-radius: 20px;
  padding: 28px;
  box-shadow: var(--shadow-card);
  min-height: 400px;
}

.no-profile {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  color: var(--color-text-muted);
  .no-profile-icon {
    font-size: 56px;
    margin-bottom: 16px;
  }
  .no-profile-text {
    font-size: 15px;
  }
}

.detail-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 24px;
  padding-bottom: 18px;
  border-bottom: 1px solid var(--color-border);

  .detail-title {
    font-size: 20px;
    font-weight: 600;
    color: var(--color-text-primary);
  }
  .detail-sub {
    font-size: 13px;
    color: var(--color-text-muted);
    margin-top: 4px;
  }
  .detail-actions {
    display: flex;
    gap: 10px;
  }
}

.detail-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 20px;
}

.detail-col {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.info-card {
  background: var(--color-primary-50);
  border: 1px solid var(--color-border);
  border-radius: 16px;
  padding: 20px;

  .info-card-title {
    font-size: 14px;
    font-weight: 600;
    color: var(--color-text-primary);
    margin-bottom: 14px;
    display: flex;
    align-items: center;
    gap: 6px;
  }
}

.info-row {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 8px 0;
  border-bottom: 1px dashed var(--color-border);

  &:last-child { border-bottom: none; }

  .label {
    font-size: 13px;
    color: var(--color-text-secondary);
  }
  .value {
    font-size: 14px;
    font-weight: 500;
    color: var(--color-text-primary);
  }
}

.bmi-display {
  display: flex;
  align-items: center;
  gap: 18px;
  margin-bottom: 16px;

  .bmi-value {
    font-size: 44px;
    font-weight: 700;
    color: var(--color-primary-700);
    line-height: 1;
  }
  .bmi-info {
    .bmi-level {
      font-size: 13px;
      font-weight: 600;
      padding: 3px 10px;
      border-radius: 999px;
      display: inline-block;
      margin-bottom: 4px;

      &.level-low { background: #E3EEF8; color: #3E7CB1; }
      &.level-normal { background: var(--color-primary-100); color: var(--color-primary-700); }
      &.level-high { background: #FDE3E3; color: #D14A52; }
      &.level-unknown { background: var(--color-border); color: var(--color-text-muted); }
    }
    .bmi-hint {
      font-size: 12px;
      color: var(--color-text-muted);
    }
  }
}

.bmi-bar {
  .bmi-track {
    position: relative;
    height: 10px;
    background: #E4EFE8;
    border-radius: 999px;
    overflow: visible;

    .bmi-fill {
      position: absolute;
      top: 0;
      left: 0;
      height: 100%;
      background: linear-gradient(90deg, #5EC49A 0%, #1FA971 100%);
      border-radius: 999px;
      transition: width 0.4s ease;
    }
    .bmi-marker {
      position: absolute;
      top: -4px;
      width: 18px;
      height: 18px;
      background: #fff;
      border: 3px solid var(--color-primary);
      border-radius: 50%;
      transform: translateX(-50%);
      box-shadow: 0 2px 6px rgba(31, 58, 43, 0.2);
    }
    .bmi-range {
      position: absolute;
      top: 0;
      height: 100%;
      width: 1px;
      background: var(--color-primary-200);
    }
  }
  .bmi-scale {
    display: flex;
    justify-content: space-between;
    font-size: 11px;
    color: var(--color-text-muted);
    margin-top: 6px;
  }
}

.tag-list {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;

  .disease-tag,
  .allergen-tag {
    font-size: 12px !important;
    padding: 4px 12px !important;
    height: 24px !important;
    line-height: 18px !important;
  }

  .empty-tip {
    font-size: 13px;
    color: var(--color-text-muted);
  }
}

.preference-list {
  .preference-item {
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: 8px 0;
    border-bottom: 1px dashed var(--color-border);
    &:last-child { border-bottom: none; }
    .pref-label {
      font-size: 13px;
      color: var(--color-text-secondary);
    }
    .pref-value {
      font-size: 14px;
      font-weight: 500;
      color: var(--color-text-primary);
    }
  }
}

/* Form */
.archive-form {
  .form-grid {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 16px 20px;
    margin-bottom: 8px;
  }
  :deep(.el-form-item__label) {
    font-weight: 500;
    color: var(--color-text-regular);
    padding-bottom: 6px;
  }
}

.tag-input-wrapper {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  min-height: 40px;
  padding: 4px 12px;
  border: 1px solid var(--color-border);
  border-radius: 10px;
  background: #fff;
  cursor: text;
  transition: border-color 0.2s ease;

  &:focus-within {
    border-color: var(--color-primary);
    box-shadow: 0 0 0 3px rgba(31, 169, 113, 0.1);
  }
}

.selected-tag {
  margin: 0 !important;
  font-size: 13px !important;
  padding: 0 8px !important;
  height: 26px !important;
  line-height: 26px !important;
  background: var(--color-primary-50) !important;
  color: var(--color-primary) !important;
  border: none !important;
  flex-shrink: 0;

  .el-icon-close {
    font-size: 12px !important;
    margin-left: 4px;
    color: var(--color-text-muted);
  }
}

.tag-input {
  flex: 1;
  min-width: 100px;
  padding: 0;

  :deep(.el-input__wrapper) {
    box-shadow: none !important;
    padding: 0;
    background: transparent;
  }

  :deep(.el-input__inner) {
    font-size: 14px;
    color: var(--color-text-primary);
    height: 30px !important;
    line-height: 30px !important;
  }
}

.preset-options {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 8px;
}

.preset-chip {
  display: inline-block;
  padding: 3px 12px;
  font-size: 12px;
  color: var(--color-text-secondary);
  background: #fff;
  border: 1px solid var(--color-border);
  border-radius: 999px;
  cursor: pointer;
  transition: all 0.15s ease;
  user-select: none;

  &:hover {
    border-color: var(--color-primary);
    color: var(--color-primary);
  }

  &.active {
    background: var(--color-primary);
    border-color: var(--color-primary);
    color: #fff;
  }
}
</style>
