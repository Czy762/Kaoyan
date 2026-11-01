// 在线练习：按科目抽题 -> 作答 -> 评分（答错可一键加入错题本）
const { request } = require('../../utils/request')
const auth = require('../../utils/auth')
const util = require('../../utils/util')

const SUBJECTS = ['数学', '英语', '政治', '专业课']

Page({
  data: {
    subjects: SUBJECTS,
    subjectIndex: 0,
    countOptions: [5, 10, 15],
    countIndex: 0,
    questions: [],
    answers: {},
    graded: false,
    result: null,
    loading: false,
    grading: false
  },

  onShow() {
    if (!auth.isLoggedIn()) auth.redirectToLogin()
  },

  onSubjectChange(e) {
    this.setData({ subjectIndex: Number(e.detail.value) })
  },

  onCountChange(e) {
    this.setData({ countIndex: Number(e.detail.value) })
  },

  async generate() {
    if (this.data.loading) return
    this.setData({ loading: true, graded: false, result: null })
    wx.showLoading({ title: '出题中', mask: true })
    try {
      const subject = SUBJECTS[this.data.subjectIndex]
      const count = this.data.countOptions[this.data.countIndex]
      const data = await request({
        url: '/exercises/generate',
        method: 'POST',
        data: { subject, count }
      })
      const questions = (data.questions || []).map((q) => ({
        question_id: q.question_id,
        subject: q.subject,
        question_type: q.question_type,
        stem: q.stem,
        options: q.options || {},
        optionsList: Object.keys(q.options || {}).map((k) => ({ key: k, value: q.options[k] })),
        knowledge_points: q.knowledge_points || [],
        difficulty: q.difficulty || ''
      }))
      this.setData({ questions, answers: {}, loading: false })
      wx.hideLoading()
    } catch (err) {
      wx.hideLoading()
      this.setData({ loading: false })
      util.showError(err, '出题失败')
    }
  },

  onOptionChange(e) {
    const qid = e.currentTarget.dataset.qid
    this.setData({ ['answers.' + qid]: e.detail.value })
  },

  onAnswerInput(e) {
    const qid = e.currentTarget.dataset.qid
    this.setData({ ['answers.' + qid]: e.detail.value })
  },

  async grade() {
    const { questions, answers } = this.data
    if (!questions.length || this.data.grading) return
    const list = questions.map((q) => ({
      question_id: q.question_id,
      answer: answers[q.question_id] || ''
    }))
    this.setData({ grading: true })
    wx.showLoading({ title: '评分中', mask: true })
    try {
      const data = await request({ url: '/exercises/grade', method: 'POST', data: { answers: list } })
      const byId = {}
      ;(data.results || []).forEach((r) => { byId[r.question_id] = r })
      const questions2 = questions.map((q) => {
        const r = byId[q.question_id] || {}
        return Object.assign({}, q, {
          user_answer: answers[q.question_id] || '',
          correct: !!r.correct,
          correct_answer: r.answer || r.correct_answer || '',
          analysis: r.analysis || ''
        })
      })
      this.setData({
        questions: questions2,
        graded: true,
        result: data,
        grading: false
      })
      wx.hideLoading()
    } catch (err) {
      wx.hideLoading()
      this.setData({ grading: false })
      util.showError(err, '评分失败')
    }
  },

  // 答错题目加入错题本
  addToWrongBook(e) {
    const qid = e.currentTarget.dataset.qid
    const q = this.data.questions.find((x) => x.question_id === qid)
    if (!q) return
    wx.showLoading({ title: '加入中', mask: true })
    request({
      url: '/wrong-book',
      method: 'POST',
      data: {
        subject: q.subject,
        question_id: q.question_id,
        question_text: q.stem,
        user_answer: q.user_answer,
        correct_answer: q.correct_answer,
        analysis: q.analysis,
        knowledge_points: q.knowledge_points,
        source: 'practice'
      }
    }).then(() => {
      wx.hideLoading()
      wx.showToast({ title: '已加入错题本', icon: 'success' })
    }).catch((err) => {
      wx.hideLoading()
      util.showError(err, '加入失败')
    })
  },

  reset() {
    this.setData({ questions: [], answers: {}, graded: false, result: null })
  }
})
