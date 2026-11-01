// 登录页：微信一键登录 + 账号密码登录/注册
const { request } = require('../../utils/request')
const auth = require('../../utils/auth')
const util = require('../../utils/util')

Page({
  data: {
    mode: 'wechat', // wechat | account
    formMode: 'login', // login | register
    username: '',
    password: '',
    displayName: '',
    submitting: false,
    focusedField: ''
  },

  onLoad() {
    if (auth.isLoggedIn()) {
      wx.switchTab({ url: '/pages/home/home' })
    }
  },

  switchMode(e) {
    this.setData({ mode: e.currentTarget.dataset.mode })
  },

  switchForm(e) {
    this.setData({ formMode: e.currentTarget.dataset.mode })
  },

  onInput(e) {
    this.setData({ [e.currentTarget.dataset.field]: e.detail.value })
  },

  onFocus(e) {
    this.setData({ focusedField: e.currentTarget.dataset.field })
  },

  onBlur() {
    this.setData({ focusedField: '' })
  },

  // 微信一键登录
  wechatLogin() {
    if (this.data.submitting) return
    this.setData({ submitting: true })
    wx.showLoading({ title: '微信登录中', mask: true })
    wx.login({
      success: (res) => {
        if (!res.code) {
          wx.hideLoading()
          this.setData({ submitting: false })
          util.showError(null, '微信登录失败，未获取到 code')
          return
        }
        this.doWechatLogin(res.code)
      },
      fail: () => {
        wx.hideLoading()
        this.setData({ submitting: false })
        util.showError(null, '微信登录失败，请重试')
      }
    })
  },

  async doWechatLogin(code) {
    try {
      const data = await request({
        url: '/auth/wechat-login',
        method: 'POST',
        data: { code }
      })
      auth.setToken(data.access_token)
      auth.setUser({ user_id: data.user_id, role: data.role, display_name: data.display_name || '微信用户' })
      wx.hideLoading()
      wx.switchTab({ url: '/pages/home/home' })
    } catch (err) {
      wx.hideLoading()
      this.setData({ submitting: false })
      util.showError(err, '微信登录失败')
    }
  },

  async submitAccount() {
    if (this.data.submitting) return
    const { formMode, username, password, displayName } = this.data
    if (!username || !password) {
      util.showError(null, '请输入用户名和密码')
      return
    }
    this.setData({ submitting: true })
    wx.showLoading({ title: '提交中', mask: true })
    try {
      const data = await request({
        url: formMode === 'login' ? '/auth/login' : '/auth/register',
        method: 'POST',
        data: formMode === 'login'
          ? { username, password }
          : { username, password, display_name: displayName }
      })
      auth.setToken(data.access_token)
      auth.setUser({ user_id: data.user_id, role: data.role, display_name: data.display_name || username })
      wx.hideLoading()
      wx.switchTab({ url: '/pages/home/home' })
    } catch (err) {
      wx.hideLoading()
      this.setData({ submitting: false })
      util.showError(err, '登录失败')
    }
  }
})
