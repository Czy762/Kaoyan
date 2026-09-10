import request from '@/utils/request'

export default {
  getList(params) {
    return request.get('/recipes', { params })
  },
  getDetail(id) {
    return request.get(`/recipes/${id}`)
  },
  create(data) {
    return request.post('/recipes', data)
  },
  update(id, data) {
    return request.put(`/recipes/${id}`, data)
  },
  delete(id) {
    return request.delete(`/recipes/${id}`)
  },
  toggleActive(id) {
    return request.post(`/recipes/toggle-active/${id}`)
  },
  import(file) {
    const formData = new FormData()
    formData.append('file', file)
    return request.post('/recipes/import', formData, {
      headers: { 'Content-Type': 'multipart/form-data' }
    })
  },
  export() {
    return request.get('/recipes/export')
  },
  getStats() {
    return request.get('/recipes/stats')
  },
  getBlacklist() {
    return request.get('/recipes/blacklist')
  },
  saveBlacklist(data) {
    return request.post('/recipes/blacklist', data)
  }
}
