import request from './request'

const upload = (path, file, fields = {}, onUploadProgress) => {
  const form = new FormData()
  form.append('file', file)
  Object.entries(fields).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '') form.append(key, String(value))
  })
  return request.post(path, form, {
    headers: { 'Content-Type': 'multipart/form-data' },
    onUploadProgress
  })
}

export default {
  list(params) {
    return request.get('/wrong-book', { params })
  },
  create(data) {
    return request.post('/wrong-book', data)
  },
  update(id, data) {
    return request.put(`/wrong-book/${id}`, data)
  },
  remove(id) {
    return request.delete(`/wrong-book/${id}`)
  },
  analyze(id) {
    return request.post(`/wrong-book/${id}/analyze`)
  },
  recognize(file, onUploadProgress) {
    return upload('/wrong-book/recognize', file, {}, onUploadProgress)
  },
  grade(data) {
    return request.post('/wrong-book/grade', data)
  }
}
