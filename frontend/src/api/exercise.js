import request from './request'

export default {
  generate(data) {
    return request.post('/exercises/generate', data)
  },
  grade(data) {
    return request.post('/exercises/grade', data)
  },
  // AI 智能出题（RAG QuizAgent，答案不下发、判分在服务端）
  quizGenerate(data) {
    return request.post('/quiz/generate', data)
  },
  quizGrade(data) {
    return request.post('/quiz/grade', data)
  }
}
