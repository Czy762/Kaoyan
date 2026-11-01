// 答疑对话页：SSE 流式对话（复用 Web 端 /api/conversations 接口）
const { request, upload } = require('../../utils/request')
const { streamTurn } = require('../../utils/sse')
const auth = require('../../utils/auth')
const util = require('../../utils/util')
const md = require('../../utils/markdown')

Page({
  data: {
    conversationId: '',
    conversationTitle: '',
    messages: [],
    input: '',
    sending: false,
    streaming: false,
    stage: '',
    attachments: [], // 待发送的图片附件 [{id, kind, image_url}]
    scrollInto: '',
    canSend: false,
    quickQuestions: ['考研政治怎么复习？', '英语阅读怎么提分？', '数学高数重点有哪些？', '专业课背诵技巧']
  },

  onLoad(options) {
    if (options && options.id) {
      this.setData({ conversationId: options.id })
      this.loadConversation(options.id)
    } else {
      this.setData({ conversationId: util.createConversationId() })
    }
  },

  onShow() {
    if (!auth.isLoggedIn()) {
      auth.redirectToLogin()
      return
    }
    // 从首页/历史会话跳转时，通过暂存的 conversation id 加载会话
    const pending = wx.getStorageSync('pending_conversation')
    if (pending) {
      wx.removeStorageSync('pending_conversation')
      if (pending !== this.data.conversationId) {
        this.setData({ conversationId: pending })
        this.loadConversation(pending)
      }
    }
  },

  onUnload() {
    if (this._task && this._task.abort) this._task.abort()
  },

  async loadConversation(id) {
    try {
      const data = await request({ url: '/conversations/' + id })
      const messages = (data.messages || []).map((m) => this.decorateMessage(m))
      this.setData({ conversationTitle: data.title || '', messages })
      this.scrollToBottom()
    } catch (err) {
      if (err.statusCode !== 401) util.showError(err, '加载会话失败')
    }
  },

  decorateMessage(m) {
    const content = m.content || ''
    return {
      id: m.id || '',
      role: m.role,
      content: content,
      html: m.role === 'assistant' ? md.render(content) : '',
      citations: (m.citations || []).slice(0, 5).map((c, i) => Object.assign({ key: i }, c)),
      warning: !!m.warning,
      error: false
    }
  },

  onInput(e) {
    const input = e.detail.value
    this.setData({ input, canSend: !!input.trim() && !this.data.sending })
  },

  scrollToBottom() {
    const msgs = this.data.messages
    if (!msgs.length) return
    const last = msgs[msgs.length - 1]
    this.setData({ scrollInto: 'msg-' + last.id })
  },

  // 追加/修改消息
  patchMessage(id, patch) {
    const messages = this.data.messages.map((m) => (m.id === id ? Object.assign({}, m, patch) : m))
    this.setData({ messages })
  },

  newChat() {
    if (this._task && this._task.abort) this._task.abort()
    this.setData({
      conversationId: util.createConversationId(),
      conversationTitle: '',
      messages: [],
      attachments: [],
      streaming: false,
      stage: '',
      sending: false,
      canSend: false
    })
  },

  goHistory() {
    wx.navigateTo({ url: '/pages/history/history' })
  },

  deleteConversation() {
    if (!this.data.conversationId) return
    const id = this.data.conversationId
    wx.showModal({
      title: '删除会话',
      content: '确定删除这个会话吗？',
      success: async (res) => {
        if (!res.confirm) return
        try {
          await request({ url: '/conversations/' + id, method: 'DELETE' })
          this.newChat()
        } catch (err) {
          util.showError(err, '删除失败')
        }
      }
    })
  },

  // 选择并上传图片附件（题目图片等，多模态识别）
  chooseImage() {
    if (this.data.sending) return
    wx.chooseMedia({
      count: 1,
      mediaType: ['image'],
      success: (res) => {
        const file = res.tempFiles && res.tempFiles[0]
        if (!file) return
        wx.showLoading({ title: '上传中', mask: true })
        upload({
          url: '/uploads',
          filePath: file.tempFilePath,
          name: 'file',
          formData: { kind: 'question' }
        }).then((data) => {
          wx.hideLoading()
          const attachments = this.data.attachments.concat([{
            id: data.id,
            kind: data.kind || 'question',
            image_url: data.image_url || file.tempFilePath
          }])
          this.setData({ attachments })
        }).catch((err) => {
          wx.hideLoading()
          util.showError(err, '上传失败')
        })
      }
    })
  },

  removeAttachment(e) {
    const idx = e.currentTarget.dataset.index
    const attachments = this.data.attachments.slice()
    attachments.splice(idx, 1)
    this.setData({ attachments })
  },

  // 快捷提问：填入输入框并直接发送
  quickAsk(e) {
    const q = e.currentTarget.dataset.q
    if (!q || this.data.sending) return
    this.setData({ input: q, canSend: true })
    this.sendMessage()
  },

  sendMessage() {
    const content = (this.data.input || '').trim()
    if (!content || this.data.sending) return

    const conversationId = this.data.conversationId || util.createConversationId()
    const attachments = this.data.attachments.map((a) => ({ id: a.id, kind: a.kind, confirmations: [] }))

    const userMsg = { id: 'u' + Date.now(), role: 'user', content, html: '', citations: [], warning: false, error: false }
    const asstMsg = { id: 'a' + Date.now(), role: 'assistant', content: '', html: '', citations: [], warning: false, error: false }

    this.setData({
      conversationId,
      messages: this.data.messages.concat([userMsg, asstMsg]),
      input: '',
      sending: true,
      streaming: true,
      stage: '请求已提交',
      attachments: [],
      canSend: false
    })
    this.scrollToBottom()

    this._task = streamTurn('/conversations/' + conversationId + '/turns', {
      message: content,
      profile_ids: [],
      knowledge_document_id: '',
      attachments: attachments
    }, {
      onEvent: (type, payload) => this.onStreamEvent(type, payload, asstMsg.id),
      onError: (err) => this.onStreamError(err, asstMsg.id),
      onFinally: () => {
        this.setData({ sending: false, streaming: false, stage: '', canSend: !!(this.data.input || '').trim() })
      }
    })
  },

  onStreamEvent(type, payload, asstId) {
    switch (type) {
      case 'accepted':
        this.setData({ stage: '已接收，正在检索知识库' })
        break
      case 'token':
        if (payload && payload.token) {
          const msg = this.data.messages.find((m) => m.id === asstId)
          const content = (msg ? msg.content : '') + payload.token
          this.patchMessage(asstId, { content, html: md.render(content) })
          this.scrollToBottom()
        }
        break
      case 'clarification':
        this.pushAssistantMessage(payload && payload.message ? payload.message : '需要你补充一下问题信息')
        break
      case 'warning':
        this.pushAssistantMessage(eventText(payload), true)
        break
      case 'memory_candidate':
        // 与 Web 端一致：提示已记忆备考信息
        wx.showToast({ title: '已记录这条备考信息', icon: 'none' })
        break
      case 'completed':
        if (payload && payload.message) {
          const content = payload.message.content || ''
          const citations = (payload.citations || []).slice(0, 5).map((c, i) => Object.assign({ key: i }, c))
          this.patchMessage(asstId, {
            content,
            html: md.render(content),
            citations,
            error: false
          })
          if (!this.data.conversationTitle) {
            this.setData({ conversationTitle: (payload.message.title || content.slice(0, 20)) })
          }
          this.scrollToBottom()
        }
        break
      case 'error':
        this.patchMessage(asstId, {
          content: '抱歉，处理失败：' + ((payload && payload.message) || '未知错误'),
          html: '',
          error: true
        })
        break
    }
  },

  pushAssistantMessage(content, warning) {
    const msg = { id: 'a' + Date.now() + Math.random().toString(36).slice(2, 6), role: 'assistant', content: content, html: md.render(content), citations: [], warning: !!warning, error: false }
    this.setData({ messages: this.data.messages.concat([msg]) })
    this.scrollToBottom()
  },

  onStreamError(err, asstId) {
    if (err && err.aborted) return
    const msg = (err && err.detail) || '网络错误，请稍后重试'
    this.patchMessage(asstId, { content: '抱歉，本次请求失败：' + msg, html: '', error: true })
    this.scrollToBottom()
  }
})

function eventText(payload) {
  if (!payload) return ''
  if (payload.content) return payload.content
  if (payload.message) return payload.message
  return JSON.stringify(payload)
}
