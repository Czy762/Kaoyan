// 备考规划：计划列表 / 生成新计划（预览后保存）/ 任务进度勾选
const { request } = require('../../utils/request')
const auth = require('../../utils/auth')
const util = require('../../utils/util')

const ALL_SUBJECTS = ['数学', '英语', '政治', '专业课']

Page({
  data: {
    plans: [],
    loading: true,
    // 生成表单
    showGen: false,
    subjectChips: [], // [{name, checked}]
    selectedSubjects: ['数学', '英语', '政治', '专业课'],
    dailyHours: '6',
    generating: false,
    preview: null, // 生成预览 {tasks, subjects, daily_hours, phase_months, total}
    previewGroups: [], // 按阶段分组的预览任务
    previewLabel: '',
    // 详情
    detail: null,
    detailGroups: [],
    saving: false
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
      const data = await request({ url: '/study-plans', data: { page: 1, page_size: 50 } })
      const plans = (data.items || []).map((p) => ({
        id: p.id,
        title: p.title || '我的备考计划',
        subjects: (p.subjects || []).join(' / '),
        daily_hours: p.daily_hours,
        progress: p.progress || 0,
        task_count: (p.tasks || []).length,
        created_at: util.formatTime(p.created_at)
      }))
      this.setData({ plans, loading: false })
    } catch (err) {
      this.setData({ loading: false })
      if (err.statusCode !== 401) util.showError(err, '加载失败')
    }
  },

  openGen() {
    this.setData({
      showGen: true,
      preview: null,
      previewGroups: [],
      previewLabel: '',
      selectedSubjects: ALL_SUBJECTS.slice(),
      subjectChips: ALL_SUBJECTS.map((s) => ({ name: s, checked: true })),
      dailyHours: '6'
    })
  },

  closeGen() {
    this.setData({ showGen: false, preview: null })
  },

  toggleSubject(e) {
    const name = e.currentTarget.dataset.subject
    const chips = this.data.subjectChips.map((c) => (c.name === name ? Object.assign({}, c, { checked: !c.checked }) : c))
    const selectedSubjects = chips.filter((c) => c.checked).map((c) => c.name)
    this.setData({ subjectChips: chips, selectedSubjects })
  },

  onHoursInput(e) {
    this.setData({ dailyHours: e.detail.value })
  },

  async generate() {
    if (this.data.generating) return
    if (!this.data.selectedSubjects.length) {
      util.showError(null, '请至少选择一个科目')
      return
    }
    this.setData({ generating: true })
    wx.showLoading({ title: '生成中', mask: true })
    try {
      const data = await request({
        url: '/study-plans/generate',
        method: 'POST',
        data: {
          subjects: this.data.selectedSubjects,
          daily_hours: Number(this.data.dailyHours) || 6
        }
      })
      this.setData({
        preview: data,
        previewLabel: (data.subjects || []).join(' / '),
        previewGroups: this.groupByPhase(data.tasks || []),
        generating: false
      })
      wx.hideLoading()    } catch (err) {
      wx.hideLoading()
      this.setData({ generating: false })
      util.showError(err, '生成失败')
    }
  },

  async savePlan() {
    if (this.data.saving || !this.data.preview) return
    this.setData({ saving: true })
    wx.showLoading({ title: '保存中', mask: true })
    try {
      const p = this.data.preview
      const data = await request({
        url: '/study-plans',
        method: 'POST',
        data: {
          title: '我的备考计划',
          subjects: p.subjects,
          daily_hours: p.daily_hours,
          phase_months: p.phase_months,
          tasks: p.tasks
        }
      })
      wx.hideLoading()
      this.setData({ saving: false, showGen: false, preview: null, previewGroups: [] })
      wx.showToast({ title: '已保存', icon: 'success' })
      this.load()
    } catch (err) {
      wx.hideLoading()
      this.setData({ saving: false })
      util.showError(err, '保存失败')
    }
  },

  openDetail(e) {
    const id = e.currentTarget.dataset.id
    const plan = this.data.plans.find((x) => x.id === id)
    if (!plan) return
    wx.showLoading({ title: '加载中' })
    request({ url: '/study-plans/' + id }).then((data) => {
      wx.hideLoading()
      const tasks = (data.tasks || []).map((t, i) => Object.assign({}, t, { gidx: i }))
      this.setData({
        detail: Object.assign({}, data, { tasks, detailLabel: (data.subjects || []).join(' / ') }),
        detailGroups: this.groupByPhase(tasks)
      })
    }).catch((err) => {
      wx.hideLoading()
      util.showError(err, '加载失败')
    })
  },

  // 按 基础/强化/冲刺 分组任务
  groupByPhase(tasks) {
    const phases = ['基础', '强化', '冲刺']
    return phases
      .map((phase) => ({ phase, tasks: tasks.filter((t) => (t.phase || '基础') === phase) }))
      .filter((g) => g.tasks.length)
  },

  closeDetail() {
    this.setData({ detail: null, detailGroups: [] })
  },

  async toggleTask(e) {
    const idx = e.currentTarget.dataset.index
    const d = this.data.detail
    if (!d) return
    const tasks = (d.tasks || []).map((t, i) => (i === idx ? Object.assign({}, t, { done: !t.done }) : t))
    this.setData({ detail: Object.assign({}, d, { tasks }) })
    try {
      await request({ url: '/study-plans/' + d.id, method: 'PUT', data: { tasks } })
      this.load()
    } catch (err) {
      util.showError(err, '更新失败')
    }
  },

  removePlan(e) {
    const id = e.currentTarget.dataset.id
    wx.showModal({
      title: '删除计划',
      content: '确定删除这份备考计划吗？',
      success: async (res) => {
        if (!res.confirm) return
        try {
          await request({ url: '/study-plans/' + id, method: 'DELETE' })
          this.setData({ plans: this.data.plans.filter((p) => p.id !== id), detail: null })
          wx.showToast({ title: '已删除', icon: 'success' })
        } catch (err) {
          util.showError(err, '删除失败')
        }
      }
    })
  }
})
