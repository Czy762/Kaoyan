// 错题本：列表 / 手动添加 / 详情 / 删除
const { request } = require('../../utils/request')
const auth = require('../../utils/auth')
const util = require('../../utils/util')

const SUBJECTS = ['数学', '英语', '政治', '专业课']

Page({
  data: {
    subjects: SUBJECTS,
    items: [],
    loading: true,
    // 手动添加表单
    showAdd: false,
    subjectIndex: 0,
    questionText: '',
    userAnswer: '',
    correctAnswer: '',
    analysis: '',
    submitting: false,
    // 详情
    detail: null
  },

  onShow() {
    if (!auth.isLoggedIn()) {
      auth.redirectToLogin()
      return
    }
    this.load()
  },

  async load() {
    try {
      const data = await request({ url: '/wrong-book', data: { page: 1, page_size: 100 } })
      const items = (data.items || []).map((it) => ({
        id: it.id,
        subject: it.subject || '',
        question_text: it.question_text || '',
        user_answer: it.user_answer || '',
        correct_answer: it.correct_answer || '',
        error_reason: it.error_reason || '',
        status: it.status || '',
        created_at: util.formatTime(it.created_at),
        next_review_at: it.next_review_at ? util.formatTime(it.next_review_at) : ''
      }))
      this.setData({ items, loading: false })
    } catch (err) {
      this.setData({ loading: false })
      if (err.statusCode !== 401) util.showError(err, '加载失败')
    }
  },

  openDetail(e) {
    const id = e.currentTarget.dataset.id
    const item = this.data.items.find((x) => x.id === id)
    if (item) this.setData({ detail: item })
  },

  closeDetail() {
    this.setData({ detail: null })
  },

  openAdd() {
    this.setData({ showAdd: true, questionText: '', userAnswer: '', correctAnswer: '', analysis: '', subjectIndex: 0 })
  },

  closeAdd() {
    this.setData({ showAdd: false })
  },

  onSubjectChange(e) {
    this.setData({ subjectIndex: Number(e.detail.value) })
  },

  onFormInput(e) {
    this.setData({ [e.currentTarget.dataset.field]: e.detail.value })
  },

  async submitAdd() {
    if (this.data.submitting) return
    const { subjectIndex, questionText, userAnswer, correctAnswer, analysis } = this.data
    if (!questionText.trim()) {
      util.showError(null, '请输入题目内容')
      return
    }
    this.setData({ submitting: true })
    wx.showLoading({ title: '保存中', mask: true })
    try {
      await request({
        url: '/wrong-book',
        method: 'POST',
        data: {
          subject: SUBJECTS[subjectIndex],
          question_text: questionText.trim(),
          user_answer: userAnswer.trim(),
          correct_answer: correctAnswer.trim(),
          analysis: analysis.trim(),
          source: 'manual'
        }
      })
      wx.hideLoading()
      this.setData({ showAdd: false, submitting: false })
      wx.showToast({ title: '已添加', icon: 'success' })
      this.load()
    } catch (err) {
      wx.hideLoading()
      this.setData({ submitting: false })
      util.showError(err, '保存失败')
    }
  },

  remove(e) {
    const id = e.currentTarget.dataset.id
    wx.showModal({
      title: '删除错题',
      content: '确定删除这条错题记录吗？',
      success: async (res) => {
        if (!res.confirm) return
        try {
          await request({ url: '/wrong-book/' + id, method: 'DELETE' })
          this.setData({
            items: this.data.items.filter((x) => x.id !== id),
            detail: this.data.detail && this.data.detail.id === id ? null : this.data.detail
          })
          wx.showToast({ title: '已删除', icon: 'success' })
        } catch (err) {
          util.showError(err, '删除失败')
        }
      }
    })
  }
})
