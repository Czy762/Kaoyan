import request from '@/utils/request'

export default {
  getMetrics() {
    return request.get('/admin/performance/metrics')
  },
  getLogs(params) {
    return request.get('/admin/audit-logs', { params })
  }
}
