export default [
  // 直接访问 /front 时兜底到首页
  { path: '', redirect: '/front/home' },
  { path: 'home', name: '首页', component: () => import('@/views/front/Home.vue') },
  { path: 'chat', name: 'AI问答大厅', component: () => import('@/views/front/ChatHall.vue') },
  { path: 'knowledge', name: '考研知识库', component: () => import('@/views/front/KnowledgeHub.vue') },
  { path: 'study-plan', name: '学习计划', component: () => import('@/views/front/StudyPlan.vue') },
  { path: 'exercise', name: '我的题目本', component: () => import('@/views/front/Exercise.vue') },
  { path: 'wrong-book', redirect: '/front/exercise' },
  { path: 'profile', name: '个人中心', component: () => import('@/views/front/Profile.vue') }
]
