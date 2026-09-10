<template>
  <div class="chat-container">
    <!-- Left: Session List -->
    <el-card class="session-list" shadow="never">
      <template #header>
        <div class="flex-center gap-16" style="justify-content:space-between">
          <span>历史会话</span>
          <el-button size="small" type="primary" @click="createSession">
            <el-icon><Plus /></el-icon> 新建
          </el-button>
        </div>
      </template>
      <div class="session-items">
        <div v-for="s in sessions" :key="s.key" class="session-item"
             :class="{ active: currentSession === s.key }" @click="switchSession(s.key)">
          <div class="session-item-title">{{ s.title || s.key.slice(0, 12) }}</div>
          <div class="session-item-meta">{{ s.turnCount }}轮 · {{ s.updatedAt }}</div>
          <el-button size="small" text type="danger" @click.stop="deleteSession(s.key)">×</el-button>
        </div>
      </div>
    </el-card>

    <!-- Right: Chat Area -->
    <el-card class="chat-area" shadow="never">
      <template #header>
        <div class="flex-center gap-16">
          <span class="chat-title">AI 膳食助手</span>
          <el-select v-model="chatProfileIds" multiple collapse-tags placeholder="绑定档案" size="small" style="width:180px">
            <el-option v-for="p in allProfiles" :key="p.id" :label="p.name" :value="p.id" />
          </el-select>
        </div>
      </template>

      <div class="messages" ref="messagesRef">
        <div v-for="(msg, i) in messages" :key="i" class="message" :class="msg.role">
          <div class="message-avatar">
            <el-avatar :size="32" :icon="msg.role === 'user' ? 'User' : 'ChatDotRound'" />
          </div>
          <div class="message-bubble">
            <div class="message-content" v-html="formatMessage(msg.content)"></div>
            <div v-if="msg.role === 'ai'" class="message-actions">
              <el-button size="small" text @click="acceptMenu">✓ 采纳</el-button>
              <el-button size="small" text @click="replaceDish">🔄 换菜</el-button>
              <el-button size="small" text @click="addAllergen">🚫 追加忌口</el-button>
            </div>
          </div>
        </div>
        <div v-if="streaming" class="message ai">
          <div class="message-avatar"><el-avatar :size="32" icon="ChatDotRound" /></div>
          <div class="message-bubble">
            <div class="streaming-indicator"><span>.</span><span>.</span><span>.</span></div>
          </div>
        </div>
      </div>

      <el-alert v-if="conflictWarning" :title="conflictWarning" type="warning" :closable="false" class="mb-8" />

      <!-- Input area -->
      <div class="input-area">
        <div class="quick-chips">
          <el-tag v-for="chip in quickChips" :key="chip" size="small" class="chip-item" @click="quickInput(chip)">{{ chip }}</el-tag>
        </div>
        <el-input v-model="inputText" type="textarea" :rows="2"
                  placeholder="输入您的需求，如：追加忌口不吃辣、换掉那道红烧肉..."
                  @keydown.ctrl.enter="sendMessage" />
        <div class="input-actions">
          <el-button type="primary" :loading="streaming" @click="sendMessage">发送</el-button>
        </div>
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { ref, onMounted, nextTick } from 'vue'
import { useRoute } from 'vue-router'
import { profileAPI } from '@/api/modules'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Plus, User, ChatDotRound } from '@element-plus/icons-vue'

const route = useRoute()
const sessions = ref([])
const currentSession = ref('')
const messages = ref([])
const inputText = ref('')
const streaming = ref(false)
const conflictWarning = ref('')
const chatProfileIds = ref([])
const allProfiles = ref([])
const messagesRef = ref(null)

const quickChips = ['追加忌口: 不吃辣', '换掉那道菜', '推翻整套方案', '增加一份汤', '营养够吗']

function loadSessions() {
  const saved = localStorage.getItem('chat_sessions')
  if (saved) sessions.value = JSON.parse(saved)
  if (sessions.value.length === 0) createSession()
}

function saveSessions() {
  localStorage.setItem('chat_sessions', JSON.stringify(sessions.value))
}

function createSession() {
  const key = `session-${Date.now()}`
  sessions.value.unshift({ key, title: '新对话', turnCount: 0, updatedAt: '刚刚', messages: [] })
  currentSession.value = key
  messages.value = []
  saveSessions()
}

function switchSession(key) {
  const s = sessions.value.find(x => x.key === key)
  if (s) {
    currentSession.value = key
    messages.value = s.messages || []
  }
}

function deleteSession(key) {
  ElMessageBox.confirm('确定删除此会话？', '提示', { type: 'warning' })
    .then(() => {
      sessions.value = sessions.value.filter(s => s.key !== key)
      if (currentSession.value === key) createSession()
      saveSessions()
    })
    .catch(() => {})
}

async function sendMessage() {
  const text = inputText.value.trim()
  if (!text || streaming.value) return
  inputText.value = ''
  messages.value.push({ role: 'user', content: text })
  scrollToBottom()
  streaming.value = true
  conflictWarning.value = ''

  try {
    const token = localStorage.getItem('token')
    // 如果没有选择档案，使用第一个可用档案
    let profile_ids = chatProfileIds.value
    if (profile_ids.length === 0 && allProfiles.value.length > 0) {
      profile_ids = [allProfiles.value[0].id]
    }
    const response = await fetch(`/api/conversations/${currentSession.value}/turns`, {
      method: 'POST',
      headers: { 
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${token}`
      },
      body: JSON.stringify({
        message: text,
        profile_ids: profile_ids,
      }),
    })
    
    if (!response.ok) {
      throw new Error(`HTTP ${response.status}`)
    }
    
    const reader = response.body.getReader()
    const decoder = new TextDecoder()
    let aiContent = ''
    while (true) {
      const { done, value } = await reader.read()
      if (done) break
      const chunk = decoder.decode(value)
      for (const line of chunk.split('\n')) {
        if (!line.startsWith('data: ')) continue
        const data = line.slice(6)
        if (data === '[DONE]') continue
        try {
          const parsed = JSON.parse(data)
          if (parsed.token) {
            aiContent += parsed.token
            const lastMsg = messages.value[messages.value.length - 1]
            if (lastMsg?.role === 'ai') {
              lastMsg.content = aiContent
            } else {
              messages.value.push({ role: 'ai', content: aiContent })
            }
            scrollToBottom()
          }
          if (parsed.error) conflictWarning.value = parsed.error
        } catch (e) { /* skip */ }
      }
    }
    const s = sessions.value.find(x => x.key === currentSession.value)
    if (s) { s.messages = [...messages.value]; s.turnCount = (s.turnCount || 0) + 1; s.updatedAt = '刚刚' }
    saveSessions()
  } catch (e) {
    messages.value.push({ role: 'ai', content: `连接失败，请稍后重试: ${e.message}` })
  } finally {
    streaming.value = false
  }
}

function scrollToBottom() {
  nextTick(() => { if (messagesRef.value) messagesRef.value.scrollTop = messagesRef.value.scrollHeight })
}

function formatMessage(text) {
  if (!text) return ''
  return text.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    .replace(/\n/g, '<br>').replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
}

function quickInput(chip) { inputText.value = chip }
function acceptMenu() { ElMessage.success('已采纳当前方案') }
function replaceDish() { inputText.value = '换掉一道菜' }
function addAllergen() {
  ElMessageBox.prompt('请输入要追加的忌口食物', '追加忌口', { confirmButtonText: '确定', cancelButtonText: '取消' })
    .then(({ value }) => { inputText.value = `追加忌口: ${value}`; sendMessage() })
    .catch(() => {})
}

onMounted(async () => {
  loadSessions()
  const res = await profileAPI.list({ page: 1, page_size: 50 })
  allProfiles.value = res.items || []
  // 如果没有选择档案，自动选择第一个
  if (chatProfileIds.value.length === 0 && allProfiles.value.length > 0) {
    chatProfileIds.value = [allProfiles.value[0].id]
  }
  if (route.query.action === 'replace' && route.query.dish_name) {
    inputText.value = `帮我把${route.query.dish_name}换掉`
  }
})
</script>

<style scoped>
.chat-container { display: flex; gap: 16px; height: calc(100vh - 120px); }
.session-list { width: 240px; flex-shrink: 0; max-height: 100%; }
.session-items { max-height: calc(100% - 60px); overflow-y: auto; }
.session-item { padding: 10px 12px; border-radius: 8px; cursor: pointer; margin-bottom: 4px; transition: background 0.15s; display: flex; align-items: center; justify-content: space-between; }
.session-item:hover { background: var(--color-light-green); }
.session-item.active { background: var(--color-light-green); border-left: 3px solid var(--color-primary); }
.session-item-title { font-size: 13px; font-weight: 500; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; max-width: 140px; }
.session-item-meta { font-size: 11px; color: var(--color-text-muted); }
.chat-area { flex: 1; display: flex; flex-direction: column; }
.chat-header { margin-bottom: 0; }
.chat-title { font-size: 16px; font-weight: 600; }
.messages { flex: 1; overflow-y: auto; padding: 8px 0; }
.message { display: flex; gap: 10px; margin-bottom: 16px; }
.message.user { flex-direction: row-reverse; }
.message-bubble { max-width: 70%; padding: 10px 14px; border-radius: 12px; font-size: 14px; line-height: 1.6; }
.message.ai .message-bubble { background: #f5f5f5; border-top-left-radius: 4px; }
.message.user .message-bubble { background: var(--color-primary); color: #fff; border-top-right-radius: 4px; }
.message-actions { margin-top: 8px; display: flex; gap: 8px; }
.streaming-indicator span { animation: blink 1.4s infinite; font-size: 24px; }
.streaming-indicator span:nth-child(2) { animation-delay: 0.2s; }
.streaming-indicator span:nth-child(3) { animation-delay: 0.4s; }
@keyframes blink { 0%, 80%, 100% { opacity: 0; } 40% { opacity: 1; } }
.input-area { border-top: 1px solid var(--border-color); padding-top: 12px; }
.quick-chips { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 8px; }
.chip-item { cursor: pointer; transition: all 0.15s; }
.chip-item:hover { background: var(--color-light-green) !important; border-color: var(--color-primary) !important; }
.input-actions { display: flex; justify-content: flex-end; margin-top: 8px; }
.ml-8 { margin-left: 8px; }
.mb-8 { margin-bottom: 8px; }
.gap-8 { gap: 8px; }
.gap-16 { gap: 16px; }
.flex-center { display: flex; align-items: center; }
</style>
