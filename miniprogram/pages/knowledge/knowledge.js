// 知识库：分类浏览 / 关键词搜索
const { request } = require('../../utils/request')
const auth = require('../../utils/auth')
const util = require('../../utils/util')

Page({
  data: {
    categories: [],
    activeCategory: '',
    keyword: '',
    docs: [],
    loading: true,
    detail: null
  },

  onShow() {
    if (!auth.isLoggedIn()) {
      auth.redirectToLogin()
      return
    }
    this.loadCategories()
    this.loadDocs()
  },

  async loadCategories() {
    try {
      const data = await request({ url: '/knowledge/categories' })
      this.setData({ categories: data.categories || [] })
    } catch (err) { /* 分类加载失败不阻塞列表 */ }
  },

  async loadDocs() {
    this.setData({ loading: true })
    try {
      const params = { page: 1, page_size: 50 }
      if (this.data.activeCategory) params.category = this.data.activeCategory
      const data = await request({ url: '/knowledge/documents', data: params })
      const docs = (data.items || []).map((d) => ({
        document_id: d.document_id,
        guide_name: d.guide_name || '未命名资料',
        category: d.category || 'general',
        sub_category: d.sub_category || '',
        source_file: d.source_file || '',
        enabled: d.enabled !== false,
        updated_at: util.formatTime(d.updated_at)
      }))
      this.setData({ docs, loading: false })
    } catch (err) {
      this.setData({ loading: false })
      if (err.statusCode !== 401) util.showError(err, '加载失败')
    }
  },

  selectCategory(e) {
    const c = e.currentTarget.dataset.category
    this.setData({ activeCategory: this.data.activeCategory === c ? '' : c })
    this.loadDocs()
  },

  onSearchInput(e) {
    this.setData({ keyword: e.detail.value })
  },

  async doSearch() {
    const q = (this.data.keyword || '').trim()
    if (!q) {
      this.loadDocs()
      return
    }
    this.setData({ loading: true })
    try {
      const data = await request({ url: '/knowledge/search', data: { query: q, top_k: 20 } })
      const seen = {}
      const docs = (data.results || [])
        .filter((r) => {
          const id = r.document_id
          if (!id || seen[id]) return false
          seen[id] = true
          return true
        })
        .map((d) => ({
          document_id: d.document_id,
          guide_name: d.guide_name || '未命名资料',
          category: d.category || '',
          sub_category: d.sub_category || '',
          source_file: d.source_file || '',
          enabled: true,
          updated_at: ''
        }))
      this.setData({ docs, loading: false })
    } catch (err) {
      this.setData({ loading: false })
      if (err.statusCode !== 401) util.showError(err, '搜索失败')
    }
  },

  clearSearch() {
    this.setData({ keyword: '' })
    this.loadDocs()
  },

  openDetail(e) {
    const id = e.currentTarget.dataset.id
    const doc = this.data.docs.find((x) => x.document_id === id)
    if (doc) this.setData({ detail: doc })
  },

  closeDetail() {
    this.setData({ detail: null })
  }
})
