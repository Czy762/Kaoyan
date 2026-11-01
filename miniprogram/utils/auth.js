// 登录态管理：token 与用户信息统一存 Storage
const TOKEN_KEY = 'kaoyan_token'
const USER_KEY = 'kaoyan_user'

function getToken() {
  return wx.getStorageSync(TOKEN_KEY) || ''
}

function setToken(token) {
  wx.setStorageSync(TOKEN_KEY, token)
}

function clearToken() {
  wx.removeStorageSync(TOKEN_KEY)
  wx.removeStorageSync(USER_KEY)
}

function getUser() {
  return wx.getStorageSync(USER_KEY) || null
}

function setUser(user) {
  wx.setStorageSync(USER_KEY, user)
}

function isLoggedIn() {
  return !!getToken()
}

// 未登录跳转登录页
function redirectToLogin() {
  const pages = getCurrentPages()
  const current = pages.length ? pages[pages.length - 1] : null
  if (!current || current.route !== 'pages/login/login') {
    wx.navigateTo({ url: '/pages/login/login' })
  }
}

module.exports = {
  getToken,
  setToken,
  clearToken,
  getUser,
  setUser,
  isLoggedIn,
  redirectToLogin
}
