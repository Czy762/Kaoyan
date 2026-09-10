import request from './request'

export const authAPI = {
  login: (data) => request.post('/auth/login', data),
  register: (data) => request.post('/auth/register', data),
  getMe: () => request.get('/auth/me'),
  changePassword: (data) => request.post('/auth/change-password', data),
  logout: () => request.post('/auth/logout'),
}

export const profileAPI = {
  list: (params) => request.get('/profiles', { params }),
  get: (id) => request.get(`/profiles/${id}`),
  create: (data) => request.post('/profiles', data),
  update: (id, data) => request.put(`/profiles/${id}`, data),
  remove: (id) => request.delete(`/profiles/${id}`),
}

export const recipeAPI = {
  list: (params) => request.get('/recipes', { params }),
  get: (id) => request.get(`/recipes/${id}`),
  create: (data) => request.post('/recipes', data),
  update: (id, data) => request.put(`/recipes/${id}`, data),
  remove: (id) => request.delete(`/recipes/${id}`),
  toggleActive: (id) => request.post(`/recipes/toggle-active/${id}`),
  import: (file) => {
    const form = new FormData()
    form.append('file', file)
    return request.post('/recipes/import', form, { headers: { 'Content-Type': 'multipart/form-data' } })
  },
  export: () => request.get('/recipes/export'),
  stats: () => request.get('/recipes/stats'),
  getBlacklist: () => request.get('/recipes/blacklist'),
  saveBlacklist: (data) => request.post('/recipes/blacklist', data),
}

export const recommendAPI = {
  single: (data) => request.post('/recommend/single', data),
  multi: (data) => request.post('/recommend/multi', data),
  dialogStream: (data) => fetch('/api/recommend/dialog/stream', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data),
  }),
  dialogRespond: (data) => request.post('/recommend/dialog/respond', data),
  history: (params) => request.get('/meals/history', { params }),
  stats: () => request.get('/meals/stats'),
}

export const adminAPI = {
  listUsers: (params) => request.get('/admin/users', { params }),
  freezeUser: (uid, data) => request.post(`/admin/users/freeze/${uid}`, data),
  resetPassword: (uid, data) => request.post(`/admin/users/reset-password/${uid}`, data),
  deleteUser: (uid) => request.delete(`/admin/users/${uid}`),
  listProfiles: (params) => request.get('/admin/profiles', { params }),
  importProfiles: (data) => request.post('/admin/profiles/import', data),
  deleteProfile: (id) => request.delete(`/admin/profiles/${id}`),
  auditLogs: (params) => request.get('/admin/audit-logs', { params }),
  performanceMetrics: () => request.get('/admin/performance/metrics'),
  complianceCheck: (planId) => request.get(`/admin/meal-plans/check-compliance/${planId}`),
  conflictCases: () => request.get('/admin/conflict-cases'),
}

export const evalAPI = {
  importProfiles: (data) => request.post('/eval/profiles/import', data),
  singleRecommend: (data) => request.post('/eval/recommend/single', data),
  multiRecommend: (data) => request.post('/eval/recommend/multi', data),
  dialogRespond: (data) => request.post('/eval/dialog/respond', data),
  checkCompliance: (data) => request.post('/eval/check-compliance', data),
  health: () => request.get('/eval/health'),
}
