import request from './request'

export default {
  generate(data) {
    return request.post('/exercises/generate', data)
  },
  grade(data) {
    return request.post('/exercises/grade', data)
  }
}
