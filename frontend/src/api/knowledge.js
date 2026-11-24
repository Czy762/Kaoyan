import request from './request'

export const knowledgeApi = {
  search: (params) => request.get('/knowledge/search', { params }),
  list: (params) => request.get('/knowledge/documents', { params }),
  get: (id) => request.get(`/knowledge/documents/${id}`),
  create: (data) => request.post('/knowledge/documents', data),
  update: (id, data) => request.put(`/knowledge/documents/${id}`, data),
  delete: (id) => request.delete(`/knowledge/documents/${id}`),
  toggle: (id) => request.post(`/knowledge/documents/${id}/toggle`),
  getPreview: (id) => request.get(`/knowledge/documents/${id}/preview`),
  getStatistics: () => request.get('/knowledge/statistics'),
  getCategories: () => request.get('/knowledge/categories'),
  // 通用文件预览：返回预览策略（iframe/text/download）+ 文件URL
  getFilePreview: (id) => request.get(`/knowledge/documents/${id}/file-preview`),
  // 下载/预览 URL：浏览器原生请求（window.open/iframe）无法带 Authorization 头，需附 ?token=
  getDownloadUrl: (id) => `/api/knowledge/documents/${id}/download?token=${encodeURIComponent(localStorage.getItem('token') || '')}`,
  // PDF在线预览（兼容旧调用，内部转发到 file-preview）
  getPDFUrl: (id) => `/api/knowledge/documents/${id}/pdf-preview?token=${encodeURIComponent(localStorage.getItem('token') || '')}`,
  // 文件上传（onProgress 可选：axios 上传进度回调，用于进度条/动画）
  // 注意：服务端为同步"上传 + 解析 + 向量化"，大文件耗时可达数分钟，
  // 必须用长超时（默认 10 分钟）替代全局 30s 超时，否则会被误判为失败。
  uploadSingle: (formData, onProgress, signal, timeout = 10 * 60 * 1000) => request.post('/knowledge/upload', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    onUploadProgress: onProgress,
    signal,
    timeout,
  }),
  uploadBatch: (formData, signal, timeout = 10 * 60 * 1000) => request.post('/knowledge/upload-batch', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    signal,
    timeout,
  }),
  ingestDirectory: (directory, category) => request.post('/knowledge/ingest-directory', null, {
    params: { directory, category },
  }),
  // 批量操作
  batchDelete: (data) => request.post('/knowledge/documents/batch-delete', data),
  batchToggle: (data) => request.post('/knowledge/documents/batch-toggle', data),
  batchCategory: (data) => request.post('/knowledge/documents/batch-category', data),
  // 学生删除自己的笔记（公共资料走管理员端点）
  deleteNote: (id) => request.delete(`/knowledge/notes/${id}`),
}
