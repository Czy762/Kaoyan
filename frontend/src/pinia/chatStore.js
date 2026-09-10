import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import chatApi from '@/api/chat'

const STORAGE_KEY = 'diet-agent-conversations-v1'

function loadCachedSessions() {
  try {
    return JSON.parse(localStorage.getItem(STORAGE_KEY) || '{}')
  } catch {
    return {}
  }
}

export const useChatStore = defineStore('chat', () => {
  const currentSession = ref(null)
  const sessions = ref(loadCachedSessions())
  const remoteSessions = ref([])
  const isStreaming = ref(false)
  const streamStage = ref('')
  const activeController = ref(null)

  const messages = computed(() => sessions.value[currentSession.value]?.messages || [])

  function persist() {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(sessions.value))
  }

  function ensureSession(id, values = {}) {
    if (!sessions.value[id]) {
      sessions.value[id] = {
        id,
        title: values.title || '新会话',
        profile_id: values.profile_id || '',
        created_at: values.created_at || new Date().toISOString(),
        updated_at: values.updated_at || new Date().toISOString(),
        messages: []
      }
      persist()
    }
    return sessions.value[id]
  }

  function setSession(session) {
    const id = typeof session === 'string' ? session : session.id
    currentSession.value = id
    ensureSession(id, typeof session === 'string' ? {} : session)
  }

  function addMessage(message, sessionId = currentSession.value) {
    if (!sessionId) return
    const session = ensureSession(sessionId)
    session.messages.push({ id: message.id || crypto.randomUUID(), created_at: new Date().toISOString(), ...message })
    session.updated_at = new Date().toISOString()
    if (session.title === '新会话' && message.role === 'user') session.title = message.content.slice(0, 22)
    persist()
  }

  function appendAssistantToken(token, sessionId = currentSession.value) {
    if (!token || !sessionId) return
    const session = ensureSession(sessionId)
    let last = session.messages[session.messages.length - 1]
    if (!last || last.role !== 'assistant' || !last.streaming) {
      addMessage({ role: 'assistant', content: '', streaming: true }, sessionId)
      last = session.messages[session.messages.length - 1]
    }
    last.content += token
    session.updated_at = new Date().toISOString()
    persist()
  }

  function finishAssistant(payload = {}, sessionId = currentSession.value) {
    if (!sessionId) return
    const session = ensureSession(sessionId)
    let last = session.messages[session.messages.length - 1]
    if (!last || last.role !== 'assistant' || !last.streaming) {
      addMessage({ role: 'assistant', content: payload.content || payload.message || payload.answer || '请求已完成，服务暂未返回文本内容。' }, sessionId)
      last = session.messages[session.messages.length - 1]
    }
    if (!last.content) last.content = payload.content || payload.message || payload.answer || ''
    last.streaming = false
    last.citations = payload.citations || last.citations || []
    session.updated_at = new Date().toISOString()
    persist()
  }

  function replaceMessages(items, sessionId = currentSession.value) {
    if (!sessionId) return
    const session = ensureSession(sessionId)
    session.messages = Array.isArray(items) ? items : []
    persist()
  }

  function clearMessages(sessionId = currentSession.value) {
    if (!sessionId) return
    ensureSession(sessionId).messages = []
    persist()
  }

  // 仅删除本地会话（前端已单独调后端接口时使用，避免重复调用）
  function removeSessionLocal(sessionId) {
    delete sessions.value[sessionId]
    if (currentSession.value === sessionId) currentSession.value = null
    persist()
  }

  // 删除本地 + 同步后端（供其他地方直接调用时使用）
  async function removeSession(sessionId) {
    removeSessionLocal(sessionId)
    try {
      await chatApi.deleteConversation(sessionId)
    } catch (error) {
      console.error('删除会话失败:', error)
    }
  }

  async function loadHistory() {
    try {
      const response = await chatApi.listConversations({ page: 1, page_size: 50 })
      remoteSessions.value = response.items || response || []
      remoteSessions.value.forEach(item => ensureSession(item.id, item))
    } catch (error) {
      if (error.response?.status !== 404) throw error
    }
  }

  async function loadSession(sessionId) {
    setSession(sessionId)
    try {
      const response = await chatApi.getConversation(sessionId)
      replaceMessages(response.messages || response.turns || [], sessionId)
      return response
    } catch (error) {
      if (error.response?.status !== 404) throw error
      return sessions.value[sessionId]
    }
  }

  function cancelStream() {
    activeController.value?.abort()
    activeController.value = null
    isStreaming.value = false
    streamStage.value = ''
  }

  return {
    currentSession,
    sessions,
    remoteSessions,
    messages,
    isStreaming,
    streamStage,
    activeController,
    ensureSession,
    setSession,
    addMessage,
    appendAssistantToken,
    finishAssistant,
    replaceMessages,
    clearMessages,
    removeSession,
    removeSessionLocal,
    loadHistory,
    loadSession,
    cancelStream
  }
})
