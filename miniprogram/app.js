const auth = require('./utils/auth')

App({
  globalData: {
    userInfo: null
  },

  onLaunch() {
    // 恢复登录态
    this.globalData.userInfo = auth.getUser()
  }
})
