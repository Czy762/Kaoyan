<template>
  <div class="login-page">
    <div class="bg-blob blob-1" aria-hidden="true"></div>
    <div class="bg-blob blob-2" aria-hidden="true"></div>
    <div class="bg-blob blob-3" aria-hidden="true"></div>
    <div class="seal" aria-hidden="true">一战成硕<br />金榜题名</div>

    <div class="login-wrap">
      <!-- 左栏：品牌叙事 -->
      <div class="login-left">
        <div class="ll-brand">
          <span class="ll-mark" aria-hidden="true">研</span>
          <span class="ll-name">考研智学助手</span>
        </div>
        <h1 class="ll-title">考研上岸，<br />从<em>一次好提问</em>开始</h1>
        <p class="ll-lead">把你的讲义、真题、笔记喂给助手，它只基于你的资料回答，并告诉你答案在第几页。</p>

        <ul class="ll-points">
          <li>
            <span class="lp-ic"><el-icon><Document /></el-icon></span>
            <div><b>证据可溯源</b><span>每条结论都能翻回《资料名》第 N 页核对</span></div>
          </li>
          <li>
            <span class="lp-ic"><el-icon><Camera /></el-icon></span>
            <div><b>拍题就讲</b><span>上传题目图片，直接识别题干并拆解题思路</span></div>
          </li>
          <li>
            <span class="lp-ic"><el-icon><Aim /></el-icon></span>
            <div><b>记得你的目标</b><span>目标院校、专业与薄弱科目会带进每次回答</span></div>
          </li>
        </ul>

        <p class="ll-foot">RAG · 检索增强生成&emsp;|&emsp;多智能体编排</p>
      </div>

      <!-- 右栏：表单 -->
      <div class="login-card">
      <div class="card-title-row">
        <h1 class="card-title">欢迎回来</h1>
        <p class="card-desc">登录你的账户，开启高效备考之旅</p>
      </div>
      <el-form ref="formRef" :model="form" :rules="rules" label-position="top" class="login-form">
        <el-form-item label="账号" prop="username">
          <el-input v-model="form.username" placeholder="请输入账号" size="large" clearable>
            <template #prefix><el-icon><User /></el-icon></template>
          </el-input>
        </el-form-item>
        <el-form-item label="密码" prop="password">
          <el-input v-model="form.password" type="password" placeholder="请输入密码" size="large" show-password
                    @keyup.enter="handleLogin">
            <template #prefix><el-icon><Lock /></el-icon></template>
          </el-input>
        </el-form-item>
        <el-form-item>
          <button class="submit-btn" :disabled="loading" @click.prevent="handleLogin">
            <el-icon v-if="loading" class="is-loading"><Loading /></el-icon>
            <span v-else>登 录</span>
          </button>
        </el-form-item>
      </el-form>
      <div class="login-footer">
        <span>没有账号？</span>
        <a class="register-link" @click="showRegister = true">立即注册</a>
      </div>
    </div>
    </div>

    <!-- 注册对话框 -->
    <el-dialog v-model="showRegister" title="创建账号" width="440px" destroy-on-close class="register-dialog">
      <el-form :model="registerForm" :rules="registerRules" label-position="top" class="register-form" ref="registerFormRef">
        <el-form-item label="账号" prop="username">
          <el-input v-model="registerForm.username" placeholder="3-64位字符" size="large" />
        </el-form-item>
        <el-form-item label="密码" prop="password">
          <el-input v-model="registerForm.password" type="password" placeholder="6-128位字符" size="large" show-password />
        </el-form-item>
        <el-form-item label="姓名">
          <el-input v-model="registerForm.display_name" placeholder="请输入姓名（可选）" size="large" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showRegister = false">取消</el-button>
        <el-button type="primary" :loading="registerLoading" @click="handleRegister">注册</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useUserStore } from '@/pinia/userStore'
import { ElMessage } from 'element-plus'
import { User, Lock, Loading, Document, Camera, Aim } from '@element-plus/icons-vue'

const router = useRouter()
const route = useRoute()
const authStore = useAuthStore()
const userStore = useUserStore()
const loading = ref(false)
const registerLoading = ref(false)
const showRegister = ref(false)
const formRef = ref(null)
const registerFormRef = ref(null)

const form = reactive({ username: '', password: '' })
const rules = {
  username: [
    { required: true, message: '请输入账号', trigger: 'blur' },
    { min: 3, max: 64, message: '长度在 3 到 64 个字符', trigger: 'blur' }
  ],
  password: [
    { required: true, message: '请输入密码', trigger: 'blur' },
    { min: 6, max: 128, message: '长度在 6 到 128 个字符', trigger: 'blur' }
  ]
}

const registerForm = reactive({ username: '', password: '', display_name: '' })
const registerRules = {
  username: [
    { required: true, message: '请输入账号', trigger: 'blur' },
    { min: 3, max: 64, message: '长度在 3 到 64 个字符', trigger: 'blur' }
  ],
  password: [
    { required: true, message: '请输入密码', trigger: 'blur' },
    { min: 6, max: 128, message: '长度在 6 到 128 个字符', trigger: 'blur' }
  ]
}

async function handleLogin() {
  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) return
  loading.value = true
  try {
    const res = await authStore.login(form)
    authStore.setUser(res.access_token, {
      id: res.user_id,
      username: form.username,
      display_name: res.display_name || form.username,
      role: res.role
    }, res.role)
    userStore.setUser(res.access_token, {
      id: res.user_id,
      username: form.username,
      display_name: res.display_name || form.username,
      role: res.role
    }, res.role === 'admin')
    ElMessage.success(`欢迎回来，${userStore.displayName}！`)
    const redirect = typeof route.query.redirect === 'string' ? route.query.redirect : ''
    if (redirect) {
      router.push(redirect)
    } else if (res.role === 'admin') {
      router.push('/admin/dashboard')
    } else {
      router.push('/front/home')
    }
  } catch (e) {
    const detail = e.response?.data?.detail || '登录失败，请检查账号密码'
    ElMessage.error(detail)
  } finally {
    loading.value = false
  }
}

async function handleRegister() {
  const valid = await registerFormRef.value?.validate().catch(() => false)
  if (!valid) return
  registerLoading.value = true
  try {
    await authStore.register(registerForm)
    ElMessage.success('注册成功，请登录')
    showRegister.value = false
    registerForm.username = ''
    registerForm.password = ''
    registerForm.display_name = ''
  } catch (e) {
    const detail = e.response?.data?.detail || '注册失败'
    ElMessage.error(detail)
  } finally {
    registerLoading.value = false
  }
}
</script>

<style scoped lang="scss">
.login-page {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--color-bg-gradient);
  padding: 20px;
  position: relative;
  overflow: hidden;
}

.bg-blob {
  position: absolute;
  border-radius: 50%;
  filter: blur(80px);
  opacity: 0.4;
  animation: float 20s infinite ease-in-out;
}

.blob-1 {
  width: 400px;
  height: 400px;
  background: var(--color-primary-light);
  top: -100px;
  left: -100px;
}

.blob-2 {
  width: 300px;
  height: 300px;
  background: #F3E2C2;
  bottom: -50px;
  right: -50px;
  animation-delay: -5s;
}

.blob-3 {
  width: 200px;
  height: 200px;
  background: #F9E3DE;
  top: 50%;
  right: 10%;
  animation-delay: -10s;
}

.seal {
  position: absolute;
  top: 34px;
  right: 36px;
  z-index: 1;
  padding: 10px 14px;
  border: 1px solid var(--red-line);
  border-radius: var(--radius-xs);
  color: var(--red);
  background: var(--red-soft);
  font-family: var(--font-serif);
  font-size: var(--text-sm);
  font-weight: var(--weight-semibold);
  line-height: 1.6;
  text-align: center;
  letter-spacing: 4px;
  box-shadow: none;
}

@media (max-width: 900px) {
  .login-wrap { grid-template-columns: 1fr; max-width: 400px; gap: 0; }
  .login-left { display: none; }
}

@media (max-width: 640px) {
  .seal { display: none; }
  .login-page { padding: 16px; }
  .login-card { padding: 26px 22px 24px; }
}

@keyframes float {
  0%, 100% { transform: translate(0, 0) scale(1); }
  33% { transform: translate(30px, -30px) scale(1.1); }
  66% { transform: translate(-20px, 20px) scale(0.9); }
}

.login-wrap {
  position: relative;
  z-index: 1;
  display: grid;
  grid-template-columns: minmax(0, 1fr) 400px;
  gap: 56px;
  align-items: center;
  width: 100%;
  max-width: 1020px;
}

/* 左栏：品牌叙事 */
.login-left {
  padding: 8px 0 8px 6px;

  .ll-brand {
    display: flex;
    align-items: center;
    gap: 10px;
  }

  .ll-mark {
    width: 38px;
    height: 38px;
    display: grid;
    place-items: center;
    border-radius: var(--radius-xs);
    background: var(--color-primary);
    color: var(--color-text-inverse);
    font-family: var(--font-serif);
    font-size: 20px;
  }

  .ll-name {
    font-size: 15px;
    font-weight: var(--weight-semibold);
    color: var(--ink-1);
    letter-spacing: 0.02em;
  }

  .ll-title {
    margin: 24px 0 16px;
    font-family: var(--font-serif);
    font-size: 34px;
    font-weight: var(--weight-normal);
    font-synthesis-weight: none;
    line-height: 1.45;
    letter-spacing: 0.02em;
    color: var(--ink-1);

    em {
      font-style: normal;
      color: var(--red);
    }
  }

  .ll-lead {
    margin: 0 0 28px;
    max-width: 38ch;
    font-size: 14.5px;
    line-height: 1.8;
    color: var(--color-text-secondary);
  }

  .ll-points {
    list-style: none;
    margin: 0 0 30px;
    padding: 0;
    display: grid;
    gap: 16px;

    li {
      display: flex;
      align-items: flex-start;
      gap: 12px;
    }

    .lp-ic {
      flex: 0 0 auto;
      width: 34px;
      height: 34px;
      display: grid;
      place-items: center;
      border-radius: var(--radius-xs);
      border: 1px solid var(--line);
      background: var(--color-surface);
      color: var(--red-deep);
      font-size: 16px;
    }

    b {
      display: block;
      font-size: 14px;
      font-weight: var(--weight-semibold);
      color: var(--ink-1);
      margin-bottom: 3px;
    }

    span:not(.lp-ic) {
      font-size: 12.5px;
      color: var(--color-text-secondary);
      line-height: 1.6;
    }
  }

  .ll-foot {
    margin: 0;
    font-size: 11.5px;
    letter-spacing: 0.1em;
    color: var(--color-text-muted);
  }
}

/* 右栏：表单卡片 */
.login-card {
  padding: 34px 34px 30px;
  background: var(--color-surface);
  border-radius: var(--radius-lg);
  border: 1px solid var(--line);
  box-shadow: 0 14px 40px rgba(33, 28, 23, 0.08);
}

.card-title-row {
  text-align: center;
  margin-bottom: 24px;

  .card-title {
    font-size: 20px;
    font-weight: var(--weight-normal);
    font-synthesis-weight: none;
    letter-spacing: 0.04em;
    color: var(--ink-1);
    margin: 0 0 8px;
  }

  .card-desc {
    font-size: 14px;
    color: var(--color-text-secondary);
    margin: 0;
  }
}

.login-form {
  margin-top: 24px;
}

.role-group {
  display: flex;
  gap: 16px;
}
.submit-btn {
  width: 100%;
  height: 48px;
  background: var(--color-primary);
  color: var(--color-text-inverse);
  border: none;
  border-radius: var(--radius-sm);
  font-size: 15px;
  font-weight: var(--weight-semibold);
  letter-spacing: 0.4em;
  text-indent: 0.4em;
  cursor: pointer;
  transition: background-color var(--motion-fast) var(--ease-standard);
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;

  &:hover:not(:disabled) {
    background: var(--color-primary-700);
  }

  &:disabled {
    opacity: 0.7;
    cursor: not-allowed;
  }
}

.login-footer {
  margin-top: 24px;
  text-align: center;
  font-size: 14px;
  color: var(--color-text-secondary);

  .register-link {
    color: var(--color-primary);
    cursor: pointer;
    text-decoration: none;
    margin-left: 4px;

    &:hover {
      text-decoration: underline;
    }
  }
}

.register-dialog {
  :deep(.el-dialog) {
    border-radius: 16px;
  }
}

.register-form {
  padding: 8px 0;
}
</style>
