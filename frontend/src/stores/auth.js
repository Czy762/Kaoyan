import { defineStore } from 'pinia'
import { authAPI } from '@/api/modules'
import { ref, computed } from 'vue'

export const useAuthStore = defineStore('auth', () => {
  const token = ref(localStorage.getItem('token') || '')
  const user = ref(JSON.parse(localStorage.getItem('user') || 'null'))
  const role = ref(localStorage.getItem('role') || '')

  const isLoggedIn = computed(() => !!token.value)
  const isAdmin = computed(() => role.value === 'admin' || user.value?.role === 'admin')
  const displayName = computed(() => user.value?.display_name || user.value?.username || '用户')

  async function login(credentials) {
    const res = await authAPI.login(credentials)
    token.value = res.access_token
    role.value = credentials.role || res.role || 'user'
    user.value = { id: res.user_id, username: credentials.username, role: role.value, display_name: credentials.username }
    localStorage.setItem('token', res.access_token)
    localStorage.setItem('role', role.value)
    localStorage.setItem('user', JSON.stringify(user.value))
    return res
  }

  async function register(data) {
    const res = await authAPI.register(data)
    token.value = res.access_token
    role.value = 'user'
    user.value = { id: res.user_id, username: data.username, role: 'user', display_name: data.display_name || data.username }
    localStorage.setItem('token', res.access_token)
    localStorage.setItem('role', 'user')
    localStorage.setItem('user', JSON.stringify(user.value))
    return res
  }

  function setUser(token, userInfo, userRole) {
    role.value = userRole
    user.value = userInfo
    localStorage.setItem('token', token)
    localStorage.setItem('role', userRole)
    localStorage.setItem('user', JSON.stringify(userInfo))
    localStorage.setItem('userInfo', JSON.stringify(userInfo))
    localStorage.setItem('isAdmin', userRole === 'admin')
  }

  async function fetchUser() {
    try {
      const res = await authAPI.getMe()
      user.value = res
      role.value = res.role || 'user'
      localStorage.setItem('user', JSON.stringify(res))
      localStorage.setItem('role', role.value)
    } catch {
      logout()
    }
  }

  function logout() {
    token.value = ''
    user.value = null
    role.value = ''
    localStorage.removeItem('token')
    localStorage.removeItem('role')
    localStorage.removeItem('user')
  }

  return { token, user, role, isLoggedIn, isAdmin, displayName, login, register, setUser, fetchUser, logout }
})
