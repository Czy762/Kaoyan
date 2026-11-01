// 我的：用户信息 / 功能入口 / 修改密码 / 退出登录
const { request } = require('../../utils/request')
const auth = require('../../utils/auth')
const util = require('../../utils/util')

Page({
  data: {
    user: null,
    avatarChar: '学',
    showPwd: false,
    oldPassword: '',
    newPassword: '',
    submitting: false
  },

  onShow() {
    if (!auth.isLoggedIn()) {
      wx.reLaunch({ url: '/pages/login/login' })
      return
    }
    const user = auth.getUser() || {}
    this.setData({ user, avatarChar: (user.display_name || '学')[0] || '学' })
    this.refreshMe()
  },

  async refreshMe() {
    try {
      const me = await request({ url: '/auth/me' })
      const user = Object.assign({}, this.data.user, {
        display_name: me.display_name,
        username: me.username,
        role: me.role
      })
      auth.setUser(user)
      this.setData({ user, avatarChar: (me.display_name || '学')[0] || '学' })
    } catch (err) { /* 401 时 request 已处理跳转 */ }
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

  goHistory() {
    wx.navigateTo({ url: '/pages/history/history' })
  },

  openPwd() {
    this.setData({ showPwd: true, oldPassword: '', newPassword: '' })
  },

  closePwd() {
    this.setData({ showPwd: false })
  },

  onPwdInput(e) {
    this.setData({ [e.currentTarget.dataset.field]: e.detail.value })
  },

  async submitPwd() {
    if (this.data.submitting) return
    const { oldPassword, newPassword } = this.data
    if (!oldPassword || !newPassword) {
      util.showError(null, '请填写完整')
      return
    }
    this.setData({ submitting: true })
    wx.showLoading({ title: '提交中', mask: true })
    try {
      await request({
        url: '/auth/change-password',
        method: 'POST',
        data: { old_password: oldPassword, new_password: newPassword }
      })
      wx.hideLoading()
      this.setData({ showPwd: false, submitting: false })
      wx.showToast({ title: '修改成功', icon: 'success' })
    } catch (err) {
      wx.hideLoading()
      this.setData({ submitting: false })
      util.showError(err, '修改失败')
    }
  },

  logout() {
    wx.showModal({
      title: '退出登录',
      content: '确定退出当前账号吗？',
      success: async (res) => {
        if (!res.confirm) return
        try {
          await request({ url: '/auth/logout', method: 'POST' })
        } catch (err) { /* 忽略登出接口错误，本地照常清理 */ }
        auth.clearToken()
        wx.reLaunch({ url: '/pages/login/login' })
      }
    })
  },

  about() {
    wx.showModal({
      title: '考研智学助手',
      content: '基于 RAG 与多智能体的考研学习助手 v2.0\nWeb 端与微信小程序端数据互通。',
      showCancel: false
    })
  }
})
