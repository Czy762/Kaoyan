import request from './request'

export default {
  list() {
    return request.get('/profiles')
  },
  create(data) {
    return request.post('/profiles', data)
  },
  update(id, data) {
    return request.put(`/profiles/${id}`, data)
  },
  remove(id) {
    return request.delete(`/profiles/${id}`)
  }
}
