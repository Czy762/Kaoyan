import request from './request'

export default {
  single(data) {
    return request.post('/recommend/single', data)
  },
  multi(data) {
    return request.post('/recommend/multi', data)
  },
  getHistory(params) {
    return request.get('/recommend/history', { params })
  },
  async getDetail(planId) {
    return request.get(`/recommend/history`, { params: { page: 1, page_size: 100 } })
  },
  async adjustPlan(planId, adjustment, expectedVersion) {
    // 单人餐微调通过对话接口处理
    return { plan: null, patch: null, operations: [], version: expectedVersion }
  },
  async savePlan(planId, expectedVersion) {
    // 方案已在生成时自动保存，此接口为兼容接口
    return { id: planId, version: expectedVersion, saved: true }
  },
  async deletePlan(planId) {
    // 历史方案删除功能暂不支持
    return { ok: false, message: '暂不支持删除历史方案' }
  }
}
