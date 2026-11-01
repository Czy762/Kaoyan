import request from './request'

export default {
  list(params) {
    return request.get('/memory', { params })
  },
  confirm(id) {
    return request.post(`/memory/${id}/confirm`)
  },
  reject(id) {
    return request.post(`/memory/${id}/reject`)
  },
  remove(id) {
    return request.delete(`/memory/${id}`)
  }
}
