import request from './request'

export default {
  getList(params) {
    return request.get('/profiles', { params })
  },
  getDetail(id) {
    return request.get(`/profiles/${id}`)
  },
  create(data) {
    return request.post('/profiles', data)
  },
  update(id, data) {
    return request.put(`/profiles/${id}`, data)
  },
  delete(id) {
    return request.delete(`/profiles/${id}`)
  }
}
