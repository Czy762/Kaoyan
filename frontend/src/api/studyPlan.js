import request from './request'

export default {
  generate(data) {
    return request.post('/study-plans/generate', data)
  },
  save(data) {
    return request.post('/study-plans', data)
  },
  list(params) {
    return request.get('/study-plans', { params })
  },
  get(id) {
    return request.get(`/study-plans/${id}`)
  },
  update(id, data) {
    return request.put(`/study-plans/${id}`, data)
  },
  remove(id) {
    return request.delete(`/study-plans/${id}`)
  }
}
