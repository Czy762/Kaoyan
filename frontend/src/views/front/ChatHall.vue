<template>
  <div class="chat-hall">
    <aside class="chat-sidebar" aria-label="会话与档案">
      <section v-loading="historyLoading" class="panel-card history-panel">
        <header class="panel-header">
          <span class="panel-title"><el-icon><ChatDotRound /></el-icon>历史会话</span>
          <el-button type="primary" plain @click="newChat">
            <el-icon><Plus /></el-icon>新会话
          </el-button>
        </header>
        <el-alert v-if="historyError" class="side-alert" type="warning" :closable="false" show-icon title="历史会话暂时无法加载" />
        <div v-if="historyItems.length" class="session-list">
          <div
            v-for="item in historyItems"
            :key="item.id"
            class="session-item"
            :class="{ active: currentSession === item.id }"
            @click="selectSession(item.id)"
            role="button"
            tabindex="0"
          >
            <div class="session-main">
              <span class="session-title">{{ item.title || '未命名会话' }}</span>
              <span class="session-time">{{ formatSessionTime(item.updated_at || item.created_at) }}</span>
            </div>
            <el-button 
              class="delete-btn" 
              size="small" 
              text 
              @click.stop="deleteSession(item.id)"
            >
              <el-icon><Delete /></el-icon>
            </el-button>
          </div>
        </div>
        <el-empty v-else description="暂无历史会话" :image-size="56" />
      </section>

      <section v-loading="profileLoading" class="panel-card profile-panel">
        <header class="panel-header">
          <span class="panel-title"><el-icon><User /></el-icon>当前档案</span>
        </header>
        <div class="profile-body">
          <label class="field-label" for="chat-profile">健康档案</label>
          <el-select id="chat-profile" v-model="profileId" placeholder="请选择档案" class="profile-select">
            <el-option v-for="profile in profiles" :key="profile.id" :label="profile.name" :value="profile.id" />
          </el-select>
          <dl v-if="currentProfile" class="profile-facts">
            <div><dt>身高</dt><dd>{{ heightDisplay }}</dd></div>
            <div><dt>活动量</dt><dd>{{ activityDisplay }}</dd></div>
            <div><dt>慢病约束</dt><dd>{{ chronicDisplay }}</dd></div>
            <div><dt>过敏原</dt><dd>{{ allergenDisplay }}</dd></div>
          </dl>
          <p v-if="currentProfile" class="profile-source">来自长期记忆。档案变更后，后续建议会使用最新内容。</p>
          <p v-else class="empty-copy">选择档案后，助手会按真实健康信息给出建议。</p>
        </div>
      </section>
    </aside>

    <section class="panel-card chat-main" aria-label="AI 膳食对话">
      <header class="chat-header">
        <div>
          <h1>AI 膳食助手</h1>
          <p>{{ currentProfile ? `正在使用「${currentProfile.name}」档案` : '请先选择健康档案' }}</p>
        </div>
        <el-button :disabled="!messages.length" @click="clearChat">
          <el-icon><Delete /></el-icon>清空当前会话
        </el-button>
      </header>

      <div ref="chatContainer" class="chat-body" aria-live="polite">
        <div v-if="!messages.length" class="welcome-state">
          <el-icon class="welcome-icon"><Food /></el-icon>
          <h2>从一个具体需求开始</h2>
          <p>可以询问菜谱、调整当前方案，或上传食物图片和体检单。</p>
          <div class="suggestion-list">
            <button v-for="chip in quickChips" :key="chip" @click="quickInput(chip)">{{ chip }}</button>
          </div>
        </div>

        <article v-for="message in messages" :key="message.id" class="message-row" :class="message.role">
          <div class="message-avatar" aria-hidden="true">
            <el-icon v-if="message.role === 'assistant'"><Service /></el-icon>
            <span v-else>{{ currentProfile?.name?.charAt(0) || '我' }}</span>
          </div>
          <div class="message-bubble" :class="{ warning: message.warning }">
            <p v-html="formatMessageWithCitations(message.content)"></p>
            <ul v-if="message.attachments?.length" class="attachment-summary">
              <li v-for="attachment in message.attachments" :key="attachment.id || attachment.name">
                {{ attachment.kind === 'medical_report' ? '体检单' : '食物图片' }}：{{ attachment.name }}
              </li>
            </ul>
            <!-- 显示溯源标注 -->
            <div v-if="message.citations?.length" class="citations-box">
              <div class="citations-label">📚 知识来源：</div>
              <div class="citations-list">
                <el-tag
                  v-for="cite in message.citations"
                  :key="cite.document_id + '-' + cite.page"
                  size="small"
                  type="info"
                  class="citation-tag"
                  title="点击查看原文对应页"
                  @click="openCitation(cite)"
                >
                  📄 {{ cite.guide_name }}<template v-if="cite.page"> (第{{ cite.page }}页)</template>
                </el-tag>
              </div>
            </div>
          </div>
        </article>

        <div v-if="isStreaming" class="agent-status" role="status">
          <el-icon class="is-loading"><Loading /></el-icon>
          <span>{{ streamStage || '正在处理你的需求' }}</span>
          <el-button text type="danger" @click="chatStore.cancelStream">停止</el-button>
        </div>
      </div>

      <div v-if="pendingMedicalMetrics.length" class="medical-confirm" data-medical-confirm role="alert" aria-labelledby="medical-confirm-title">
        <div>
          <strong id="medical-confirm-title"><el-icon><WarningFilled /></el-icon>请确认体检单提取结果</strong>
          <p>低置信度或单位不明确的值不会直接用于饮食分析。</p>
        </div>
        <div class="metric-grid">
          <label v-for="metric in pendingMedicalMetrics" :key="metric.field">
            <span>{{ metric.label || metric.field }} {{ metric.unit || '' }}<em v-if="metric.confidence != null">置信度 {{ Math.round(metric.confidence * 100) }}%</em></span>
            <el-input v-model="metric.value" />
          </label>
        </div>
        <el-button type="primary" @click="confirmMedicalMetrics">确认这些数值</el-button>
      </div>

      <footer class="chat-footer">
        <label class="field-label" for="chat-message">输入饮食需求</label>
        <el-input
          id="chat-message"
          v-model="userInput"
          type="textarea"
          :rows="3"
          resize="none"
          placeholder="例如：晚餐清淡一些，保留已经锁定的菜品"
          @keydown.enter.ctrl.prevent="sendMessage"
        />
        <div class="composer-actions">
          <div class="media-actions">
            <VoiceRecorder @confirmed="useTranscript" />
            <AttachmentTray :profile-id="profileId" @uploaded="handleAttachment" />
          </div>
          <el-button type="primary" size="large" :disabled="!canSend" :loading="isStreaming" @click="sendMessage">
            <el-icon><Promotion /></el-icon>发送
          </el-button>
        </div>
        <div v-if="pendingAttachments.length" class="pending-attachments" role="status">
          <span>待随本次消息发送：</span>
          <el-tag v-for="item in pendingAttachments" :key="item.id || item.name" effect="plain" type="success">
            {{ item.kind === 'medical_report' ? '体检单' : '食物图片' }}：{{ item.name }}
          </el-tag>
        </div>
        <p class="composer-hint">Ctrl + Enter 发送。语音转写必须确认后才会填入输入框。</p>
      </footer>
    </section>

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
          <!-- PDF: iframe 直接渲染 -->
          <iframe
            v-if="previewData.preview_strategy === 'iframe'"
            :src="previewData.file_url"
            class="preview-iframe"
            frameborder="0"
          />
          <!-- TXT/MD: 服务返回 content，前端转码渲染 -->
          <pre v-else-if="previewData.preview_strategy === 'text'" class="preview-text">{{ previewData.content || previewData.preview_content || '无文本内容' }}</pre>
          <!-- Word/Excel: 下载提示 -->
          <div v-else class="preview-download">
            <el-icon><Download /></el-icon>
            <p>该文件类型不支持在线预览</p>
            <el-button type="primary" tag="a" :href="previewDownloadUrl()" download>下载文件</el-button>
          </div>
        </template>
      </div>
    </el-dialog>
  </div>
</template>

<script setup>
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import { ChatDotRound, Delete, Download, Food, Loading, Plus, Promotion, Service, User, WarningFilled } from '@element-plus/icons-vue'
import archiveApi from '@/api/archive'
import chatApi from '@/api/chat'
import { knowledgeApi } from '@/api/knowledge'
import AttachmentTray from '@/components/chat/AttachmentTray.vue'
import VoiceRecorder from '@/components/chat/VoiceRecorder.vue'
import { useChatStore } from '@/pinia/chatStore'
import { useDietStore } from '@/pinia/dietStore'

const router = useRouter()

const chatStore = useChatStore()
const dietStore = useDietStore()
const profiles = ref([])
const profileId = ref('')
const userInput = ref('')
const chatContainer = ref(null)
const pendingAttachments = ref([])
const pendingMedicalMetrics = ref([])
const historyLoading = ref(false)
const profileLoading = ref(false)
const historyError = ref(false)
const previewLoading = ref(false)
const previewVisible = ref(false)
const previewData = ref(null)
const previewError = ref('')

const quickChips = ['晚餐清淡一些', '调整当前方案的蛋白质', '分析今天的营养摄入', '推荐一道 20 分钟内完成的菜']
const messages = computed(() => chatStore.messages)
const currentSession = computed(() => chatStore.currentSession)
const isStreaming = computed(() => chatStore.isStreaming)
const streamStage = computed(() => chatStore.streamStage)
const currentProfile = computed(() => profiles.value.find(item => item.id === profileId.value) || null)
const heightDisplay = computed(() => currentProfile.value?.height_cm ? `${currentProfile.value.height_cm} cm` : '未记录')
const activityDisplay = computed(() => {
  const profile = currentProfile.value
  // 仅显示真实存在的活动量数据，不生成伪默认值
  return profile?.activity_level || profile?.indicators?.activity_level || profile?.preferences?.activity_level || profile?.recent_activity || '未记录'
})
const chronicDisplay = computed(() => {
  const values = currentProfile.value?.chronic || currentProfile.value?.chronic_conditions || []
  return Array.isArray(values) && values.length ? values.join('、') : '未记录'
})
const allergenDisplay = computed(() => {
  const values = currentProfile.value?.allergens || []
  return Array.isArray(values) && values.length ? values.join('、') : '未记录'
})
const historyItems = computed(() => Object.values(chatStore.sessions).sort((a, b) => new Date(b.updated_at) - new Date(a.updated_at)))
const canSend = computed(() => Boolean(userInput.value.trim() && !isStreaming.value && !pendingMedicalMetrics.value.length))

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
  profileId.value = chatStore.sessions[id]?.profile_id || profileId.value
  scrollToBottom()
}

function newChat() {
  chatStore.cancelStream()
  chatStore.setSession({ id: createConversationId(), profile_id: profileId.value })
  pendingAttachments.value = []
  pendingMedicalMetrics.value = []
  userInput.value = ''
}

function clearChat() {
  chatStore.clearMessages()
  pendingAttachments.value = []
  pendingMedicalMetrics.value = []
}

async function deleteSession(sessionId) {
  try {
    await ElMessageBox.confirm('确定删除该会话吗？删除后不可恢复。', '确认删除', { type: 'warning' })
  } catch { return }
  try {
    await chatApi.deleteConversation(sessionId)
    chatStore.removeSessionLocal(sessionId)
    if (currentSession.value === sessionId) newChat()
    ElMessage.success('已删除')
  } catch (err) {
    ElMessage.error(`删除失败：${err.message || '服务异常'}`)
  }
}

function quickInput(text) {
  userInput.value = text
}

// 格式化消息内容，支持HTML
function formatMessageWithCitations(content) {
  if (!content) return ''
  // 转义HTML特殊字符，但保留换行
  return content
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/\n/g, '<br>')
}

// 打开知识库预览弹窗（调用 file-preview 返回预览策略）
// 点击溯源标签：优先新窗口打开 PDF 并定位到对应页；无文件地址时回退弹窗预览
function openCitation(cite) {
  if (!cite) return
  if (cite.file_url) {
    window.open(cite.file_url, '_blank')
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
  if (kind === 'medical_report') {
    pendingMedicalMetrics.value = (result.confirmations || result.metrics || [])
      .filter(item => item.requires_confirmation !== false)
      .map(item => ({ ...item }))
  }
  const label = kind === 'medical_report' ? '体检单' : '食物图片'
  userInput.value = userInput.value || `请分析我上传的${label}`
  ElMessage.success(`${label}已添加，发送消息时将一起处理`)
}

function confirmMedicalMetrics() {
  const attachment = pendingAttachments.value.find(item => item.kind === 'medical_report')
  if (attachment) attachment.confirmations = pendingMedicalMetrics.value.map(item => ({ field: item.field, value: item.value, unit: item.unit }))
  pendingMedicalMetrics.value = []
  ElMessage.success('已确认，发送消息后开始饮食相关分析')
}

function eventText(payload) {
  if (typeof payload === 'string') return payload
  return payload?.token || payload?.delta || payload?.content || payload?.message || payload?.question || ''
}

async function sendMessage() {
  if (!canSend.value) return
  if (!chatStore.currentSession) newChat()
  // 如果选择了档案，使用档案ID；否则使用空数组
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
    await chatApi.streamTurn(conversationId, {
      message: content,
      profile_ids: profileIds,
      attachments: attachments.map(item => ({ id: item.id, kind: item.kind, confirmations: item.confirmations || [] }))
    }, {
      signal: controller.signal,
      onEvent(type, payload) {
        if (type === 'accepted') chatStore.streamStage = '已接收，正在检索档案与菜谱'
        if (type === 'token') chatStore.appendAssistantToken(eventText(payload))
        if (type === 'clarification') chatStore.addMessage({ role: 'assistant', content: eventText(payload) })
        if (type === 'warning') chatStore.addMessage({ role: 'assistant', content: eventText(payload), warning: true })
        if (type === 'plan_patch') {
          dietStore.applyPlanPatch(payload.patch || payload.operations || [])
          chatStore.streamStage = '已局部更新当前方案'
        }
        if (type === 'completed') chatStore.finishAssistant(payload || {})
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
  profileLoading.value = true
  historyLoading.value = true
  const [profilesResult, historyResult] = await Promise.allSettled([
    archiveApi.getList({ page: 1, page_size: 100 }),
    chatStore.loadHistory()
  ])
  if (profilesResult.status === 'fulfilled') {
    profiles.value = profilesResult.value.items || []
    profileId.value = profiles.value[0]?.id || ''
  }
  historyError.value = historyResult.status === 'rejected'
  profileLoading.value = false
  historyLoading.value = false
  if (!chatStore.currentSession) {
    const first = historyItems.value[0]
    first ? await selectSession(first.id) : newChat()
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
.panel-card { background: #fff; border: 1px solid var(--color-border); border-radius: var(--radius-lg); box-shadow: var(--shadow-card); overflow: hidden; }
.panel-header { min-height: 64px; padding: 10px 16px; border-bottom: 1px solid var(--color-border); display: flex; align-items: center; justify-content: space-between; gap: 10px; }
.panel-title { display: inline-flex; align-items: center; gap: 8px; color: var(--color-text-primary); font-weight: 650; }
.session-list { padding: 8px; max-height: 430px; overflow: auto; }
.session-item { width: 100%; min-height: 56px; padding: 9px 11px; display: flex; align-items: center; gap: 6px; border: 0; border-radius: var(--radius-sm); background: transparent; color: var(--color-text-regular); cursor: pointer; text-align: left; }
.session-item:hover, .session-item:focus-visible { background: var(--color-primary-50); }
.session-item.active { background: var(--color-primary-100); color: var(--color-primary-700); }
.session-main { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 3px; }
.delete-btn { opacity: 0; transition: opacity .15s; padding: 4px; margin-left: auto; }
.session-item:hover .delete-btn, .session-item.active .delete-btn { opacity: 1; }
.session-title { width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-weight: 600; }
.session-time { font-size: 12px; color: var(--color-text-secondary); }
.profile-body { padding: 16px; }
.field-label { display: block; margin-bottom: 7px; font-size: 13px; font-weight: 600; color: var(--color-text-regular); }
.profile-select { width: 100%; }
.profile-facts { margin: 14px 0 0; display: grid; gap: 8px; }
.profile-facts div { display: flex; justify-content: space-between; gap: 12px; }
.profile-facts dt { color: var(--color-text-secondary); }
.profile-facts dd { margin: 0; color: var(--color-text-primary); font-weight: 600; }
.profile-facts dd { max-width: 160px; text-align: right; overflow-wrap: anywhere; }
.profile-source { margin: 12px 0 0; padding-top: 12px; border-top: 1px solid var(--color-border); color: var(--color-text-secondary); font-size: 12px; line-height: 1.55; }
.side-alert { margin: 10px; width: auto; }
.empty-copy { color: var(--color-text-secondary); line-height: 1.6; margin: 14px 0 0; }
.chat-main { min-height: calc(100vh - 128px); display: grid; grid-template-rows: auto minmax(340px, 1fr) auto auto; height: calc(100vh - 128px); }
.chat-body { padding: 24px; overflow-y: auto; overflow-x: hidden; background: #f8fcf9; flex: 1; min-height: 0; }
.chat-header { min-height: 76px; padding: 14px 22px; display: flex; align-items: center; justify-content: space-between; gap: 16px; border-bottom: 1px solid var(--color-border); background: linear-gradient(135deg, var(--color-primary-50), #fff); }
.chat-header h1 { font-size: 19px; margin: 0 0 3px; color: var(--color-text-primary); }
.chat-header p { margin: 0; color: var(--color-text-secondary); }
.chat-body { padding: 24px; overflow-y: auto; overflow-x: hidden; background: #f8fcf9; flex: 1; min-height: 0; }
.welcome-icon { font-size: 48px; color: var(--color-primary); margin-bottom: 14px; }
.welcome-state h2 { margin: 0 0 8px; color: var(--color-text-primary); }
.welcome-state p { color: var(--color-text-secondary); margin: 0; }
.suggestion-list { display: flex; justify-content: center; flex-wrap: wrap; gap: 10px; margin-top: 22px; }
.suggestion-list button { min-height: 44px; padding: 8px 15px; border: 1px solid var(--color-primary-200); border-radius: var(--radius-pill); background: #fff; color: var(--color-primary-700); cursor: pointer; }
.message-row { display: flex; align-items: flex-start; gap: 10px; margin-bottom: 18px; }
.message-row.user { flex-direction: row-reverse; }
.message-avatar { width: 38px; height: 38px; flex: 0 0 38px; border-radius: 50%; display: grid; place-items: center; background: var(--color-primary); color: #fff; font-weight: 700; }
.message-row.assistant .message-avatar { background: var(--color-primary-100); color: var(--color-primary-700); }
.message-bubble { max-width: min(78%, 720px); padding: 12px 15px; border-radius: 6px 16px 16px 16px; background: #fff; border: 1px solid var(--color-border); color: var(--color-text-primary); box-shadow: var(--shadow-sm); }
.message-row.user .message-bubble { background: var(--color-primary); color: #fff; border: 0; border-radius: 16px 6px 16px 16px; }
.message-bubble.warning { border-color: #f0b429; background: #fffaf0; }
.message-bubble p { margin: 0; line-height: 1.7; white-space: pre-wrap; word-break: break-word; }
.attachment-summary { margin: 10px 0 0; padding-left: 18px; font-size: 13px; }
.agent-status { display: flex; align-items: center; gap: 8px; color: var(--color-text-secondary); }
.medical-confirm { padding: 16px 22px; border-top: 1px solid #f0d49a; border-bottom: 1px solid #f0d49a; background: #fffaf0; display: grid; gap: 14px; flex-shrink: 0; }
.medical-confirm p { margin: 4px 0 0; color: var(--color-text-secondary); }
.medical-confirm strong { display: inline-flex; align-items: center; gap: 7px; color: #6C4800; }
.metric-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 12px; }
.metric-grid label span { display: block; margin-bottom: 6px; font-size: 13px; color: var(--color-text-regular); }
.metric-grid label span em { display: block; margin-top: 2px; color: #7A5200; font-size: 12px; font-style: normal; }
.chat-footer { padding: 16px 22px 18px; border-top: 1px solid var(--color-border); background: #fff; flex-shrink: 0; }
.composer-actions { display: flex; align-items: center; justify-content: space-between; gap: 14px; margin-top: 12px; }
.media-actions { display: flex; flex-wrap: wrap; gap: 8px; }
.pending-attachments { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; margin-top: 10px; color: var(--color-text-secondary); font-size: 12px; }
.composer-hint { margin: 9px 0 0; color: var(--color-text-muted); font-size: 12px; }

/* 预览弹窗样式 */
.preview-body { min-height: 60vh; }
.preview-iframe { width: 100%; height: 70vh; border: 0; }
.preview-text { white-space: pre-wrap; word-break: break-word; max-height: 70vh; overflow: auto; padding: 12px; background: #f7f9fb; border-radius: 4px; font-family: inherit; }
.preview-download { display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 12px; height: 30vh; color: var(--color-text-secondary); }

/* 溯源标注样式 */
.citations-box {
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px solid var(--color-border);
}
.citations-label {
  font-size: 12px;
  color: var(--color-text-secondary);
  margin-bottom: 6px;
}
.citations-list {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.citation-tag {
  cursor: pointer;
  transition: all 0.2s;
  &:hover {
    background: var(--color-primary-100) !important;
    border-color: var(--color-primary) !important;
  }
}

@media (max-width: 900px) {
  .chat-hall { grid-template-columns: 1fr; }
  .chat-sidebar { display: grid; grid-template-columns: 1fr 1fr; }
  .chat-main { min-height: 720px; }
}

@media (max-width: 640px) {
  .chat-sidebar { grid-template-columns: 1fr; }
  .chat-header, .composer-actions { align-items: stretch; flex-direction: column; }
  .message-bubble { max-width: 88%; }
  .media-actions { display: grid; grid-template-columns: 1fr; }
}
</style>
