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
  uploadSingle: (formData, onProgress) => request.post('/knowledge/upload', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
    onUploadProgress: onProgress,
  }),
  uploadBatch: (formData) => request.post('/knowledge/upload-batch', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  }),
  ingestDirectory: (directory, category) => request.post('/knowledge/ingest-directory', null, {
    params: { directory, category },
  }),
  // 批量操作
  batchDelete: (data) => request.post('/knowledge/documents/batch-delete', data),
  batchToggle: (data) => request.post('/knowledge/documents/batch-toggle', data),
  batchCategory: (data) => request.post('/knowledge/documents/batch-category', data),
}
