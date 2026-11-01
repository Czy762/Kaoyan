<template>
  <div class="profile-page">
    <div class="page-header">
      <h2>个人中心</h2>
      <p>查看和管理您的账户信息</p>
    </div>

    <el-row :gutter="24">
      <!-- 左列：账户信息 + 备考档案 + 助手记忆 -->
      <el-col :xs="24" :lg="10">
        <div v-loading="userLoading" class="info-card">
          <el-alert v-if="userError" class="account-alert" type="warning" :closable="false" show-icon title="账户信息未能刷新，当前显示本地缓存内容。" />
          <div class="info-header">
            <div class="avatar">
              <span>{{ userInfo.display_name?.charAt(0) || userInfo.username?.charAt(0) || 'U' }}</span>
            </div>
            <div class="user-main">
              <h3 class="user-name">{{ userInfo.display_name || '用户' }}</h3>
              <div class="user-sub">
                <el-tag :type="roleTagType" size="small" round>{{ roleLabel }}</el-tag>
                <span class="user-id">ID: {{ userInfo.id }}</span>
              </div>
            </div>
          </div>

          <el-descriptions :column="1" border class="info-desc">
            <el-descriptions-item label="用户名">
              {{ userInfo.username }}
            </el-descriptions-item>
            <el-descriptions-item label="昵称">
              {{ userInfo.display_name || '未设置' }}
            </el-descriptions-item>
            <el-descriptions-item label="角色">
              {{ roleLabel }}
            </el-descriptions-item>
            <el-descriptions-item label="账户状态">
              <el-tag v-if="userInfo.frozen" type="danger" size="small">已冻结</el-tag>
              <el-tag v-else type="success" size="small">正常</el-tag>
            </el-descriptions-item>
          </el-descriptions>
          <div class="profile-export-row">
            <el-button size="small" :loading="exporting" @click="exportMyData">
              <el-icon><Download /></el-icon>导出我的数据
            </el-button>
            <span class="profile-export-hint">备份档案、记忆、错题、计划与对话记录（JSON）</span>
          </div>
        </div>

        <section class="info-card profile-card" aria-labelledby="profile-title">
          <div class="card-title">
            <el-icon><User /></el-icon>
            <span id="profile-title">备考档案</span>
          </div>
          <p class="memory-intro">填写目标院校、专业与薄弱科目，问答助手会结合这些信息个性化回答。</p>
          <el-form :model="profileForm" label-position="top" class="profile-form">
            <el-form-item label="档案名称">
              <el-input v-model="profileForm.name" placeholder="如：408 考研冲刺" maxlength="50" />
            </el-form-item>
            <div class="form-row">
              <el-form-item label="目标院校">
                <el-input v-model="profileForm.target_school" placeholder="如：浙江大学" />
              </el-form-item>
              <el-form-item label="目标专业">
                <el-input v-model="profileForm.target_major" placeholder="如：计算机技术" />
              </el-form-item>
            </div>
            <el-form-item label="薄弱科目">
              <el-checkbox-group v-model="profileForm.weak_subjects" class="weak-group">
                <el-checkbox v-for="s in ['数学', '英语', '政治', '专业课']" :key="s" :value="s" :label="s" />
              </el-checkbox-group>
            </el-form-item>
            <el-form-item label="每日学习时长（小时）">
              <el-input-number v-model="profileForm.daily_hours" :min="1" :max="16" :step="1" />
            </el-form-item>
            <el-form-item>
              <el-button type="primary" :loading="profileSaving" :disabled="!profileForm.name.trim()" @click="saveProfile">
                {{ currentProfileId ? '更新档案' : '保存档案' }}
              </el-button>
            </el-form-item>
          </el-form>

          <template v-if="profiles.length > 1">
            <el-divider content-position="left">我的档案</el-divider>
            <div class="profile-list">
              <div v-for="p in profiles" :key="p.id" class="profile-row" :class="{ active: p.id === currentProfileId }">
                <span class="profile-row-name">{{ p.name }}<template v-if="p.is_default">（默认）</template></span>
                <div class="profile-row-actions">
                  <el-button size="small" text type="primary" @click="switchProfile(p)">使用</el-button>
                  <el-button v-if="!p.is_default" size="small" text type="danger" @click="removeProfile(p)">删除</el-button>
                </div>
              </div>
            </div>
          </template>
        </section>

        <section class="info-card memory-card" aria-labelledby="memory-title">
          <div class="card-title">
            <el-icon><View /></el-icon>
            <span id="memory-title">助手记忆（{{ memories.length }}）</span>
          </div>
          <p class="memory-intro">对话中说「记住…」的内容会先进入待确认；确认后助手回答时才会使用。</p>

          <div v-if="memoryLoading" class="memory-loading"><el-skeleton :rows="2" animated /></div>
          <EmptyState v-else-if="memories.length === 0" compact title="还没有助手记忆" sub="在问答大厅告诉助手你的目标院校、薄弱科目，它会记住">
            <el-button type="primary" plain size="small" @click="router.push('/front/chat')">去问答大厅</el-button>
          </EmptyState>

          <div v-else class="memory-list">
            <article v-for="m in memories" :key="m.memory_id">
              <span class="memory-icon" :class="m.confirmation_status">
                <el-icon><component :is="m.confirmation_status === 'confirmed' ? Check : Clock" /></el-icon>
              </span>
              <div class="memory-main">
                <strong>{{ kindLabel(m.kind) }}</strong>
                <p>{{ m.content }}</p>
                <span class="memory-time">{{ formatTime(m.observed_at) }} · {{ statusLabel(m.confirmation_status) }}</span>
              </div>
              <div class="memory-actions">
                <template v-if="m.confirmation_status === 'candidate' || m.confirmation_status === 'proposed'">
                  <el-button size="small" text type="success" @click="confirmMemory(m)">确认</el-button>
                  <el-button size="small" text type="info" @click="rejectMemory(m)">忽略</el-button>
                </template>
                <el-button size="small" text type="danger" @click="removeMemory(m)">删除</el-button>
              </div>
            </article>
          </div>
        </section>
      </el-col>

      <!-- 右列：备考小贴士 + 修改密码 -->
      <el-col :xs="24" :lg="14">
        <div class="info-card study-tip-card">
          <div class="card-title">
            <el-icon><ChatDotRound /></el-icon>
            <span>备考小贴士</span>
          </div>
          <p class="study-copy">在问答大厅上传题目图片，助手会直接识别并讲解；告诉助手目标院校、专业与薄弱科目，回答会更贴合你。</p>
          <div class="study-result">
            <strong>如何开始</strong>
            <span>去「AI 问答大厅」提问或拍题，或在「考研知识库」上传你的资料。</span>
            <el-button type="primary" plain @click="router.push('/front/chat')">去问答大厅</el-button>
          </div>
        </div>

        <div class="info-card">
          <div class="card-title">
            <el-icon><Lock /></el-icon>
            <span>修改密码</span>
          </div>

          <el-form
            ref="pwdFormRef"
            :model="pwdForm"
            :rules="pwdRules"
            label-position="top"
            class="pwd-form"
          >
            <el-form-item label="原密码" prop="old_password">
              <el-input
                v-model="pwdForm.old_password"
                type="password"
                placeholder="请输入原密码"
                show-password
                size="large"
              />
            </el-form-item>

            <el-form-item label="新密码" prop="new_password">
              <el-input
                v-model="pwdForm.new_password"
                type="password"
                placeholder="至少 6 位字符"
                show-password
                size="large"
              />
            </el-form-item>

            <el-form-item label="确认新密码" prop="confirm_password">
              <el-input
                v-model="pwdForm.confirm_password"
                type="password"
                placeholder="请再次输入新密码"
                show-password
                size="large"
              />
            </el-form-item>

            <el-form-item>
              <el-button
                type="primary"
                size="large"
                :loading="submitting"
                class="submit-btn"
                @click="submitPwd"
              >
                确认修改
              </el-button>
              <el-button size="large" @click="resetPwd">重置</el-button>
            </el-form-item>
          </el-form>
        </div>

        <!-- 安全提示 -->
        <div class="tip-card">
          <el-icon class="tip-icon"><InfoFilled /></el-icon>
          <span>密码修改成功后需要重新登录，请确保记住新密码。</span>
        </div>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Check, Clock, Lock, InfoFilled, View, User, ChatDotRound, Download } from '@element-plus/icons-vue'
import request from '@/api/request'
import userApi from '@/api/user'
import profileApi from '@/api/profile'
import memoryApi from '@/api/memory'
import { useUserStore } from '@/pinia/userStore'

const router = useRouter()
const userStore = useUserStore()

const userInfo = ref({})
const pwdFormRef = ref(null)
const submitting = ref(false)
const userLoading = ref(false)
const userError = ref(false)
const exporting = ref(false)

async function exportMyData() {
  try {
    await ElMessageBox.confirm('将导出您的备考档案、学习记忆、错题本、学习计划与对话记录，是否继续？', '导出我的数据', { type: 'info' })
  } catch { return }
  exporting.value = true
  try {
    const resp = await request.get('/export/my-data', { responseType: 'blob' })
    const url = URL.createObjectURL(resp.data)
    const a = document.createElement('a')
    a.href = url
    a.download = `kaoyan-my-data-${Date.now()}.json`
    document.body.appendChild(a)
    a.click()
    a.remove()
    URL.revokeObjectURL(url)
    ElMessage.success('已导出，请查收下载文件')
  } catch {
    ElMessage.error('导出失败，请稍后重试')
  } finally {
    exporting.value = false
  }
}

const pwdForm = reactive({
  old_password: '',
  new_password: '',
  confirm_password: ''
})

const validateConfirm = (rule, value, callback) => {
  if (value !== pwdForm.new_password) {
    callback(new Error('两次输入的密码不一致'))
  } else {
    callback()
  }
}

const pwdRules = {
  old_password: [
    { required: true, message: '请输入原密码', trigger: 'blur' }
  ],
  new_password: [
    { required: true, message: '请输入新密码', trigger: 'blur' },
    { min: 6, message: '密码至少 6 位字符', trigger: 'blur' }
  ],
  confirm_password: [
    { required: true, message: '请确认新密码', trigger: 'blur' },
    { validator: validateConfirm, trigger: 'blur' }
  ]
}

const roleLabel = computed(() => {
  const map = { admin: '管理员', user: '普通用户' }
  return map[userInfo.value.role] || '普通用户'
})

const roleTagType = computed(() => {
  return userInfo.value.role === 'admin' ? 'warning' : 'success'
})

const fetchUserInfo = async () => {
  userLoading.value = true
  userError.value = false
  try {
    const data = await userApi.getMe()
    userInfo.value = data
  } catch (err) {
    console.error('获取用户信息失败:', err)
    userInfo.value = userStore.userInfo || {}
    userError.value = true
  } finally {
    userLoading.value = false
  }
}

/* ===== 备考档案 ===== */
const profiles = ref([])
const currentProfileId = ref('')
const profileSaving = ref(false)
const profileForm = reactive({
  name: '',
  target_school: '',
  target_major: '',
  weak_subjects: [],
  daily_hours: 6
})

function fillProfileForm(p) {
  if (!p) return
  currentProfileId.value = p.id
  const prefs = p.preferences || {}
  profileForm.name = p.name || ''
  profileForm.target_school = prefs.target_school || ''
  profileForm.target_major = prefs.target_major || ''
  profileForm.weak_subjects = Array.isArray(prefs.weak_subjects) ? [...prefs.weak_subjects] : []
  profileForm.daily_hours = prefs.daily_hours || 6
}

async function loadProfiles() {
  try {
    const res = await profileApi.list()
    profiles.value = res.items || []
    const active = profiles.value.find(p => p.is_default) || profiles.value[0]
    fillProfileForm(active)
  } catch {
    ElMessage.error('加载备考档案失败')
  }
}

async function saveProfile() {
  profileSaving.value = true
  const payload = {
    name: profileForm.name.trim(),
    target_school: profileForm.target_school.trim(),
    target_major: profileForm.target_major.trim(),
    weak_subjects: profileForm.weak_subjects,
    daily_hours: profileForm.daily_hours
  }
  try {
    if (currentProfileId.value) {
      await profileApi.update(currentProfileId.value, payload)
      ElMessage.success('档案已更新')
    } else {
      await profileApi.create(payload)
      ElMessage.success('档案已创建')
    }
    await loadProfiles()
  } catch (e) {
    ElMessage.error(e?.message || '保存失败')
  } finally {
    profileSaving.value = false
  }
}

function switchProfile(p) {
  fillProfileForm(p)
  ElMessage.success(`已切换到「${p.name}」，问答助手将使用该档案`)
}

async function removeProfile(p) {
  try {
    await ElMessageBox.confirm(`确定删除档案「${p.name}」吗？`, '删除确认', { type: 'warning' })
  } catch {
    return
  }
  try {
    await profileApi.remove(p.id)
    ElMessage.success('已删除')
    await loadProfiles()
  } catch {
    ElMessage.error('删除失败')
  }
}

/* ===== 助手记忆 ===== */
const memories = ref([])
const memoryLoading = ref(false)

const kindLabel = (kind) => ({
  goal: '目标',
  study_constraint: '学习约束',
  recent_change: '近期变化',
  current_task: '当前任务',
  stable_preference: '偏好'
}[kind] || '记忆')

const statusLabel = (status) => ({
  candidate: '待确认',
  proposed: '待确认',
  confirmed: '已确认',
  rejected: '已忽略'
}[status] || status)

const formatTime = (iso) => iso ? new Date(iso).toLocaleDateString('zh-CN') : ''

async function loadMemory() {
  memoryLoading.value = true
  try {
    const res = await memoryApi.list({ status: '' })
    memories.value = res.items || []
  } catch {
    memories.value = []
  } finally {
    memoryLoading.value = false
  }
}

async function confirmMemory(m) {
  try {
    await memoryApi.confirm(m.memory_id)
    ElMessage.success('已确认，助手后续回答会使用这条记忆')
    loadMemory()
  } catch {
    ElMessage.error('操作失败')
  }
}

async function rejectMemory(m) {
  try {
    await memoryApi.reject(m.memory_id)
    ElMessage.success('已忽略')
    loadMemory()
  } catch {
    ElMessage.error('操作失败')
  }
}

async function removeMemory(m) {
  try {
    await ElMessageBox.confirm('确定删除这条记忆吗？', '删除确认', { type: 'warning' })
  } catch {
    return
  }
  try {
    await memoryApi.remove(m.memory_id)
    ElMessage.success('已删除')
    loadMemory()
  } catch {
    ElMessage.error('删除失败')
  }
}

const submitPwd = async () => {
  if (!pwdFormRef.value) return
  await pwdFormRef.value.validate(async (valid) => {
    if (!valid) return
    submitting.value = true
    try {
      await userApi.changePassword({
        old_password: pwdForm.old_password,
        new_password: pwdForm.new_password
      })
      ElMessage.success('密码修改成功，请重新登录')
      userStore.logout()
      router.push('/login')
    } catch (err) {
      console.error('修改密码失败:', err)
    } finally {
      submitting.value = false
    }
  })
}

const resetPwd = () => {
  pwdForm.old_password = ''
  pwdForm.new_password = ''
  pwdForm.confirm_password = ''
  pwdFormRef.value?.clearValidate()
}

onMounted(() => {
  fetchUserInfo()
  loadProfiles()
  loadMemory()
})
</script>

<style scoped lang="scss">
.profile-export-row {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 14px;

  .profile-export-hint {
    font-size: 12px;
    color: var(--el-text-color-secondary);
  }
}

.profile-page {
  .page-header {
    margin-bottom: 24px;

    h2 {
      font-size: 24px;
      font-weight: 600;
      color: var(--color-text-primary);
      margin: 0 0 4px;
    }

    p {
      font-size: 14px;
      color: var(--color-text-secondary);
      margin: 0;
    }
  }

  .info-card {
    background: var(--color-surface);
    border-radius: var(--radius-lg);
    border: 1px solid var(--color-border);
    box-shadow: var(--shadow-card);
    padding: 28px;
    margin-bottom: 20px;
  }

  .account-alert { margin-bottom: var(--space-4); }

  .info-header {
    display: flex;
    align-items: center;
    gap: 16px;
    padding-bottom: 24px;
    border-bottom: 1px dashed var(--color-border);
    margin-bottom: 20px;

    .avatar {
      width: 72px;
      height: 72px;
      border-radius: 50%;
      background: linear-gradient(135deg, #D4A24C 0%, #C23B2E 100%);
      display: flex;
      align-items: center;
      justify-content: center;
      color: #fff;
      font-size: 28px;
      font-weight: 600;
      flex-shrink: 0;
      box-shadow: 0 6px 20px rgba(194, 59, 46, 0.25);
    }

    .user-main {
      flex: 1;

      .user-name {
        font-size: 20px;
        font-weight: 600;
        color: var(--color-text-primary);
        margin: 0 0 8px;
      }

      .user-sub {
        display: flex;
        align-items: center;
        gap: 10px;

        .user-id {
          font-size: 12px;
          color: var(--color-text-muted);
        }
      }
    }
  }

  .info-desc {
    --el-descriptions-table-border: var(--color-border);

    :deep(.el-descriptions__label) {
      width: 100px;
      font-weight: 500;
      color: var(--color-text-secondary);
      background: var(--color-primary-50);
    }

    :deep(.el-descriptions__content) {
      color: var(--color-text-primary);
    }
  }

  .card-title {
    display: flex;
    align-items: center;
    gap: 8px;
    font-size: 16px;
    font-weight: 600;
    color: var(--color-text-primary);
    margin-bottom: 24px;

    .el-icon {
      color: var(--color-primary);
      font-size: 18px;
    }
  }

  .pwd-form {
    max-width: 420px;

    :deep(.el-form-item__label) {
      font-weight: 500;
      color: var(--color-text-regular);
    }

    :deep(.el-input__wrapper) {
      border-radius: var(--radius-sm);
    }

    .submit-btn {
      border-radius: var(--radius-pill) !important;
      padding: 10px 28px !important;
      font-weight: 500 !important;
    }
  }

  .tip-card {
    display: flex;
    align-items: flex-start;
    gap: 10px;
    background: var(--color-primary-50);
    border: 1px solid var(--color-primary-100);
    border-radius: var(--radius-md);
    padding: 14px 18px;
    font-size: 13px;
    color: var(--color-text-secondary);
    line-height: 1.6;

    .tip-icon {
      color: var(--color-primary);
      font-size: 18px;
      margin-top: 1px;
      flex-shrink: 0;
    }
  }
}

.memory-intro {
  margin: -10px 0 var(--space-4);
  color: var(--color-text-secondary);
  font-size: 13px;
  line-height: 1.65;
}

/* 备考档案 */
.profile-form { max-width: 520px; }
.form-row { display: grid; grid-template-columns: 1fr 1fr; gap: 0 14px; }
.weak-group { display: flex; flex-wrap: wrap; gap: 4px 12px; }
.profile-list { display: grid; gap: 6px; }
.profile-row {
  display: flex; align-items: center; justify-content: space-between; gap: 10px;
  padding: 8px 12px; border: 1px solid var(--color-border); border-radius: var(--radius-sm);
  background: var(--color-surface-soft);
}
.profile-row.active { border-color: var(--color-primary); background: var(--color-primary-50); }
.profile-row-name { color: var(--color-text-regular); font-size: 14px; }
.profile-row-actions { display: flex; gap: 2px; }

/* 助手记忆 */
.memory-list { display: grid; gap: var(--space-2); }
.memory-list article { display: grid; grid-template-columns: 40px minmax(0, 1fr) auto; align-items: center; gap: var(--space-3); padding: var(--space-3) 0; }
.memory-list article + article { border-top: 1px solid var(--color-border); }
.memory-icon { width: 40px; height: 40px; display: grid; place-items: center; border-radius: var(--radius-sm); background: var(--color-primary-50); color: var(--color-primary-700); }
.memory-icon.confirmed { background: var(--color-success-soft); color: var(--color-success); }
.memory-main { min-width: 0; }
.memory-list strong { color: var(--color-text-primary); font-size: 14px; }
.memory-list p { margin: 3px 0 2px; color: var(--color-text-regular); font-size: 13px; line-height: 1.55; word-break: break-word; }
.memory-time { color: var(--color-text-muted); font-size: 12px; }
.memory-actions { display: flex; flex-direction: column; gap: 2px; }
.memory-loading { padding: var(--space-2) 0; }

.study-copy {
  margin: 0 0 18px;
  color: var(--color-text-secondary);
  line-height: 1.7;
}

.study-result {
  margin-top: 16px;
  padding: 14px;
  display: grid;
  gap: 10px;
  border: 1px solid var(--color-primary-200);
  border-radius: var(--radius-md);
  background: var(--color-primary-50);
  color: var(--color-text-regular);
}

@media (max-width: 640px) {
  .profile-page .info-card { padding: var(--space-5); }
  .profile-page .info-header .avatar { width: 56px; height: 56px; font-size: 22px; }
  .form-row { grid-template-columns: 1fr; }
  .memory-list article { grid-template-columns: 40px minmax(0, 1fr); }
  .memory-actions { grid-column: 2; flex-direction: row; justify-content: flex-start; }
}
</style>
