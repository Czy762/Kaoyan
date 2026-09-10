export default [
  { path: 'dashboard', name: '数据仪表盘', component: () => import('@/views/admin/Dashboard.vue') },
  { path: 'user-manage', name: '用户管理', component: () => import('@/views/admin/UserManage.vue') },
  { path: 'archive-manage', name: '档案全局管理', component: () => import('@/views/admin/ArchiveManage.vue') },
  { path: 'dish-manage', name: '菜谱知识库', component: () => import('@/views/admin/DishManage.vue') },
  { path: 'knowledge-hub', name: '膳食知识库', component: () => import('@/views/admin/KnowledgeHub.vue') },
  { path: 'diet-check', name: '膳食合规抽检', component: () => import('@/views/admin/DietCheck.vue') },
  { path: 'param-config', name: '系统参数配置', component: () => import('@/views/admin/ParamConfig.vue') },
  { path: 'performance', name: '性能监控', component: () => import('@/views/admin/PerformanceMonitor.vue') },
  { path: 'log-audit', name: '日志审计', component: () => import('@/views/admin/LogAudit.vue') }
]
