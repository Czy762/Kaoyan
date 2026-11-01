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
  getAuditLogs(params) {
    return request.get('/admin/audit-logs', { params })
  },
  getPerformanceMetrics() {
    return request.get('/admin/performance/metrics')
  },
  getOverview() {
    return request.get('/admin/overview')
  }
}
