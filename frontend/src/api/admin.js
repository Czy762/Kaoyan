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
  // ---------- 忘记密码：重置申请 ----------
  getPasswordResets(params) {
    return request.get('/admin/password-resets', { params })
  },
  issuePasswordResetCode(requestId) {
    return request.post(`/admin/password-resets/${requestId}/issue`)
  },
  rejectPasswordReset(requestId) {
    return request.post(`/admin/password-resets/${requestId}/reject`)
  },
  getPerformanceMetrics() {
    return request.get('/admin/performance/metrics')
  },
  getOverview() {
    return request.get('/admin/overview')
  },
  // ---------- 管理助手（知识库健康 / 预警） ----------
  runKbHealth() {
    return request.post('/admin/kb-health/run')
  },
  getKbAlerts(status = 'open') {
    return request.get('/admin/kb-alerts', { params: { status } })
  },
  ackKbAlert(alertId) {
    return request.post(`/admin/kb-alerts/${alertId}/ack`)
  },
  copilotChat(data) {
    return request.post('/admin/copilot/chat', data)
  }
}
