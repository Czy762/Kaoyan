export default [
  // 直接访问 /admin 时兜底到仪表盘，否则父级只有一个空 router-view，页面会白屏
  { path: '', redirect: '/admin/dashboard' },
  { path: 'dashboard', name: '数据仪表盘', component: () => import('@/views/admin/Dashboard.vue') },
  { path: 'user-manage', name: '用户管理', component: () => import('@/views/admin/UserManage.vue') },
  { path: 'knowledge-hub', name: '考研知识库管理', component: () => import('@/views/admin/KnowledgeHub.vue') },
  { path: 'performance', name: '性能监控', component: () => import('@/views/admin/PerformanceMonitor.vue') },
  { path: 'log-audit', name: '日志审计', component: () => import('@/views/admin/LogAudit.vue') }
]
