import request from '@/utils/request'

export default {
  getUsers(params) {
    return request.get('/admin/users', { params })
  },
  freezeUser(userId, data) {
    return request.post(`/admin/users/freeze/${userId}`, data)
  },
  resetPassword(userId, data) {
    return request.post(`/admin/users/reset-password/${userId}`, data)
  },
  deleteUser(userId) {
    return request.delete(`/admin/users/${userId}`)
  },
  getProfiles(params) {
    return request.get('/admin/profiles', { params })
  },
  importProfiles(data) {
    return request.post('/admin/profiles/import', data)
  },
  deleteProfile(profileId) {
    return request.delete(`/admin/profiles/${profileId}`)
  },
  getAuditLogs(params) {
    return request.get('/admin/audit-logs', { params })
  },
  getPerformanceMetrics() {
    return request.get('/admin/performance/metrics')
  },
  checkCompliance(planId) {
    return request.get(`/admin/meal-plans/check-compliance/${planId}`)
  },
  getConflictCases() {
    return request.get('/admin/conflict-cases')
  }
}
