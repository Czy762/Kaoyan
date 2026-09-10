import { useUserStore } from '@/pinia/userStore'

export function requireAuth(to, from, next) {
  const userStore = useUserStore()
  if (!userStore.token) {
    next('/login')
  } else if (to.meta.isAdmin && !userStore.isAdmin) {
    next('/front/home')
  } else {
    next()
  }
}

export function isAdmin() {
  const userStore = useUserStore()
  return userStore.isAdmin
}
