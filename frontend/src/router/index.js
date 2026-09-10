import { createRouter, createWebHistory } from 'vue-router'
import { useUserStore } from '@/pinia/userStore'
import frontRoutes from './frontRoutes'
import adminRoutes from './adminRoutes'
import Login from '@/views/login/Login.vue'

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
    component: Login,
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
  
  // 如果访问登录页且已登录，跳转到对应首页
  if (to.path === '/login' && userStore.isLoggedIn) {
    if (userStore.isAdmin) {
      next('/admin/dashboard')
    } else {
      next('/front/home')
    }
  } else {
    next()
  }
})

export default router
