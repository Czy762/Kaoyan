import { createRouter, createWebHistory } from 'vue-router'
import { useUserStore } from '@/pinia/userStore'
import frontRoutes from './frontRoutes'
import adminRoutes from './adminRoutes'

// 路由守卫：权限校验
const requireAuth = (to, from, next) => {
  const userStore = useUserStore()
  
  if (!userStore.token) {
    // 未登录，跳转到登录页
    next('/login')
  } else if (to.meta.isAdmin && !userStore.isAdmin) {
    // 访问管理后台但非管理员，跳转到首页
    next('/front/home')
  } else {
    // 已登录且有权限，放行
    next()
  }
}

const routes = [
  {
    path: '/',
    redirect: '/front/home'
  },
  {
    path: '/login',
    component: () => import('@/views/login/Login.vue'),
    meta: { requiresAuth: false }
  },
  {
    path: '/front',
    component: () => import('@/components/FrontLayout.vue'),
    children: frontRoutes,
    beforeEnter: requireAuth
  },
  {
    path: '/admin',
    component: () => import('@/components/AdminLayout.vue'),
    meta: { isAdmin: true },
    children: adminRoutes,
    beforeEnter: requireAuth
  }
]

const router = createRouter({
  history: createWebHistory(),
  routes
})

// 全局前置守卫
router.beforeEach((to, from, next) => {
  const userStore = useUserStore()

  // 已登录访问登录页 → 回到对应首页
  if (to.path === '/login') {
    if (userStore.isLoggedIn) {
      return next(userStore.isAdmin ? '/admin/dashboard' : '/front/home')
    }
    return next()
  }

  // 页面刷新后 pinia 可能尚未恢复，兜底读 localStorage
  const token = userStore.token || localStorage.getItem('token')
  if (!token) {
    return next({ path: '/login', query: { redirect: to.fullPath } })
  }

  // 非管理员不允许进入后台路由
  if (to.path.startsWith('/admin') && !userStore.isAdmin) {
    return next('/front/home')
  }

  next()
})

export default router
