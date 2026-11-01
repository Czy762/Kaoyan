// 首页：欢迎语 + 功能入口 + 最近会话（与 Web 端数据互通）
const { request } = require('../../utils/request')
const auth = require('../../utils/auth')
const util = require('../../utils/util')

Page({
  data: {
    user: null,
    avatarChar: '学',
    conversations: [],
    loading: true,
    stats: { convs: 0, wrong: 0, plans: 0 },
    countdown: { days: 0, date: '2026年12月19日', label: '2027考研初试' }
  },

  onShow() {
    if (!auth.isLoggedIn()) {
      wx.reLaunch({ url: '/pages/login/login' })
      return
    }
    const user = auth.getUser()
    this.setData({ user })
    this.loadData()
  },

  onPullDownRefresh() {
    this.loadData().then(() => wx.stopPullDownRefresh())
  },

  async loadData() {
    try {
      const [me, convs, wrong, plans] = await Promise.all([
        request({ url: '/auth/me' }),
        request({ url: '/conversations', data: { page: 1, page_size: 5 } }),
        request({ url: '/wrong-book', data: { page: 1, page_size: 1 } }),
        request({ url: '/study-plans', data: { page: 1, page_size: 1 } })
      ])
      const display = me.display_name || (this.data.user && this.data.user.display_name) || '同学'
      const user = Object.assign({}, this.data.user, { display_name: display, username: me.username })
      auth.setUser(user)
      const conversations = (convs.items || []).map((c) => ({
        id: c.id,
        title: c.title || '未命名会话',
        updated_at: util.formatTime(c.updated_at),
        message_count: (c.messages || []).length
      }))
      const stats = {
        convs: convs.total || conversations.length,
        wrong: wrong.total || (wrong.items || []).length,
        plans: plans.total || (plans.items || []).length
      }
      this.setData({ user, avatarChar: display[0] || '学', conversations, stats, countdown: this.computeCountdown(), loading: false })
    } catch (err) {
      this.setData({ loading: false })
      if (err.statusCode !== 401) util.showError(err, '加载失败')
    }
  },

  // 考研初试倒计时（12月倒数第二个周末，按 2027 考研=2026-12-19 计算）
  computeCountdown() {
    const target = new Date(2026, 11, 19)
    const now = new Date()
    const today = new Date(now.getFullYear(), now.getMonth(), now.getDate())
    const days = Math.max(0, Math.round((target - today) / 86400000))
    return { days: days, date: '2026年12月19日', label: '2027考研初试' }
  },

  goChat() {
    wx.switchTab({ url: '/pages/chat/chat' })
  },

  goExercise() {
    wx.switchTab({ url: '/pages/exercise/exercise' })
  },

  goWrongBook() {
    wx.navigateTo({ url: '/pages/wrongbook/wrongbook' })
  },

  goStudyPlan() {
    wx.navigateTo({ url: '/pages/studyplan/studyplan' })
  },

  goKnowledge() {
    wx.navigateTo({ url: '/pages/knowledge/knowledge' })
  },

  goProfile() {
    wx.switchTab({ url: '/pages/profile/profile' })
  },

  goHistory() {
    wx.navigateTo({ url: '/pages/history/history' })
  },

  openConversation(e) {
    const id = e.currentTarget.dataset.id
    wx.setStorageSync('pending_conversation', id)
    wx.switchTab({ url: '/pages/chat/chat' })
  }
})
