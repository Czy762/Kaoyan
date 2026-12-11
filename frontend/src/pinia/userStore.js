import { defineStore } from 'pinia'
import { ref, computed } from 'vue'

export const useUserStore = defineStore('user', () => {
  // 从localStorage恢复状态
  const savedToken = localStorage.getItem('token')
  const savedUserInfo = localStorage.getItem('userInfo')
  const savedIsAdmin = localStorage.getItem('isAdmin')
  
  const token = ref(savedToken || '')
  const userInfo = ref(savedUserInfo ? JSON.parse(savedUserInfo) : {})
  const isAdmin = ref(savedIsAdmin === 'true')

  function setUser(newToken, info, adminFlag) {
    token.value = newToken
    userInfo.value = info
    isAdmin.value = adminFlag
    // 同步到localStorage
    localStorage.setItem('token', newToken)
    localStorage.setItem('userInfo', JSON.stringify(info))
    localStorage.setItem('isAdmin', adminFlag)
  }

  function logout() {
    token.value = ''
    userInfo.value = {}
    isAdmin.value = false
    // 清除localStorage
    localStorage.removeItem('token')
    localStorage.removeItem('userInfo')
    localStorage.removeItem('isAdmin')
    // authStore 也写 role/user 两个键，一并清掉，避免退出后残留管理员身份
    localStorage.removeItem('role')
    localStorage.removeItem('user')
  }

  // 计算属性：是否已登录
  const isLoggedIn = computed(() => !!token.value)

  // 计算属性：用户名显示
  const displayName = computed(() => {
    return userInfo.value?.display_name || userInfo.value?.username || '用户'
  })

  return {
    token,
    userInfo,
    isAdmin,
    isLoggedIn,
    displayName,
    setUser,
    logout
  }
})
