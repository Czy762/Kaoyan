<template>
  <div class="profile-page">
    <div class="page-header">
      <h2>个人中心</h2>
      <p>查看和管理您的账户信息</p>
    </div>

    <el-row :gutter="24">
      <!-- 个人信息卡片 -->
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
        </div>

        <section class="info-card memory-card" aria-labelledby="memory-title">
          <div class="card-title">
            <el-icon><View /></el-icon>
            <span id="memory-title">助手记忆如何使用</span>
          </div>
          <p class="memory-intro">助手会结合你的备考记忆（目标、薄弱点、偏好）回答，信息来源可溯源。</p>
          <div class="memory-list">
            <article>
              <span class="memory-icon"><el-icon><User /></el-icon></span>
              <div><strong>长期记忆</strong><p>备考目标、科目偏好与学习约束。</p></div>
              <el-button text type="primary" @click="router.push('/front/chat')">去问答大厅</el-button>
            </article>
            <article>
              <span class="memory-icon"><el-icon><Clock /></el-icon></span>
              <div><strong>近期记忆</strong><p>近期对话与错题记录，用于了解最近的复习情况。</p></div>
              <el-button text type="primary" @click="router.push('/front/study-plan')">学习计划</el-button>
            </article>
            <article>
              <span class="memory-icon"><el-icon><ChatDotRound /></el-icon></span>
              <div><strong>当前上下文</strong><p>当前会话所选档案、输入内容及已确认的附件数据。</p></div>
              <el-button text type="primary" @click="router.push('/front/chat')">进入对话</el-button>
            </article>
          </div>
        </section>
      </el-col>

      <!-- 修改密码卡片 -->
      <el-col :xs="24" :lg="14">
        <div class="info-card medical-upload-card">
          <div class="card-title">
            <el-icon><ChatDotRound /></el-icon>
            <span>备考小贴士</span>
          </div>
          <p class="medical-copy">在问答大厅上传题目图片，助手会直接识别并讲解；告诉助手目标院校、专业与薄弱科目，回答会更贴合你。</p>
          <div class="medical-result">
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
import { ElMessage } from 'element-plus'
import { Lock, InfoFilled, View, User, Clock, ChatDotRound } from '@element-plus/icons-vue'
import userApi from '@/api/user'
import { useUserStore } from '@/pinia/userStore'

const router = useRouter()
const userStore = useUserStore()

const userInfo = ref({})
const pwdFormRef = ref(null)
const submitting = ref(false)
const userLoading = ref(false)
const userError = ref(false)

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
})
</script>

<style scoped lang="scss">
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
      background: linear-gradient(135deg, #5EC49A 0%, #1FA971 100%);
      display: flex;
      align-items: center;
      justify-content: center;
      color: #fff;
      font-size: 28px;
      font-weight: 600;
      flex-shrink: 0;
      box-shadow: 0 6px 20px rgba(31, 169, 113, 0.25);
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

.memory-list { display: grid; gap: var(--space-2); }
.memory-list article { display: grid; grid-template-columns: 40px minmax(0, 1fr) auto; align-items: center; gap: var(--space-3); padding: var(--space-3) 0; }
.memory-list article + article { border-top: 1px solid var(--color-border); }
.memory-icon { width: 40px; height: 40px; display: grid; place-items: center; border-radius: var(--radius-sm); background: var(--color-primary-50); color: var(--color-primary-700); }
.memory-list strong { color: var(--color-text-primary); }
.memory-list p { margin: 3px 0 0; color: var(--color-text-secondary); font-size: 13px; line-height: 1.55; }

.medical-copy {
  margin: 0 0 18px;
  color: var(--color-text-secondary);
  line-height: 1.7;
}

.medical-result {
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
  .memory-list article { grid-template-columns: 40px minmax(0, 1fr); }
  .memory-list article .el-button { grid-column: 2; justify-self: start; margin-left: 0; }
}
</style>
