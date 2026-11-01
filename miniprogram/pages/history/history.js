// 历史会话列表
const { request } = require('../../utils/request')
const auth = require('../../utils/auth')
const util = require('../../utils/util')

Page({
  data: {
    conversations: [],
    loading: true,
    page: 1,
    hasMore: true
  },

  onShow() {
    if (!auth.isLoggedIn()) {
      auth.redirectToLogin()
      return
    }
    this.setData({ conversations: [], page: 1, hasMore: true, loading: true })
    this.load()
  },

  onReachBottom() {
    if (this.data.hasMore && !this.data.loading) {
      this.setData({ page: this.data.page + 1 })
      this.load()
    }
  },

  async load() {
    const page = this.data.page
    try {
      const data = await request({
        url: '/conversations',
        data: { page, page_size: 20 }
      })
      const items = (data.items || []).map((c) => ({
        id: c.id,
        title: c.title || '未命名会话',
        updated_at: util.formatTime(c.updated_at),
        message_count: (c.messages || []).length
      }))
      const conversations = page === 1 ? items : this.data.conversations.concat(items)
      this.setData({
        conversations,
        hasMore: conversations.length < (data.total || 0),
        loading: false
      })
    } catch (err) {
      this.setData({ loading: false })
      if (err.statusCode !== 401) util.showError(err, '加载失败')
    }
  },

  open(e) {
    const id = e.currentTarget.dataset.id
    wx.setStorageSync('pending_conversation', id)
    wx.switchTab({ url: '/pages/chat/chat' })
  },

  remove(e) {
    const id = e.currentTarget.dataset.id
    wx.showModal({
      title: '删除会话',
      content: '确定删除这个会话吗？',
      success: async (res) => {
        if (!res.confirm) return
        try {
          await request({ url: '/conversations/' + id, method: 'DELETE' })
          const conversations = this.data.conversations.filter((c) => c.id !== id)
          this.setData({ conversations })
          wx.showToast({ title: '已删除', icon: 'success' })
        } catch (err) {
          util.showError(err, '删除失败')
        }
      }
    })
  }
})
