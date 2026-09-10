export default [
  { path: 'home', name: '首页', component: () => import('@/views/front/Home.vue') },
  { path: 'archive', name: '我的健康档案', component: () => import('@/views/front/Archive.vue') },
  { path: 'single-diet', name: '单人餐规划', component: () => import('@/views/front/SingleDiet.vue') },
  { path: 'period-plan', name: '周期计划', component: () => import('@/views/front/PeriodPlan.vue') },
  { path: 'banquet', name: '多人宴席规划', component: () => import('@/views/front/BanquetDiet.vue') },
  { path: 'chat', name: 'AI对话大厅', component: () => import('@/views/front/ChatHall.vue') },
  { path: 'knowledge', name: '营养指南', component: () => import('@/views/front/KnowledgeHub.vue') },
  { path: 'dish-list', name: '菜谱大全', component: () => import('@/views/front/DishList.vue') },
  { path: 'recipes/:recipe_id', name: 'recipe-detail', component: () => import('@/views/front/DishDetail.vue') },
  { path: 'dish-detail/:recipe_id', redirect: to => ({ name: 'recipe-detail', params: { recipe_id: to.params.recipe_id } }) },
  { path: 'history', name: '历史方案', component: () => import('@/views/front/HistoryPlan.vue') },
  { path: 'profile', name: '个人中心', component: () => import('@/views/front/Profile.vue') }
]
