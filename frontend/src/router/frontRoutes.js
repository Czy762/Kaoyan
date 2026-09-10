export default [
  { path: 'home', name: '首页', component: () => import('@/views/front/Home.vue') },
  { path: 'chat', name: 'AI问答大厅', component: () => import('@/views/front/ChatHall.vue') },
  { path: 'knowledge', name: '考研知识库', component: () => import('@/views/front/KnowledgeHub.vue') },
  { path: 'study-plan', name: '学习计划', component: () => import('@/views/front/StudyPlan.vue') },
  { path: 'exercise', name: '真题刷题', component: () => import('@/views/front/Exercise.vue') },
  { path: 'wrong-book', name: '错题本', component: () => import('@/views/front/WrongBook.vue') },
  { path: 'profile', name: '个人中心', component: () => import('@/views/front/Profile.vue') }
]
