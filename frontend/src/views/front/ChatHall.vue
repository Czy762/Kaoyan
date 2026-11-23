<template>
  <div class="chat-hall">
    <aside class="chat-sidebar" aria-label="会话与备考信息">
      <ChatSidebar
        :history-items="historyItems"
        :current-session="currentSession"
        :history-loading="historyLoading"
        :history-error="historyError"
        :profile-info="profileInfo"
        :profile-loading="profileLoading"
        @new-chat="newChat"
        @select="selectSession"
        @delete="deleteSession"
      />
    </aside>

    <section class="panel-card chat-main" aria-label="AI 考研问答">
      <header class="chat-header">
        <div class="chat-header-left">
          <el-button class="mobile-menu-btn" aria-label="打开会话列表" @click="mobileSidebarVisible = true">
            <el-icon><Menu /></el-icon>
          </el-button>
          <div class="chat-title-wrap">
            <span class="header-seal" aria-hidden="true">研</span>
            <div>
              <h1>AI 考研助手</h1>
              <p>基于你的知识库资料回答，引用可溯源</p>
            </div>
          </div>
        </div>
        <el-button :disabled="!messages.length" @click="clearChat">
          <el-icon><Delete /></el-icon>清空当前会话
        </el-button>
      </header>

      <div ref="chatContainer" class="chat-body" aria-live="polite">
        <div v-if="!messages.length" class="welcome-state">
          <span class="welcome-seal" aria-hidden="true">金榜题名</span>
          <div class="welcome-icon-wrap" aria-hidden="true">
            <span class="welcome-icon">研</span>
          </div>
          <h2>从一个具体问题开始</h2>
          <p>可以问知识点、讲解题目、生成备考计划，或上传题目图片直接识别。</p>
          <div class="suggestion-list">
            <button v-for="chip in quickChips" :key="chip" @click="quickInput(chip)">{{ chip }}</button>
          </div>
        </div>

        <article v-for="message in messages" :key="message.id" class="message-row" :class="message.role">
          <div class="message-avatar" :class="message.role" aria-hidden="true">
            <span v-if="message.role === 'assistant'" class="ai-seal">研</span>
            <span v-else class="me-seal">我</span>
          </div>
          <div class="message-bubble" :class="{ warning: message.warning, 'is-streaming': showCaret(message) }">
            <p v-html="formatMessageWithCitations(message.content)"></p>
            <!-- 考点梳理：考点卡片 + 关联图谱 -->
            <ExamPointView v-if="message.exam_point" :data="message.exam_point" />
            <ul v-if="message.attachments?.length" class="attachment-summary">
              <li v-for="attachment in message.attachments" :key="attachment.id || attachment.name">
                题目图片：{{ attachment.name }}
              </li>
            </ul>
            <!-- 显示溯源标注（紧凑 chip） -->
            <div v-if="message.citations?.length" class="citations-box">
              <span class="citations-label">知识来源</span>
              <div class="citations-chips">
                <button
                  v-for="(cite, ci) in message.citations"
                  :key="cite.document_id + '-' + cite.page + '-' + ci"
                  class="citation-chip"
                  :class="{ active: ci === 0 }"
                  :title="cite.snippet ? cite.snippet.slice(0, 120) : cite.guide_name"
                  @click="openCitation(cite)"
                >
                  <span class="chip-rank">{{ ci + 1 }}</span>
                  <span class="chip-name">{{ (cite.guide_name || '').slice(0, 24) }}<span v-if="(cite.guide_name || '').length > 24">…</span></span>
                  <span v-if="cite.page" class="chip-page">p{{ cite.page }}</span>
                </button>
              </div>
            </div>
          </div>
        </article>

        <div v-if="isStreaming" class="agent-status" role="status">
          <span class="typing-dots" aria-hidden="true"><i></i><i></i><i></i></span>
          <span>{{ streamStage || '正在处理你的需求' }}</span>
          <el-button text type="danger" @click="chatStore.cancelStream">停止</el-button>
        </div>
      </div>

      <footer class="chat-footer">
        <div class="composer">
          <el-input
            id="chat-message"
            v-model="userInput"
            type="textarea"
            :rows="2"
            resize="none"
            placeholder="输入你的问题，Ctrl + Enter 发送"
            @keydown.enter.ctrl.prevent="sendMessage"
          />
          <div class="composer-actions">
            <div class="media-actions">
              <VoiceRecorder @confirmed="useTranscript" />
              <AttachmentTray :kinds="['question']" @uploaded="handleAttachment" />
            </div>
            <el-button type="primary" :disabled="!canSend" :loading="isStreaming" @click="sendMessage">
              <el-icon><Promotion /></el-icon>发送
            </el-button>
          </div>
        </div>
        <div v-if="pendingAttachments.length" class="pending-attachments" role="status">
          <span>待随本次消息发送：</span>
          <el-tag v-for="item in pendingAttachments" :key="item.id || item.name" effect="plain" type="success">
            题目图片：{{ item.name }}
          </el-tag>
        </div>
        <div v-if="linkedDoc" class="linked-doc-bar">
          <span class="linked-doc-icon">📎</span>
          <span class="linked-doc-name" :title="linkedDoc.guide_name">{{ linkedDoc.guide_name }}</span>
          <el-tag size="small" type="warning" effect="plain">回答将优先检索该资料</el-tag>
          <el-icon class="linked-doc-close" title="移除关联" @click="clearLinkedDoc"><Close /></el-icon>
        </div>
        <p class="composer-hint">Ctrl + Enter 发送。语音转写必须确认后才会填入输入框。</p>
      </footer>
    </section>

    <!-- 移动端：会话与备考信息抽屉 -->
    <el-drawer
      v-model="mobileSidebarVisible"
      direction="ltr"
      size="min(86vw, 340px)"
      title="会话与备考信息"
    >
      <ChatSidebar
        :history-items="historyItems"
        :current-session="currentSession"
        :history-loading="historyLoading"
        :history-error="historyError"
        :profile-info="profileInfo"
        :profile-loading="profileLoading"
        @new-chat="newChat(); mobileSidebarVisible = false"
        @select="onSelectFromDrawer"
        @delete="deleteSession"
      />
    </el-drawer>

    <!-- 文件预览弹窗 -->
    <el-dialog
      v-model="previewVisible"
      :title="previewData?.guide_name || '文件预览'"
      width="80%"
      top="6vh"
      destroy-on-close
      @close="closePreview"
    >
      <div v-loading="previewLoading" class="preview-body">
        <el-alert v-if="previewError" type="error" :title="previewError" :closable="false" show-icon />
        <template v-else-if="previewData">
          <!-- PDF: iframe 直接渲染（隐藏浏览器查看器工具栏/缩略图）；带 token 供受限文档（真题）管理员预览 -->
          <iframe
            v-if="previewData.preview_strategy === 'iframe'"
            :src="previewUrlWithToken(previewData.file_url)"
            class="preview-iframe"
            frameborder="0"
          />
          <!-- TXT/MD: 服务返回 content，前端转码渲染 -->
          <pre v-else-if="previewData.preview_strategy === 'text'" class="preview-text">{{ previewData.content || previewData.preview_content || '无文本内容' }}</pre>
          <!-- Word/Excel: 仅管理员可下载 -->
          <div v-else class="preview-download">
            <el-icon><Download /></el-icon>
            <p>该文件类型不支持在线预览</p>
            <el-button v-if="isAdmin" type="primary" tag="a" :href="previewDownloadUrl()" download>下载文件</el-button>
            <p v-else class="no-download-tip">普通用户暂无下载权限</p>
          </div>
        </template>
      </div>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Close, Delete, Download, Menu, Promotion } from '@element-plus/icons-vue'
import chatApi from '@/api/chat'
import { knowledgeApi } from '@/api/knowledge'
import profileApi from '@/api/profile'
import AttachmentTray from '@/components/chat/AttachmentTray.vue'
import ChatSidebar from '@/components/chat/ChatSidebar.vue'
import VoiceRecorder from '@/components/chat/VoiceRecorder.vue'
import ExamPointView from '@/components/chat/ExamPointView.vue'
import { useChatStore } from '@/pinia/chatStore'
import { useUserStore } from '@/pinia/userStore'
import { formatContentWithMath } from '@/utils/format'

const router = useRouter()
const route = useRoute()

const userStore = useUserStore()
const isAdmin = computed(() => userStore.userInfo?.role === 'admin')

const chatStore = useChatStore()
// 从知识库"去问答大厅提问"跳转带入的文档上下文（本轮提问检索限定在该文档内）
const linkedDoc = ref(null)
const clearLinkedDoc = () => { linkedDoc.value = null }
const profileId = ref('')
const profileInfo = ref(null)
const profileLoading = ref(false)
const profileLoadError = ref(false)
const userInput = ref('')
const chatContainer = ref(null)
const pendingAttachments = ref([])
const historyLoading = ref(false)
const historyError = ref(false)
const mobileSidebarVisible = ref(false)
const previewLoading = ref(false)
const previewVisible = ref(false)
const previewData = ref(null)
const previewError = ref('')

const quickChips = ['极限的定义是什么', '2024年数学一真题怎么解', '帮我做个冲刺阶段复习计划', '错题总是反复出错怎么办']
const messages = computed(() => chatStore.messages)
const currentSession = computed(() => chatStore.currentSession)
const isStreaming = computed(() => chatStore.isStreaming)
const streamStage = computed(() => chatStore.streamStage)
const historyItems = computed(() => Object.values(chatStore.sessions).sort((a, b) => new Date(b.updated_at) - new Date(a.updated_at)))
const canSend = computed(() => Boolean(userInput.value.trim() && !isStreaming.value))

// 是否给该消息加打字机光标：流式中且是最后一条 assistant 消息
function showCaret(message) {
  if (!isStreaming.value || message.role !== 'assistant') return false
  const last = messages.value[messages.value.length - 1]
  return last && last.id === message.id
}

function createConversationId() {
  return `conversation-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`
}

async function scrollToBottom() {
  await nextTick()
  if (chatContainer.value) chatContainer.value.scrollTop = chatContainer.value.scrollHeight
}

function formatSessionTime(value) {
  if (!value) return ''
  return new Intl.DateTimeFormat('zh-CN', { month: 'numeric', day: 'numeric', hour: '2-digit', minute: '2-digit' }).format(new Date(value))
}

async function selectSession(id) {
  chatStore.cancelStream()
  await chatStore.loadSession(id)
  scrollToBottom()
}

function newChat() {
  chatStore.cancelStream()
  chatStore.setSession({ id: createConversationId(), profile_id: profileId.value })
  pendingAttachments.value = []
  userInput.value = ''
}

async function onSelectFromDrawer(id) {
  await selectSession(id)
  mobileSidebarVisible.value = false
}

async function clearChat() {
  const sid = chatStore.currentSession
  if (!sid) return
  try {
    await chatApi.clearConversationMessages(sid)
  } catch (err) {
    // 404：会话仅存在于本地缓存（后端无此会话），允许照常清空本地
    if (err.response?.status !== 404) {
      ElMessage.error('清空失败，请稍后重试')
      return
    }
  }
  chatStore.clearMessages()
  pendingAttachments.value = []
  ElMessage.success('已清空当前会话')
}

async function deleteSession(sessionId) {
  try {
    await ElMessageBox.confirm('确定删除该会话吗？删除后不可恢复。', '确认删除', { type: 'warning' })
  } catch { return }
  try {
    await chatApi.deleteConversation(sessionId)
  } catch (err) {
    // 仅当后端确认"不存在"（会话纯属本地缓存）时才照常清理本地；
    // 其余错误（网络/服务端）视为删除失败，保留本地，避免刷新后会话"复活"
    if (err.response?.status !== 404) {
      ElMessage.error('删除失败，请稍后重试')
      return
    }
  }
  chatStore.removeSessionLocal(sessionId)
  if (currentSession.value === sessionId) newChat()
  ElMessage.success('已删除')
}

function quickInput(text) {
  userInput.value = text
}

// 格式化消息内容：LaTeX 公式用 KaTeX 渲染，其余文本安全转义
function formatMessageWithCitations(content) {
  return formatContentWithMath(content)
}

// 点击溯源标签：新窗口打开参考文件。
// md/txt 附上引用片段参数，服务端渲染页面自动定位到对应行并高亮；PDF 带 #page 定位到引用页。
// 普通用户不允许下载文件，所有预览由服务端渲染完成。
function openCitation(cite) {
  if (!cite) return
  if (cite.file_url) {
    const [base, hash] = cite.file_url.split('#')
    const params = new URLSearchParams()
    if (cite.snippet) params.set('snippet', cite.snippet.slice(0, 400))
    // 携带 token：/uploads 对受限文档（真题）仅放行管理员，普通用户访问仍 404
    if (userStore.token) params.set('token', userStore.token)
    const qs = params.toString()
    const url = base + (qs ? '?' + qs : '') + (hash ? '#' + hash : '')
    window.open(url, '_blank')
    return
  }
  openKnowledgeDocument(cite.document_id)
}

async function openKnowledgeDocument(documentId) {
  if (!documentId) return
  previewLoading.value = true
  previewVisible.value = true
  previewData.value = null
  previewError.value = ''
  try {
    const data = await knowledgeApi.getFilePreview(documentId)
    previewData.value = data
  } catch (err) {
    previewError.value = err.message || '加载预览失败'
  } finally {
    previewLoading.value = false
  }
}

function closePreview() {
  previewVisible.value = false
  previewData.value = null
  previewError.value = ''
}

// 预览跳转地址（Word/Excel 等不支持在线预览时调用下载）
function previewDownloadUrl() {
  return previewData.value?.document_id
    ? knowledgeApi.getDownloadUrl(previewData.value.document_id)
    : ''
}

// iframe 预览 URL：追加 token 查询参数（受限文档仅管理员可预览，普通用户访问仍 404）
function previewUrlWithToken(url) {
  if (!url) return url
  const [base, hash] = url.split('#')
  const params = new URLSearchParams()
  if (userStore.token) params.set('token', userStore.token)
  const qs = params.toString()
  return base + (qs ? '?' + qs : '') + (hash ? '#' + hash : '')
}

function useTranscript(text) {
  userInput.value = text
  ElMessage.success('转写内容已填入，请确认后发送')
}

function handleAttachment({ kind, file, result }) {
  if (!result || !result.id) {
    ElMessage.error('图片上传失败，请重试')
    return
  }
  const attachment = {
    id: result.id,
    kind,
    name: file.name,
    status: 'uploaded'
  }
  pendingAttachments.value.push(attachment)
  userInput.value = userInput.value || '请分析我上传的题目图片'
  ElMessage.success('题目图片已添加，发送消息时将一起处理')
}

function eventText(payload) {
  if (typeof payload === 'string') return payload
  return payload?.token || payload?.delta || payload?.content || payload?.message || payload?.question || ''
}

async function sendMessage() {
  if (!canSend.value) return
  if (!chatStore.currentSession) newChat()
  const profileIds = profileId.value ? [profileId.value] : []

  const conversationId = chatStore.currentSession
  const content = userInput.value.trim()
  const attachments = pendingAttachments.value.map(item => ({ ...item }))
  chatStore.addMessage({ role: 'user', content, attachments })
  userInput.value = ''
  pendingAttachments.value = []
  chatStore.isStreaming = true
  chatStore.streamStage = '请求已提交'
  const controller = new AbortController()
  chatStore.activeController = controller
  await scrollToBottom()

  try {
    let pendingExamPoint = null
    await chatApi.streamTurn(conversationId, {
      message: content,
      profile_ids: profileIds,
      knowledge_document_id: linkedDoc.value?.document_id || '',
      attachments: attachments.map(item => ({ id: item.id, kind: item.kind, confirmations: item.confirmations || [] }))
    }, {
      signal: controller.signal,
      onEvent(type, payload) {
        if (type === 'accepted') chatStore.streamStage = '已接收，正在检索知识库'
        if (type === 'token') chatStore.appendAssistantToken(eventText(payload))
        if (type === 'clarification') chatStore.addMessage({ role: 'assistant', content: eventText(payload) })
        if (type === 'warning') chatStore.addMessage({ role: 'assistant', content: eventText(payload), warning: true })
        if (type === 'memory_candidate') ElMessage.success('已记住这条备考信息，可在「个人中心 → 助手记忆」中确认')
        if (type === 'exam_point') pendingExamPoint = payload.exam_point
        if (type === 'completed') chatStore.finishAssistant({ ...(payload || {}), exam_point: pendingExamPoint })
        if (type === 'error') throw new Error(eventText(payload) || '对话处理失败')
        scrollToBottom()
      }
    })
  } catch (error) {
    if (error.name !== 'AbortError') {
      chatStore.finishAssistant({ content: `暂时无法完成这次请求：${error.message}` })
    }
  } finally {
    chatStore.isStreaming = false
    chatStore.streamStage = ''
    chatStore.activeController = null
    scrollToBottom()
  }
}

watch(profileId, (value) => {
  const session = chatStore.sessions[chatStore.currentSession]
  if (session) session.profile_id = value
}, { immediate: true })

onMounted(async () => {
  // 加载当前用户的备考档案（默认档案懒创建），把 profile_id 带进会话
  profileLoading.value = true
  try {
    const res = await profileApi.list()
    const profiles = res.items || []
    const defaultProfile = profiles.find(p => p.is_default) || profiles[0]
    if (defaultProfile) {
      profileId.value = defaultProfile.id
      profileInfo.value = defaultProfile
    }
  } catch {
    profileLoadError.value = true
  } finally {
    profileLoading.value = false
  }

  // 支持从其它页面带预填问题进入（如学习计划/错题本的快捷提问）
  if (route.query.prompt && !userInput.value) {
    userInput.value = String(route.query.prompt)
  }
  // 从知识库"去问答大厅提问"跳入：附带当前文档作为检索上下文
  if (route.query.doc) {
    linkedDoc.value = {
      document_id: String(route.query.doc),
      guide_name: String(route.query.guide || '知识库文档'),
    }
    ElMessage.success(`已关联知识库文件「${linkedDoc.value.guide_name}」，提问将优先检索该资料`)
  }
  historyLoading.value = true
  const historyResult = await chatStore.loadHistory()
  historyError.value = historyResult === false
  historyLoading.value = false
  if (!chatStore.currentSession) {
    const first = historyItems.value[0]
    first ? await selectSession(first.id) : newChat()
  } else {
    // 用后端最新数据覆盖本地缓存（旧缓存可能含已下架/真题引用，避免"无文件地址"/404）
    await chatStore.loadSession(chatStore.currentSession)
  }
})

onBeforeUnmount(() => chatStore.cancelStream())
</script>

<style scoped lang="scss">
.chat-hall {
  display: grid;
  grid-template-columns: minmax(240px, 290px) minmax(0, 1fr);
  gap: 20px;
  max-width: 1380px;
  margin: 0 auto;
}

.chat-sidebar { display: flex; flex-direction: column; gap: 18px; }
.panel-card { background: var(--color-surface); border: 1px solid var(--color-border); border-radius: var(--radius-md); box-shadow: none; overflow: hidden; }
.field-label { display: block; margin-bottom: 7px; font-size: 13px; font-weight: 600; color: var(--color-text-regular); }
.chat-main { min-height: calc(100vh - 182px); display: grid; grid-template-rows: auto minmax(320px, 1fr) auto auto; height: calc(100vh - 182px); }
.chat-body {
  padding: 24px;
  overflow-y: auto;
  overflow-x: hidden;
  background: var(--color-surface-soft);
  flex: 1;
  min-height: 0;
}
.chat-header { min-height: 76px; padding: 14px 22px; display: flex; align-items: center; justify-content: space-between; gap: 16px; border-bottom: 1px solid var(--color-border); background: var(--color-surface); }
.chat-header-left { display: flex; align-items: center; gap: 10px; min-width: 0; }
.mobile-menu-btn { display: none; }
.chat-title-wrap { display: flex; align-items: center; gap: 12px; }
.header-seal {
  width: 40px;
  height: 40px;
  border-radius: var(--radius-sm);
  background: var(--color-primary);
  color: var(--color-text-inverse);
  font-family: var(--font-serif);
  font-weight: var(--weight-semibold);
  font-size: 17px;
  display: grid;
  place-items: center;
  box-shadow: none;
}
.chat-header h1 { font-size: 19px; margin: 0 0 3px; color: var(--color-text-primary); }
.chat-header p { margin: 0; color: var(--color-text-secondary); }
.welcome-state {
  position: relative;
  min-height: 100%;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  padding: 32px;
}
.welcome-icon-wrap {
  width: 64px;
  height: 64px;
  margin-bottom: 18px;
  border-radius: var(--radius-md);
  background: var(--color-primary);
  box-shadow: none;
  display: grid;
  place-items: center;
}
.welcome-icon {
  font-family: var(--font-serif);
  font-weight: var(--weight-semibold);
  font-size: 30px;
  color: var(--color-text-inverse);
}
.welcome-seal {
  position: absolute;
  top: 6%;
  right: 5%;
  padding: 5px 9px;
  border: 1px solid var(--red-line);
  border-radius: var(--radius-xs);
  color: var(--red);
  background: var(--red-soft);
  font-family: var(--font-serif);
  font-size: var(--text-xs);
  letter-spacing: 2px;
  box-shadow: none;
}
.welcome-state h2 { margin: 0 0 8px; color: var(--color-text-primary); font-size: 22px; }
.welcome-state p { color: var(--color-text-secondary); margin: 0; max-width: 46ch; }
.suggestion-list { display: flex; justify-content: center; flex-wrap: wrap; gap: 10px; margin-top: 22px; }
.suggestion-list button {
  min-height: 38px;
  padding: 8px 15px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-pill);
  background: var(--color-surface);
  color: var(--color-primary-700);
  cursor: pointer;
  font-size: 14px;
  transition: transform var(--motion-fast) var(--ease-standard), box-shadow var(--motion-base) var(--ease-standard), border-color var(--motion-base) var(--ease-standard);
}
.suggestion-list button:hover {
  border-color: var(--color-primary-200);
  background: var(--color-primary-50);
}
.message-row { display: flex; align-items: flex-start; gap: 10px; margin-bottom: 18px; }
.message-row.user { flex-direction: row-reverse; }
.message-avatar {
  width: 40px;
  height: 40px;
  flex: 0 0 40px;
  display: grid;
  place-items: center;
  color: var(--color-text-inverse);
  font-weight: var(--weight-semibold);
  box-shadow: none;
}
.message-avatar.assistant {
  width: 28px;
  height: 28px;
  flex: 0 0 28px;
  margin-top: 4px;
  background: var(--red-soft);
  border: 1px solid var(--red-line);
  color: var(--red);
  border-radius: var(--radius-xs);
}
.message-avatar.user {
  background: var(--color-accent);
  border-radius: var(--radius-sm);
}
.ai-seal, .me-seal {
  font-family: var(--font-serif);
  font-weight: var(--weight-semibold);
  font-size: 17px;
  letter-spacing: 1px;
}
.ai-seal { font-size: 13px; }
.message-bubble {
  position: relative;
  max-width: min(78%, 720px);
  padding: 13px 17px;
  border-radius: var(--radius-sm);
  background: var(--color-surface);
  border: 1px solid var(--color-border);
  color: var(--color-text-primary);
  box-shadow: none;
  animation: msg-in 0.28s var(--ease-standard);
}
/* AI 回答：文档式排版，去气泡，直接排在纸面上 */
.message-row.assistant .message-bubble {
  background: transparent;
  border: none;
  padding: 2px 0 0;
  max-width: min(100%, 780px);
}
.message-row.assistant .message-bubble.warning {
  background: var(--color-warning-soft);
  border: 1px solid var(--gold);
  padding: 13px 17px;
}
.message-row.assistant .message-bubble::before { display: none; }
.message-row.user .message-bubble {
  background: var(--red-soft);
  color: var(--ink-1);
  border: 1px solid var(--red-line);
  border-radius: var(--radius-sm);
  box-shadow: none;
}
.message-row.user .message-bubble::before { display: none; }
.message-bubble p strong { color: var(--color-primary-700); }
.message-row.user .message-bubble p strong { color: var(--red-deep); }
.message-bubble p code {
  background: var(--color-surface-muted);
  border-radius: 4px;
  padding: 1px 6px;
  font-size: 13px;
  color: var(--color-primary-700);
}
.message-row.user .message-bubble p code { background: rgba(255, 255, 255, 0.7); color: var(--red-deep); }
@keyframes msg-in {
  from { opacity: 0; transform: translateY(8px); }
  to { opacity: 1; transform: translateY(0); }
}
.message-bubble.warning { border-color: var(--gold); background: #fffaf0; }
.message-bubble p { margin: 0; line-height: 1.7; white-space: pre-wrap; word-break: break-word; }
.attachment-summary { margin: 10px 0 0; padding-left: 18px; font-size: 13px; }
.agent-status { display: flex; align-items: center; gap: 10px; color: var(--color-text-secondary); padding: 4px 0; }
.typing-dots { display: inline-flex; gap: 4px; }
.typing-dots i {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--color-primary);
  animation: typing 1.2s infinite ease-in-out;
}
.typing-dots i:nth-child(2) { animation-delay: 0.15s; }
.typing-dots i:nth-child(3) { animation-delay: 0.3s; }
@keyframes typing {
  0%, 60%, 100% { opacity: 0.25; transform: translateY(0); }
  30% { opacity: 1; transform: translateY(-3px); }
}
.chat-footer { padding: 16px 22px 18px; border-top: 1px solid var(--color-border); background: #fff; flex-shrink: 0; }
.composer {
  border: 1px solid var(--color-border);
  border-radius: var(--radius-md);
  background: var(--color-surface);
  padding: 8px 10px 8px;
  transition: border-color var(--motion-fast) var(--ease-standard);

  &:focus-within { border-color: var(--red-line); }

  :deep(.el-textarea__inner) {
    box-shadow: none !important;
    background: transparent;
    padding: 8px 6px;
    font-size: 15px;
    line-height: 1.7;
    min-height: 58px !important;
  }
}
.composer-actions { display: flex; align-items: center; justify-content: space-between; gap: 14px; margin-top: 4px; padding-top: 8px; border-top: 1px solid var(--color-border); }
.media-actions { display: flex; flex-wrap: wrap; gap: 8px; }
.pending-attachments { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; margin-top: 10px; color: var(--color-text-secondary); font-size: 12px; }
.linked-doc-bar { display: flex; align-items: center; gap: 8px; margin-top: 10px; padding: 8px 12px; background: var(--color-surface-soft); border: 1px dashed var(--color-border); border-radius: 8px; font-size: 13px; color: var(--color-text-primary); }
.linked-doc-icon { flex: 0 0 auto; }
.linked-doc-name { flex: 1 1 auto; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-weight: 600; }
.linked-doc-close { flex: 0 0 auto; cursor: pointer; color: var(--color-text-tertiary); }
.linked-doc-close:hover { color: var(--color-danger); }
.composer-hint { margin: 9px 0 0; color: var(--color-text-muted); font-size: 12px; }

/* 预览弹窗样式 */
.preview-body { min-height: 60vh; }
.preview-iframe { width: 100%; height: 70vh; border: 0; }
.preview-text { white-space: pre-wrap; word-break: break-word; max-height: 70vh; overflow: auto; padding: 12px; background: #f7f9fb; border-radius: 4px; font-family: inherit; }
.preview-download { display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 12px; height: 30vh; color: var(--color-text-secondary); }
.preview-download .no-download-tip { margin: 0; font-size: 13px; color: var(--color-text-tertiary); }

/* 溯源标注样式（紧凑 chip：一行小胶囊，默认只显示 序号+文档名+页码，snippet 走 hover tooltip） */
.citations-box {
  margin-top: 10px;
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}
.citations-label {
  flex: 0 0 auto;
  font-size: 12px;
  font-weight: 600;
  color: var(--color-text-secondary);
}
.citations-chips {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}
.citation-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-height: 26px;
  padding: 2px 9px 2px 3px;
  border: 1px solid var(--color-border);
  border-radius: var(--radius-pill);
  background: var(--color-surface);
  cursor: pointer;
  font-size: 12px;
  color: var(--color-text-regular);
  transition:
    border-color var(--motion-fast) var(--ease-standard),
    background-color var(--motion-fast) var(--ease-standard),
    box-shadow var(--motion-fast) var(--ease-standard);
  animation: cite-in 0.3s var(--ease-standard) both;
}
.citation-chip:hover {
  border-color: var(--color-primary-200);
  background: var(--color-primary-50);
  box-shadow: none;
}
.citation-chip.active {
  border-color: var(--color-primary);
  background: var(--color-primary-50);
}
.chip-rank {
  flex: 0 0 auto;
  width: 16px;
  height: 16px;
  display: grid;
  place-items: center;
  border-radius: 50%;
  background: var(--color-primary-100);
  color: var(--color-primary-700);
  font-size: 10px;
  font-weight: 700;
}
.citation-chip.active .chip-rank {
  background: var(--color-primary);
  color: #fff;
}
.chip-name {
  color: var(--color-text-primary);
  font-weight: 500;
  white-space: nowrap;
}
.chip-page {
  font-size: 11px;
  color: var(--color-primary-700);
  background: var(--color-primary-50);
  padding: 0 6px;
  border-radius: var(--radius-pill);
  line-height: 18px;
}
@keyframes cite-in {
  from { opacity: 0; transform: translateY(4px); }
  to { opacity: 1; transform: translateY(0); }
}

/* 打字机光标：流式输出时最后一条消息的内容段落末尾闪烁 */
.message-bubble.is-streaming > p:first-child::after {
  content: '▍';
  margin-left: 2px;
  color: var(--color-primary);
  animation: caret-blink 1s steps(2, start) infinite;
}
@keyframes caret-blink {
  to { visibility: hidden; }
}

@media (max-width: 900px) {
  .chat-hall { grid-template-columns: 1fr; }
  .chat-sidebar { display: none; }
  .mobile-menu-btn { display: inline-flex; }
  .chat-main { min-height: 720px; }
}

@media (max-width: 640px) {
  .chat-header, .composer-actions { align-items: stretch; flex-direction: column; }
  .message-bubble { max-width: 88%; }
  .media-actions { display: grid; grid-template-columns: 1fr; }
}
</style>