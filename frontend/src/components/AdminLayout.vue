<template>
  <div class="admin-layout">
    <aside class="sidebar">
      <div class="admin-logo">
        <span class="logo-icon"><el-icon><Reading /></el-icon></span>
        <span>考研智学助手后台</span>
      </div>
      <el-menu 
        :default-active="$route.path" 
        router 
        background-color="#1d2129" 
        text-color="#c0c6cf" 
        active-text-color="#E05B4B"
        class="admin-menu"
      >
        <el-menu-item index="/admin/dashboard">
          <el-icon><DataAnalysis /></el-icon>
          <span>数据仪表盘</span>
        </el-menu-item>
        <el-menu-item index="/admin/user-manage">
          <el-icon><User /></el-icon>
          <span>用户管理</span>
        </el-menu-item>
        <el-menu-item index="/admin/knowledge-hub">
          <el-icon><Collection /></el-icon>
          <span>考研知识库</span>
        </el-menu-item>
        <el-menu-item index="/admin/performance">
          <el-icon><Monitor /></el-icon>
          <span>性能监控</span>
        </el-menu-item>
        <el-menu-item index="/admin/log-audit">
          <el-icon><Notebook /></el-icon>
          <span>日志审计</span>
        </el-menu-item>
      </el-menu>
    </aside>

    <div class="admin-main">
      <header class="admin-header">
        <div class="header-left">
          <span class="welcome-text">欢迎管理员：</span>
          <span class="admin-name">{{ userStore.displayName }}</span>
        </div>
        <div class="header-right">
          <button class="copilot-btn" type="button" :title="openAlertCount ? `${openAlertCount} 条知识库预警` : '管理助手'" @click="copilotVisible = true; refreshAlerts()">
            <el-badge :value="openAlertCount" :hidden="!openAlertCount" :max="99">
              <el-icon :size="18"><Bell /></el-icon>
            </el-badge>
            <span>管理助手</span>
          </button>
          <el-button text @click="logout">
            <el-icon><SwitchButton /></el-icon>
            退出
          </el-button>
        </div>
      </header>

      <div class="content">
        <BreadCrumb />
        <router-view />
      </div>
    </div>

    <!-- 管理助手侧边抽屉 -->
    <el-drawer
      v-model="copilotVisible"
      title="管理助手 · 知识库健康"
      direction="rtl"
      size="400px"
      append-to-body
    >
      <div class="copilot-body">
        <div class="health-toolbar">
          <el-button type="primary" size="small" :loading="healthChecking" @click="runHealthCheck">
            <el-icon><MagicStick /></el-icon>立即体检
          </el-button>
          <span v-if="healthResult" class="health-overall" :class="'overall-' + healthResult.overall">
            {{ overallLabel }}
          </span>
        </div>

        <el-empty
          v-if="!alerts.length && !healthChecking"
          description="暂无预警，知识库运行正常"
          :image-size="72"
        />

        <div v-for="a in alerts" :key="a.id" class="alert-card" :class="'alert-' + a.level">
          <div class="alert-head">
            <el-tag :type="a.level === 'critical' ? 'danger' : a.level === 'warning' ? 'warning' : 'info'" size="small" effect="light">
              {{ a.level === 'critical' ? '严重' : a.level === 'warning' ? '警告' : '提示' }}
            </el-tag>
            <span class="alert-title">{{ a.title }}</span>
          </div>
          <p class="alert-detail">{{ a.detail }}</p>
          <div class="alert-foot">
            <span>发现于 {{ fmtTime(a.first_seen_at) }}{{ a.seen_count > 1 ? ` · 已出现 ${a.seen_count} 次` : '' }}</span>
            <el-button size="small" text type="primary" @click="ackAlert(a)">知道了</el-button>
          </div>
        </div>

        <div class="copilot-chat">
          <div class="chat-log" ref="chatLogRef">
            <div v-if="!chatMessages.length" class="chat-empty">
              试试问我：<br />· 知识库现在健康吗？<br />· 最近有哪些错误日志？<br />· 这周入库了多少文档？
            </div>
            <div v-for="(m, i) in chatMessages" :key="i" class="chat-msg" :class="m.role">
              <div class="chat-bubble">
                <span v-if="m.role === 'ai' && m.intentLabel" class="chat-intent">{{ m.intentLabel }}</span>
                <p v-html="m.text"></p>
              </div>
            </div>
            <div v-if="chatLoading" class="chat-msg ai">
              <div class="chat-bubble chat-typing">正在查看后台数据…</div>
            </div>
          </div>
          <div class="chat-input-row">
            <el-input
              v-model="chatInput" placeholder="问我后台的任何事…"
              :disabled="chatLoading" @keyup.enter="sendChat"
            />
            <el-button type="primary" :loading="chatLoading" @click="sendChat">发送</el-button>
          </div>
        </div>

        <p class="copilot-hint">巡检每天自动执行一次，预警与处理记录均写入日志审计。</p>
      </div>
    </el-drawer>
  </div>
</template>

<script setup>
import { useUserStore } from '@/pinia/userStore'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import BreadCrumb from './BreadCrumb.vue'
import {
  Bell,
  MagicStick,
  DataAnalysis,
  User,
  Folder,
  Document,
  Check,
  Setting,
  Monitor,
  Notebook,
  SwitchButton,
  Collection,
  Reading
} from '@element-plus/icons-vue'

const userStore = useUserStore()
const router = useRouter()

/* ---------- 管理助手：预警列表 / 红点 / 体检 ---------- */
import { onMounted, ref } from 'vue'
import adminApi from '@/api/admin'

const copilotVisible = ref(false)
const alerts = ref([])
const openAlertCount = ref(0)
const healthChecking = ref(false)
const healthResult = ref(null)

const overallLabel = ref('')

function refreshAlerts() {
  adminApi.getKbAlerts('open').then((res) => {
    alerts.value = res.items || []
    openAlertCount.value = res.open_count || 0
  }).catch(() => { /* 红点静默失败 */ })
}

const fmtTime = (v) => (typeof v === 'string' && v.length >= 16 ? v.replace('T', ' ').slice(0, 16) : v || '')

/* ---------- Copilot 对话 ---------- */
import { nextTick } from 'vue'

const chatMessages = ref([])
const chatInput = ref('')
const chatLoading = ref(false)
const chatLogRef = ref(null)

const INTENT_LABELS = { 'kb-health': '健康巡检', 'log-analyst': '日志分析', 'ops-qa': '运营问数', general: '综合' }

function escapeHtml(s) {
  return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
}

async function scrollChat() {
  await nextTick()
  if (chatLogRef.value) chatLogRef.value.scrollTop = chatLogRef.value.scrollHeight
}

async function sendChat() {
  const text = chatInput.value.trim()
  if (!text || chatLoading.value) return
  chatMessages.value.push({ role: 'user', text: escapeHtml(text) })
  chatInput.value = ''
  chatLoading.value = true
  await scrollChat()
  try {
    const history = chatMessages.value.slice(-6).map((m) => ({ role: m.role, text: m.text }))
    const res = await adminApi.copilotChat({ message: text, history })
    chatMessages.value.push({
      role: 'ai',
      text: escapeHtml(res.answer).replace(/\n/g, '<br />'),
      intentLabel: INTENT_LABELS[res.intent] || ''
    })
  } catch (e) {
    chatMessages.value.push({ role: 'ai', text: e.response?.data?.detail || '助手暂时不可用，请稍后重试' })
  } finally {
    chatLoading.value = false
    await scrollChat()
  }
}

async function runHealthCheck() {
  healthChecking.value = true
  try {
    const res = await adminApi.runKbHealth()
    healthResult.value = res
    overallLabel.value = { healthy: '一切正常', info: '有提示', warning: '有警告', critical: '有严重问题' }[res.overall] || res.overall
    await refreshAlerts()
  } catch (e) {
    ElMessage.error(e.response?.data?.detail || '巡检失败')
  } finally {
    healthChecking.value = false
  }
}

async function ackAlert(a) {
  try {
    await adminApi.ackKbAlert(a.id)
    alerts.value = alerts.value.filter((x) => x.id !== a.id)
    openAlertCount.value = Math.max(0, openAlertCount.value - 1)
  } catch { /* 忽略失败不提示 */ }
}

onMounted(refreshAlerts)

const logout = () => {
  userStore.logout()
  router.push('/login')
}
</script>

<style scoped lang="scss">
@import '@/styles/admin.scss';

/* Copilot 对话区 */
.copilot-chat {
  display: flex;
  flex-direction: column;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  overflow: hidden;
}
.chat-log {
  height: 300px;
  overflow-y: auto;
  padding: 12px;
  display: flex;
  flex-direction: column;
  gap: 10px;
  background: var(--color-surface-soft);
}
.chat-empty {
  margin: auto;
  font-size: 12.5px;
  line-height: 2;
  color: var(--color-text-muted);
  text-align: left;
}
.chat-msg { display: flex; }
.chat-msg.user { justify-content: flex-end; }
.chat-bubble {
  max-width: 88%;
  padding: 9px 12px;
  border-radius: var(--radius-md);
  font-size: 13px;
  line-height: 1.7;
}
.chat-msg.ai .chat-bubble {
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  color: var(--color-text-primary);
}
.chat-msg.user .chat-bubble {
  background: var(--red-soft);
  border: 1px solid var(--red-line);
  color: var(--ink-1);
}
.chat-bubble p { margin: 0; white-space: pre-wrap; word-break: break-word; }
.chat-intent {
  display: inline-block;
  margin-bottom: 6px;
  padding: 1px 8px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-pill);
  font-size: 11px;
  color: var(--color-text-muted);
}
.chat-typing { color: var(--color-text-muted); }
.chat-input-row {
  display: flex;
  gap: 8px;
  padding: 10px;
  border-top: 1px solid var(--color-border);
  background: var(--color-surface);
}

/* 管理助手 */
/* 抽屉/遮罩动画提速（默认 ~300ms，配合 header 的 backdrop-filter 会掉帧） */
:deep(.el-overlay) { transition: opacity 0.18s ease !important; }
:deep(.el-drawer) {
  transition: transform 0.22s cubic-bezier(0.2, 0.8, 0.3, 1) !important;
  will-change: transform;
}

.copilot-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  margin-right: 10px;
  padding: 6px 12px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-pill);
  background: var(--color-surface);
  color: var(--color-text-regular);
  cursor: pointer;
  font-size: 13px;
  transition: border-color var(--motion-fast) var(--ease-standard), color var(--motion-fast) var(--ease-standard);

  &:hover {
    border-color: var(--color-primary-200);
    color: var(--color-primary-700);
  }

  &:active {
    transform: scale(0.97);
  }
}

.copilot-body {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.health-toolbar {
  display: flex;
  align-items: center;
  gap: 10px;
}

.health-overall {
  font-size: 13px;
  font-weight: var(--weight-semibold);
}
.overall-healthy { color: var(--green-deep, #2F6B3C); }
.overall-info { color: var(--blue, #3F5B72); }
.overall-warning { color: var(--gold-deep, #8A6A38); }
.overall-critical { color: var(--red-deep, #7E2E27); }

.alert-card {
  padding: 12px 14px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface);
}
.alert-critical { border-left: 3px solid var(--red, #9C3A31); }
.alert-warning { border-left: 3px solid var(--gold, #B08D57); }
.alert-info { border-left: 3px solid var(--blue, #3F5B72); }

.alert-head {
  display: flex;
  align-items: center;
  gap: 8px;
}
.alert-title {
  font-weight: var(--weight-semibold);
  color: var(--ink-1, #211C17);
  font-size: 13.5px;
}
.alert-detail {
  margin: 8px 0;
  font-size: 12.5px;
  line-height: 1.7;
  color: var(--color-text-secondary);
}
.alert-foot {
  display: flex;
  align-items: center;
  justify-content: space-between;
  color: var(--color-text-muted);
  font-size: 12px;
}

.copilot-hint {
  margin: 4px 0 0;
  font-size: 11.5px;
  color: var(--color-text-muted);
  line-height: 1.6;
}
</style>
